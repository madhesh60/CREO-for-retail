"""
main.py - CREO FastAPI application.

Route groups
------------
system    /health /rules /formats /metrics
auth      /register /login /users/me
palette   /colors (GET/POST/DELETE) /extract-palette
creative  /compliance-check /suggest-headlines /suggest-fix /cv-analyze
          /colorblind-preview /remove-bg /ai-generate
generate  /generate-images /generate-variations /autopilot /campaign-pack
          /generate-palette-set
gallery   /cloud-images /gallery/{batch_id} (GET/PATCH/DELETE)
          /gallery/{batch_id}/comments  /share/{batch_id}

Design notes
------------
* CPU-heavy work (rendering, CV, model inference) runs in the thread pool via
  `run_in_threadpool` so the event loop stays responsive.
* Every upload is validated (MIME, size, pixel count) before decoding.
* Each response carries X-Request-ID and X-Response-Time-ms for tracing.
* The database is optional: anonymous generation works without MongoDB.
"""

from __future__ import annotations

import asyncio
import io
import json
import logging
import sys
import time
import uuid
from contextlib import asynccontextmanager
from typing import Optional

if sys.platform == "win32":  # Motor + uvicorn reload on Windows need the selector loop
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from fastapi import (
    Body,
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError

import gallery
import metrics
from auth import (
    create_access_token,
    get_current_user,
    get_optional_user,
    get_password_hash,
    verify_password,
)
from autopilot import build_autopilot_spec
from campaign_pack import build_campaign_pack, build_compliance_report
from compliance_rules import public_rules
from config import configure_logging, settings
from database import db, ensure_indexes, ping_database
from formats import FORMATS, describe_formats, resolve_formats
from generate_creatives import generate_all, generate_variations
from models import (
    ColourPayload,
    ColoursResponse,
    Token,
    UserCreate,
    UserLogin,
    UserModel,
    UserPublic,
)

configure_logging()
logger = logging.getLogger("creo.api")

MAX_PIXELS = 40_000_000  # ~6300 x 6300; guards against decompression bombs
Image.MAX_IMAGE_PIXELS = MAX_PIXELS


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.validate_for_runtime()
    for warning in settings.runtime_warnings():
        logger.warning(warning)
    settings.generated_dir.mkdir(parents=True, exist_ok=True)
    db_ok = await ensure_indexes()
    caps = capabilities()
    if settings.warmup:
        asyncio.get_running_loop().run_in_executor(None, warm_up)
    logger.info(
        "CREO %s | env=%s | db=%s | stable_diffusion=%s | rembg=%s | classifier=%s",
        settings.version,
        settings.env,
        "ok" if db_ok else "unavailable",
        caps["stable_diffusion"],
        caps["neural_background_removal"],
        caps["product_classifier"],
    )
    yield


def warm_up() -> None:
    """Load the classifier and the background-removal session off the request path."""
    started = time.perf_counter()
    try:
        from PIL import Image as _Image

        from background_removal import remove_bg
        from classify_packshot import classifier_available, load_model

        probe = _Image.new("RGBA", (64, 64), (255, 255, 255, 255))
        remove_bg(probe)
        if classifier_available():
            load_model()
        logger.info("Model warm-up finished in %.1fs", time.perf_counter() - started)
    except Exception as exc:  # noqa: BLE001 - warm-up is best effort
        logger.info("Model warm-up skipped: %s", exc)


def capabilities() -> dict:
    """Which optional engines are active in this process."""
    from ai_background_generator import sd_pipeline_available
    from background_removal import rembg_available
    from classify_packshot import classifier_available

    return {
        "stable_diffusion": sd_pipeline_available(),
        "neural_background_removal": rembg_available(),
        "product_classifier": classifier_available(),
        "sd_mode": settings.sd_mode,
    }


app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description=(
        "Generative-AI retail media creative tool. Upload a packshot and a logo, "
        "describe the campaign, and receive guideline-compliant creatives for every "
        "Facebook and Instagram format, each verified by computer vision and exported "
        "under 500 KB."
    ),
    lifespan=lifespan,
    openapi_tags=[
        {"name": "system", "description": "Health, rules, formats and metrics."},
        {"name": "auth", "description": "Accounts and JWT bearer tokens."},
        {"name": "palette", "description": "Saved brand colours and palette extraction."},
        {"name": "creative", "description": "Copy intelligence and image tools."},
        {"name": "generate", "description": "Creative generation pipelines."},
        {"name": "gallery", "description": "Cloud gallery and review workflow."},
    ],
)

app.add_middleware(GZipMiddleware, minimum_size=2048)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials="*" not in settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Response-Time-ms", "Content-Disposition"],
)

settings.generated_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(settings.generated_dir)), name="static")


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    request.state.request_id = request_id
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:  # noqa: BLE001
        logger.exception(
            "rid=%s unhandled error on %s %s", request_id, request.method, request.url.path
        )
        response = JSONResponse(
            status_code=500, content={"detail": "Internal server error", "request_id": request_id}
        )
    elapsed_ms = (time.perf_counter() - started) * 1000
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Response-Time-ms"] = f"{elapsed_ms:.0f}"
    if request.url.path not in ("/health", "/metrics"):
        logger.info(
            "rid=%s %s %s -> %s in %.0fms",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
    return response


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _parse_spec(raw: str) -> dict:
    try:
        spec = json.loads(raw) if raw else {}
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail=f"spec must be valid JSON: {exc.msg}")
    if not isinstance(spec, dict):
        raise HTTPException(status_code=422, detail="spec must be a JSON object")
    cleaned = {}
    for key, value in spec.items():
        if isinstance(value, str):
            value = value.strip()
            if value in ("", "None"):
                value = None
        cleaned[str(key)] = value
    return cleaned


async def _read_image(
    upload: Optional[UploadFile], field: str, required: bool = True
) -> Optional[Image.Image]:
    if upload is None or not upload.filename:
        if required:
            raise HTTPException(status_code=422, detail=f"{field} is required")
        return None
    data = await upload.read()
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail=f"{field} exceeds {settings.max_upload_mb} MB")
    if not data:
        raise HTTPException(status_code=422, detail=f"{field} is empty")
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError):
        raise HTTPException(
            status_code=415, detail=f"{field} is not a supported image (PNG, JPEG, WEBP)"
        )
    if img.width * img.height > MAX_PIXELS or img.width < 32 or img.height < 32:
        raise HTTPException(
            status_code=422, detail=f"{field} has unsupported dimensions {img.width}x{img.height}"
        )
    return img.convert("RGBA")


async def _read_products(p1, p2, p3) -> list[Image.Image]:
    products = [await _read_image(p1, "product_image")]
    for idx, extra in ((2, p2), (3, p3)):
        img = await _read_image(extra, f"product_image_{idx}", required=False)
        if img is not None:
            products.append(img)
    return products


def _url_builder(request: Request):
    base = (settings.public_base_url or str(request.base_url)).rstrip("/")
    return lambda filename: f"{base}/static/{filename}"


async def _persist_if_signed_in(
    request: Request, user, outputs: dict, spec: dict, source: str
) -> Optional[str]:
    if user is None or not outputs.get("validation", {}).get("valid"):
        return None
    saved = await gallery.save_batch(user, outputs, spec, _url_builder(request), source=source)
    return saved["batch_id"] if saved else None


# ---------------------------------------------------------------------------
# System
# ---------------------------------------------------------------------------
@app.get("/health", tags=["system"])
async def health():
    db_status = await ping_database()
    return {
        "status": "ok",
        "version": settings.version,
        "env": settings.env,
        "database": db_status,
        "capabilities": capabilities(),
        "formats": list(FORMATS.keys()),
    }


@app.get("/rules", tags=["system"])
async def rules():
    """Allow-lists and thresholds the UI must respect (single source of truth)."""
    return public_rules()


@app.get("/formats", tags=["system"])
async def formats():
    return {"formats": describe_formats()}


@app.get("/metrics", tags=["system"])
async def get_metrics(format: str = Query("json", pattern="^(json|prometheus)$")):  # noqa: A002
    if format == "prometheus":
        return PlainTextResponse(metrics.prometheus_text(), media_type="text/plain; version=0.0.4")
    return metrics.snapshot()


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
@app.post("/register", tags=["auth"], status_code=201)
async def register(user: UserCreate):
    try:
        if await db.users.find_one({"email": user.email}):
            raise HTTPException(status_code=409, detail="Email already registered")
        doc = {
            "email": user.email,
            "hashed_password": get_password_hash(user.password),
            "colors": [],
        }
        result = await db.users.insert_one(doc)
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        logger.error("register failed: %s", exc)
        raise HTTPException(
            status_code=503, detail="Account service unavailable (database offline)"
        )
    return {"message": "Account created", "id": str(result.inserted_id)}


@app.post("/login", response_model=Token, tags=["auth"])
async def login(user: UserLogin):
    try:
        db_user = await db.users.find_one({"email": user.email})
    except Exception as exc:  # noqa: BLE001
        logger.error("login failed: %s", exc)
        raise HTTPException(
            status_code=503, detail="Account service unavailable (database offline)"
        )
    if not db_user or not verify_password(user.password, db_user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    return Token(access_token=create_access_token({"sub": user.email}))


@app.get("/users/me", response_model=UserPublic, tags=["auth"])
async def read_users_me(current_user: UserModel = Depends(get_current_user)):
    return UserPublic.from_user(current_user)


# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------
@app.get("/colors", response_model=ColoursResponse, tags=["palette"])
async def list_colors(current_user: UserModel = Depends(get_current_user)):
    return ColoursResponse(colors=current_user.colors)


@app.post("/colors", response_model=ColoursResponse, tags=["palette"])
async def add_color(payload: ColourPayload, current_user: UserModel = Depends(get_current_user)):
    colors = list(current_user.colors)
    if payload.color not in colors:
        colors.append(payload.color)
        await db.users.update_one({"email": current_user.email}, {"$set": {"colors": colors}})
    return ColoursResponse(colors=colors)


@app.delete("/colors/{color}", response_model=ColoursResponse, tags=["palette"])
async def remove_color(color: str, current_user: UserModel = Depends(get_current_user)):
    target = color if color.startswith("#") else f"#{color}"
    colors = [c for c in current_user.colors if c.lower() != target.lower()]
    await db.users.update_one({"email": current_user.email}, {"$set": {"colors": colors}})
    return ColoursResponse(colors=colors)


@app.post("/extract-palette", tags=["palette"])
async def extract_palette(image: UploadFile = File(...), k: int = Form(5)):
    """Dominant colours of a logo or packshot as hex, ready to save as brand colours."""
    from cv_core import dominant_colors, palette_harmony

    pil = await _read_image(image, "image")
    colours = await run_in_threadpool(dominant_colors, pil, max(2, min(int(k), 8)))
    return {
        "colors": [
            {
                "hex": "#{:02x}{:02x}{:02x}".format(*c["rgb"]),
                "rgb": list(c["rgb"]),
                "ratio": c["ratio"],
            }
            for c in colours
        ],
        "harmony": palette_harmony(colours),
    }


# ---------------------------------------------------------------------------
# Creative intelligence
# ---------------------------------------------------------------------------
@app.post("/extract", tags=["creative"], deprecated=True)
async def extract(request: Request):
    """Legacy: normalise form fields into a spec. New clients build the spec JSON directly."""
    form = await request.form()
    spec = {k: (v.strip() if isinstance(v, str) else v) for k, v in form.items()}
    return {k: (None if v in ("", "None") else v) for k, v in spec.items()}


@app.post("/compliance-check", tags=["creative"])
async def compliance_check(spec: str = Form(...)):
    """Live 0-100 compliance score with per-field issues and suggested fixes (no image work)."""
    from copy_engine import compliance_score

    return await run_in_threadpool(compliance_score, _parse_spec(spec))


@app.post("/suggest-headlines", tags=["creative"])
async def suggest_headlines_endpoint(
    category: str = Form("food"), mood: Optional[str] = Form(None)
):
    from copy_engine import suggest_headlines

    return suggest_headlines(category=category, mood=mood)


@app.post("/suggest-fix", tags=["creative"])
async def suggest_fix(text: str = Form(...)):
    """Nearest compliant rewrite for a headline or subhead."""
    from copy_engine import suggest_fixes

    return suggest_fixes(text)


@app.post("/cv-analyze", tags=["creative"])
async def cv_analyze(image: UploadFile = File(...)):
    """Classical-CV analysis: quality, dominant colours, harmony, saliency, text regions, faces."""
    import cv_core as cc

    pil = await _read_image(image, "image")

    def _analyse():
        dcolors = cc.dominant_colors(pil, k=5)
        return {
            "quality": cc.image_quality_metrics(pil),
            "dominant_colors": [list(c["rgb"]) for c in dcolors],
            "palette_harmony": cc.palette_harmony(dcolors),
            "salient_bbox": cc.salient_bbox(pil),
            "busyness": cc.busyness_score(pil),
            "text_regions": {k: v for k, v in cc.detect_text_regions(pil).items() if k != "boxes"},
            "faces": cc.detect_faces(pil),
        }

    return await run_in_threadpool(_analyse)


@app.post("/colorblind-preview", tags=["creative"])
async def colorblind_preview(image: UploadFile = File(...), mode: str = Form("deuteranopia")):
    import cv_core as cc

    if mode not in ("protanopia", "deuteranopia", "tritanopia"):
        raise HTTPException(
            status_code=422, detail="mode must be protanopia, deuteranopia or tritanopia"
        )
    pil = (await _read_image(image, "image")).convert("RGB")
    sim = await run_in_threadpool(cc.simulate_colorblindness, pil, mode)
    buf = io.BytesIO()
    sim.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png")


@app.post("/remove-bg", tags=["creative"])
async def remove_background_endpoint(image: UploadFile = File(...)):
    """Neural (U^2-Net) background removal with a colour-key fallback. Returns a PNG."""
    from background_removal import remove_bg

    pil = await _read_image(image, "image")
    result = await run_in_threadpool(remove_bg, pil)
    buf = io.BytesIO()
    result.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png")


@app.post("/ai-generate", tags=["creative"])
async def ai_generate(prompt: str = Form(..., min_length=3, max_length=400)):
    """Stable Diffusion concept preview (512px). 503 when the SD stack is not installed."""
    from ai_background_generator import UNIVERSAL_NEGATIVE, load_sd_pipeline, sd_pipeline_available

    if not sd_pipeline_available():
        raise HTTPException(
            status_code=503,
            detail="Stable Diffusion is not available on this server. Install requirements-ai.txt and set CREO_SD_MODE=auto.",
        )

    def _run():
        import torch

        pipe = load_sd_pipeline()
        image = pipe(
            prompt=prompt,
            negative_prompt=UNIVERSAL_NEGATIVE,
            width=512,
            height=512,
            num_inference_steps=20,
            guidance_scale=7.5,
            generator=torch.manual_seed(42),
        ).images[0]
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        return buf.getvalue()

    try:
        data = await run_in_threadpool(_run)
    except Exception as exc:  # noqa: BLE001
        logger.exception("ai-generate failed")
        raise HTTPException(status_code=500, detail=f"Generation failed: {exc}")
    return Response(content=data, media_type="image/png")


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------
@app.post("/generate-images", tags=["generate"])
async def generate_images(
    request: Request,
    spec: str = Form(...),
    product_image: UploadFile = File(...),
    logo_image: UploadFile = File(...),
    product_image_2: Optional[UploadFile] = File(None),
    product_image_3: Optional[UploadFile] = File(None),
    formats: Optional[str] = Form(None, description="Comma-separated format keys; default all"),
    user: Optional[UserModel] = Depends(get_optional_user),
):
    """Full pipeline: validate -> compose per format -> CV verify -> export PNG+JPEG (< 500 KB)."""
    spec_dict = _parse_spec(spec)
    products = await _read_products(product_image, product_image_2, product_image_3)
    logo = await _read_image(logo_image, "logo_image")

    outputs = await run_in_threadpool(
        generate_all, spec_dict, products, logo, formats=resolve_formats(formats)
    )
    metrics.record_generation(outputs["validation"])
    batch_id = await _persist_if_signed_in(request, user, outputs, spec_dict, source="manual")
    if batch_id:
        outputs["validation"]["batch_id"] = batch_id
    outputs["validation"]["request_id"] = request.state.request_id
    return outputs


@app.post("/generate-variations", tags=["generate"])
async def generate_variations_endpoint(
    spec: str = Form(...),
    product_image: UploadFile = File(...),
    logo_image: UploadFile = File(...),
    product_image_2: Optional[UploadFile] = File(None),
    product_image_3: Optional[UploadFile] = File(None),
    formats: Optional[str] = Form(None),
    n: int = Form(3, ge=1, le=4),
):
    """Three alternative, equally compliant creative sets from one brief."""
    spec_dict = _parse_spec(spec)
    products = await _read_products(product_image, product_image_2, product_image_3)
    logo = await _read_image(logo_image, "logo_image")
    variations = await run_in_threadpool(
        generate_variations, spec_dict, products, logo, n, resolve_formats(formats)
    )
    for variation in variations:
        metrics.record_generation(variation["creatives"].get("validation", {}))
    return variations


@app.post("/autopilot", tags=["generate"])
async def autopilot(
    request: Request,
    product_image: UploadFile = File(...),
    logo_image: UploadFile = File(...),
    product_image_2: Optional[UploadFile] = File(None),
    product_image_3: Optional[UploadFile] = File(None),
    overrides: Optional[str] = Form(None, description="Optional JSON of spec fields to pin"),
    formats: Optional[str] = Form(None),
    user: Optional[UserModel] = Depends(get_optional_user),
):
    """
    Minimal-input mode: packshot + logo in, campaign-ready set out. CREO classifies
    the product, detects its colour mood, writes compliant copy, picks a Tesco tag
    and runs the full compliance pipeline.
    """
    products = await _read_products(product_image, product_image_2, product_image_3)
    logo = await _read_image(logo_image, "logo_image")
    override_dict = _parse_spec(overrides) if overrides else {}

    def _run():
        spec_dict, meta = build_autopilot_spec(products, override_dict)
        outputs = generate_all(spec_dict, products, logo, formats=resolve_formats(formats))
        return spec_dict, meta, outputs

    spec_dict, meta, outputs = await run_in_threadpool(_run)
    metrics.record_generation(outputs["validation"])
    metrics.increment("autopilot_runs")
    batch_id = await _persist_if_signed_in(request, user, outputs, spec_dict, source="autopilot")
    if batch_id:
        outputs["validation"]["batch_id"] = batch_id
    outputs["autopilot"] = meta
    outputs["spec"] = spec_dict
    return outputs


@app.post("/campaign-pack", tags=["generate"])
async def campaign_pack(
    spec: str = Form(...),
    product_image: UploadFile = File(...),
    logo_image: UploadFile = File(...),
    product_image_2: Optional[UploadFile] = File(None),
    product_image_3: Optional[UploadFile] = File(None),
    formats: Optional[str] = Form(None),
):
    """Generate and download a ZIP with every format (PNG+JPEG), a manifest and the compliance report."""
    spec_dict = _parse_spec(spec)
    products = await _read_products(product_image, product_image_2, product_image_3)
    logo = await _read_image(logo_image, "logo_image")

    outputs = await run_in_threadpool(
        generate_all, spec_dict, products, logo, formats=resolve_formats(formats)
    )
    metrics.record_generation(outputs["validation"])
    if not outputs["validation"].get("valid"):
        return JSONResponse(
            status_code=422,
            content={"detail": "Creative is not compliant", "validation": outputs["validation"]},
        )

    data, filename = await run_in_threadpool(build_campaign_pack, outputs, spec_dict)
    metrics.increment("campaign_packs")
    return StreamingResponse(
        io.BytesIO(data),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/generate-palette-set", tags=["generate"])
async def generate_palette_set(
    request: Request,
    spec: str = Form(...),
    product_image: UploadFile = File(...),
    logo_image: UploadFile = File(...),
    product_image_2: Optional[UploadFile] = File(None),
    product_image_3: Optional[UploadFile] = File(None),
    formats: Optional[str] = Form(None),
    current_user: UserModel = Depends(get_current_user),
):
    """One compliant creative set per saved brand colour, stored in the user's gallery."""
    if not current_user.colors:
        raise HTTPException(status_code=422, detail="Save at least one brand colour first.")
    spec_dict = _parse_spec(spec)
    products = await _read_products(product_image, product_image_2, product_image_3)
    logo = await _read_image(logo_image, "logo_image")
    chosen = resolve_formats(formats)

    results = []
    for colour in current_user.colors:
        colour_spec = {**spec_dict, "background_color": colour}
        outputs = await run_in_threadpool(generate_all, colour_spec, products, logo, formats=chosen)
        metrics.record_generation(outputs["validation"])
        batch_id = await _persist_if_signed_in(
            request, current_user, outputs, colour_spec, source="palette_set"
        )
        results.append(
            {
                "color": colour,
                "batch_id": batch_id,
                "valid": outputs["validation"].get("valid"),
                "exported_formats": outputs["validation"].get("exported_formats", []),
                "design_score": outputs["validation"].get("design_score"),
                "errors": outputs["validation"].get("errors", []),
            }
        )
    return {"sets": results}


# ---------------------------------------------------------------------------
# Gallery + review workflow
# ---------------------------------------------------------------------------
@app.get("/cloud-images", tags=["gallery"])
async def cloud_images(current_user: UserModel = Depends(get_current_user)):
    try:
        return await gallery.list_batches(current_user.id)
    except Exception as exc:  # noqa: BLE001
        logger.error("gallery list failed: %s", exc)
        raise HTTPException(status_code=503, detail="Gallery unavailable (database offline)")


@app.get("/gallery/{batch_id}", tags=["gallery"])
async def gallery_batch(batch_id: str, current_user: UserModel = Depends(get_current_user)):
    doc = await gallery.get_batch(batch_id, current_user.id)
    if not doc:
        raise HTTPException(status_code=404, detail="Batch not found")
    return doc


@app.patch("/gallery/{batch_id}", tags=["gallery"])
async def gallery_set_status(
    batch_id: str,
    payload: dict = Body(..., example={"status": "approved", "note": "Looks great"}),
    current_user: UserModel = Depends(get_current_user),
):
    status_value = str(payload.get("status", "")).lower()
    if status_value not in gallery.REVIEW_STATUSES:
        raise HTTPException(
            status_code=422, detail=f"status must be one of {gallery.REVIEW_STATUSES}"
        )
    doc = await gallery.set_status(
        batch_id, current_user.id, status_value, str(payload.get("note", ""))
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Batch not found")
    return doc


@app.post("/gallery/{batch_id}/comments", tags=["gallery"])
async def gallery_comment(
    batch_id: str,
    payload: dict = Body(..., example={"text": "Can we try the Clubcard tile?"}),
    current_user: UserModel = Depends(get_current_user),
):
    text = str(payload.get("text", "")).strip()
    if not text or len(text) > 1000:
        raise HTTPException(status_code=422, detail="text must be 1-1000 characters")
    doc = await gallery.add_comment(batch_id, current_user.email, text, current_user.id)
    if not doc:
        raise HTTPException(status_code=404, detail="Batch not found")
    return doc


@app.delete("/gallery/{batch_id}", tags=["gallery"], status_code=204)
async def gallery_delete(batch_id: str, current_user: UserModel = Depends(get_current_user)):
    if not await gallery.delete_batch(batch_id, current_user.id):
        raise HTTPException(status_code=404, detail="Batch not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/share/{batch_id}", tags=["gallery"])
async def share_batch(batch_id: str):
    """Read-only review view for stakeholders without an account."""
    doc = await gallery.get_batch(batch_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Batch not found")
    return gallery.public_view(doc)


@app.post("/share/{batch_id}/comments", tags=["gallery"])
async def share_comment(
    batch_id: str, payload: dict = Body(..., example={"author": "Brand manager", "text": "Approve"})
):
    """Stakeholders can leave review comments through the share link."""
    author = str(payload.get("author", "Reviewer")).strip()[:80] or "Reviewer"
    text = str(payload.get("text", "")).strip()
    if not text or len(text) > 1000:
        raise HTTPException(status_code=422, detail="text must be 1-1000 characters")
    doc = await gallery.add_comment(batch_id, author, text)
    if not doc:
        raise HTTPException(status_code=404, detail="Batch not found")
    return gallery.public_view(doc)


@app.post("/compliance-report", tags=["generate"])
async def compliance_report(validation: dict = Body(...)):
    """Turn a validation payload returned by /generate-images into a standalone audit document."""
    return build_compliance_report(validation)
