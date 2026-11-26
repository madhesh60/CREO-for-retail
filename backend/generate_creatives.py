"""
generate_creatives.py - The pipeline orchestrator.

    spec + packshots + logo
        -> 0. validate_spec            structure, tiles, LEP, tags, CTA           (fail fast)
        -> 1. validate_text_content    banned terms / prices / asterisks per field
        -> 2. validate_image_content   packshot quality, faces (W001), CNN alcohol (E001)
        -> 3. analyse_product_mood     dominant colours -> one of seven moods
        -> 4. background per format    user colour > Stable Diffusion > mood/palette gradient
        -> 5. compose_creative         layout solver (returns bounding boxes + font sizes)
        -> 6. post-composition CV      safe zones, tile overlap, contrast, logo, font sizes,
                                       Drinkaware lock-up  (each with measured evidence)
        -> 7. layout_scoring           quantified design quality (non-blocking)
        -> 8. export_both              PNG + JPEG, each guaranteed under 500 KB

Invariants: the compliance gate runs before any pixel is drawn, a failing
format never blocks the others, and the pipeline never raises - every failure
is reported inside `outputs["validation"]`.
"""

from __future__ import annotations

import logging
import time

import cv2
import numpy as np
from PIL import Image

from background_generator import generate_background
from background_removal import remove_bg
from compliance_rules import ERROR_CODES, RULE_SOURCES, SAFE_ZONES, min_font_size_for
from composer import compose_creative
from config import settings
from exporter import export_both
from formats import FORMATS, resolve_formats
from gradient_generator import generate_mood_background, generate_variation_background
from layout_scoring import score_creative
from mood_engine import analyse_product_mood
from validator import (
    check_drinkaware_lockup,
    check_font_sizes,
    check_logo_placement,
    check_safe_zones,
    check_text_contrast,
    check_value_tile_overlap,
    validate_image_content,
    validate_spec,
    validate_text_content,
)

logger = logging.getLogger(__name__)


def _as_list(products) -> list[Image.Image]:
    if products is None:
        return []
    return list(products) if isinstance(products, (list, tuple)) else [products]


def preprocess_assets(products, logo) -> tuple[list[Image.Image], Image.Image | None]:
    """Remove backgrounds once so multi-format / multi-variation runs do not repeat the work."""
    cleaned = []
    for prod in _as_list(products):
        try:
            cleaned.append(remove_bg(prod))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Packshot background removal failed (%s); using original.", exc)
            cleaned.append(prod.convert("RGBA"))
    clean_logo = logo
    if logo is not None:
        try:
            clean_logo = remove_bg(logo)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Logo background removal failed (%s); using original.", exc)
    return cleaned, clean_logo


def _content_gate(spec: dict, products: list[Image.Image]) -> dict:
    """Steps 1-2: copy + media validation. Returns the validation dict."""
    validation = validate_text_content(
        spec.get("main_message") or "",
        spec.get("sub_message") or "",
        spec.get("cta_text") or "",
    )

    for prod in products:
        img_val = validate_image_content(prod)

        if (
            img_val.get("category")
            and img_val["category"] != "unknown"
            and "category" not in validation
        ):
            validation["category"] = img_val["category"]
            validation["confidence"] = img_val.get("confidence", 0.0)
            validation["all_scores"] = img_val.get("all_scores", {})

        if img_val.get("warning") and img_val.get("message"):
            validation["warnings"].append(img_val["message"])

        if img_val.get("valid", True):
            continue

        kind = img_val.get("type")
        if kind == "people":
            if not spec.get("confirm_people"):
                validation["valid"] = False
                validation["errors"].append(img_val["message"])
                validation["requires_confirmation"] = True
                break
        elif kind == "alcohol":
            if not spec.get("confirm_drinkaware"):
                validation["valid"] = False
                validation["errors"].append(img_val["message"])
                validation["requires_compliance"] = True
                break
            spec["is_alcohol"] = True  # user confirmed: force the Drinkaware lock-up
        else:
            validation["valid"] = False
            validation["errors"].append(img_val.get("message", "Image rejected."))
            break

    return validation


def _enrich_with_cv(validation: dict, primary: Image.Image) -> None:
    """Non-blocking quality and colour-harmony insight for the UI."""
    try:
        from cv_core import dominant_colors, image_quality_metrics, palette_harmony

        quality = image_quality_metrics(primary)
        validation["packshot_quality"] = quality
        if quality.get("focus", 999) < 60:
            validation["warnings"].append(
                f"Packshot looks soft (focus {quality['focus']}, exposure {quality['exposure']}). "
                "A sharper image will produce a crisper creative."
            )
        colours = dominant_colors(primary, k=5)
        if colours:
            validation["dominant_colors"] = [list(c["rgb"]) for c in colours[:4]]
            validation["palette_harmony"] = palette_harmony(colours)
    except Exception as exc:  # noqa: BLE001
        logger.debug("CV enrichment skipped: %s", exc)


def _init_stable_diffusion(user_colour, variation_index):
    """Return a loaded SD pipeline or None (user colour / variations / config disable it)."""
    if user_colour or variation_index is not None or not settings.sd_enabled:
        return None
    try:
        from ai_background_generator import load_sd_pipeline, sd_pipeline_available

        if sd_pipeline_available():
            pipe = load_sd_pipeline()
            logger.info("Stable Diffusion background generator active.")
            return pipe
    except Exception as exc:  # noqa: BLE001
        level = logging.ERROR if settings.sd_mode == "on" else logging.INFO
        logger.log(level, "Stable Diffusion unavailable (%s); using gradient backgrounds.", exc)
    return None


def _check(
    rule: str, code_key: str, passed: bool, measured=None, threshold=None, detail: str = ""
) -> dict:
    code = ERROR_CODES[code_key]
    return {
        "rule": rule,
        "code": code,
        "source": RULE_SOURCES.get(code, ""),
        "pass": bool(passed),
        "measured": measured,
        "threshold": threshold,
        "detail": detail,
    }


def _post_composition_checks(
    img: Image.Image, layout_meta: dict, logo, fmt: str
) -> tuple[list[str], list[dict], dict]:
    """
    Pixel-level verification of a rendered format.
    Returns (errors, checks, contrast_ratios) where `checks` carries the measured
    evidence for every rule so the UI can show an audit trail, not just a verdict.
    """
    img_np = np.array(img)
    img_cv = cv2.cvtColor(img_np, cv2.COLOR_RGBA2BGR if img_np.shape[2] == 4 else cv2.COLOR_RGB2BGR)
    errors: list[str] = []
    checks: list[dict] = []
    contrast_ratios: dict = {}

    zone = SAFE_ZONES.get(fmt, {"top": 0, "bottom": 0})
    sz = check_safe_zones(img_cv, fmt)
    checks.append(
        _check(
            "Social safe zones empty",
            "SAFE_ZONE_VIOLATION",
            sz["pass"],
            measured=sz.get("reason", "no content in exclusion zones"),
            threshold=f"top {zone['top']}px / bottom {zone['bottom']}px"
            if zone["top"]
            else "not applicable",
        )
    )
    if not sz["pass"]:
        errors.append(f"[{ERROR_CODES['SAFE_ZONE_VIOLATION']}] {fmt}: {sz['reason']}")

    if layout_meta.get("tile_box") and layout_meta.get("tile_template") is not None:
        vt = check_value_tile_overlap(
            img_cv=img_cv,
            template_img=layout_meta["tile_template"],
            expected_box=layout_meta["tile_box"],
            product_box=layout_meta["product_box"],
            logo_box=layout_meta["logo_box"],
        )
        checks.append(
            _check(
                "Value tile position and no overlap",
                "TILE_OVERLAP",
                vt["pass"],
                measured=f"match {vt.get('confidence', 0)}" if vt["pass"] else vt.get("reason"),
                threshold="match >= 0.70, within 10px, no overlap",
            )
        )
        if not vt["pass"]:
            errors.append(f"[{ERROR_CODES['TILE_OVERLAP']}] {fmt}: {vt['reason']}")

    for name, box in (layout_meta.get("text_boxes") or {}).items():
        if not box:
            continue
        ct = check_text_contrast(img_cv, box)
        contrast_ratios[name] = ct["contrast_ratio"]
        checks.append(
            _check(
                f"WCAG AA contrast: {name}",
                "ACCESSIBILITY_CONTRAST",
                ct["pass"],
                measured=f"{ct['contrast_ratio']}:1",
                threshold="4.5:1",
            )
        )
        if not ct["pass"]:
            errors.append(
                f"[{ERROR_CODES['ACCESSIBILITY_CONTRAST']}] {fmt}: low contrast in {name} "
                f"({ct['contrast_ratio']}:1, WCAG AA needs 4.5:1)"
            )

    if layout_meta.get("logo_box") and logo is not None:
        lg = check_logo_placement(
            img_cv=img_cv, logo_img=logo, expected_box=layout_meta["logo_box"]
        )
        checks.append(
            _check(
                "Logo present and prominent",
                "STRUCTURE_MISSING",
                lg["pass"],
                measured=f"match {lg.get('confidence')} / {lg.get('size_ratio')}% of area"
                if lg["pass"]
                else lg.get("reason"),
                threshold="match >= 0.70, within 15px",
            )
        )
        if not lg["pass"]:
            errors.append(f"[{ERROR_CODES['STRUCTURE_MISSING']}] {fmt}: {lg['reason']}")

    fs = check_font_sizes(layout_meta.get("font_sizes") or {}, fmt)
    sizes = layout_meta.get("font_sizes") or {}
    checks.append(
        _check(
            "Minimum font size",
            "ACCESSIBILITY_FONT",
            fs["pass"],
            measured=f"smallest {min(sizes.values()) if sizes else 'n/a'}px",
            threshold=f">= {min_font_size_for(fmt)}px",
            detail="; ".join(fs["violations"]),
        )
    )
    if not fs["pass"]:
        errors.append(f"[{ERROR_CODES['ACCESSIBILITY_FONT']}] {fmt}: {'; '.join(fs['violations'])}")

    if layout_meta.get("is_alcohol"):
        dw = check_drinkaware_lockup(img_cv, layout_meta.get("lockup_box"), fmt)
        checks.append(
            _check(
                "Drinkaware lock-up present, sized and legible",
                "ALCOHOL_LOCKUP",
                dw["pass"],
                measured=f"{dw.get('height')}px tall, {dw.get('contrast_ratio')}:1"
                if dw["pass"]
                else dw.get("reason"),
                threshold=">= 20px, black or white, >= 4.5:1",
            )
        )
        if not dw["pass"]:
            errors.append(f"[{ERROR_CODES['ALCOHOL_LOCKUP']}] {fmt}: {dw['reason']}")

    return errors, checks, contrast_ratios


def _background_for(
    fmt_size, spec, mood, palette, pipe, variation_index, validation
) -> tuple[Image.Image, str]:
    """Pick the background engine for one format. Returns (image, source)."""
    W, H = fmt_size
    user_colour = spec.get("background_color") or None
    if spec.get("template") == "LEP" or user_colour:
        return generate_background(
            "clean", W, H, custom_color=user_colour or "#FFFFFF"
        ), "solid_colour"
    if pipe is not None:
        from ai_background_generator import generate_with_retry

        bg, attempts = generate_with_retry(
            pipe,
            mood,
            validation.get("category", "food"),
            bool(spec.get("is_alcohol")),
            W,
            H,
            custom_seed=spec.get("sd_seed"),
        )
        validation["bg_attempts"] = validation.get("bg_attempts", 0) + attempts
        return bg, "stable_diffusion"
    if variation_index is not None:
        bg, style = generate_variation_background(mood, palette, variation_index, W, H)
        validation["variation_style"] = style
        return bg, "palette_gradient"
    return generate_mood_background(mood, W, H), "mood_gradient"


def generate_all(
    spec: dict,
    products,
    logo,
    *,
    formats=None,
    variation_index: int | None = None,
    _preprocessed: bool = False,
) -> dict:
    """
    Run the full pipeline and return
    {"validation": {...}, "<format>": {png, jpg, sizes_kb, design} | {error, compliance_errors}}.

    `formats` restricts the output formats (keys of formats.FORMATS); default all.
    `variation_index` switches to the deterministic variation palette so
    "Suggest variations" yields distinct, compliant options.
    """
    started = time.perf_counter()
    outputs: dict = {}
    products = _as_list(products)
    chosen_formats = resolve_formats(formats or spec.get("formats"))

    # 0. Spec validation (fail fast)
    spec_errors = validate_spec(spec)
    if spec_errors:
        outputs["validation"] = {
            "valid": False,
            "errors": spec_errors,
            "warnings": [],
            "stage": "spec",
        }
        return outputs
    if not products or logo is None:
        outputs["validation"] = {
            "valid": False,
            "errors": [
                f"[{ERROR_CODES['STRUCTURE_MISSING']}] A packshot and a logo are both mandatory."
            ],
            "warnings": [],
            "stage": "spec",
        }
        return outputs

    # 1-2. Copy + media gate
    validation = _content_gate(spec, products)
    outputs["validation"] = validation
    if not validation["valid"]:
        validation["stage"] = "content"
        return outputs

    # 3. Colour mood engine
    mood_result = analyse_product_mood(products[0])
    mood = mood_result["mood"]
    palette = [tuple(c) for c in mood_result["palette"]]
    spec["detected_mood"] = mood
    validation["mood"] = mood
    validation["palette"] = [list(c) for c in palette[:3]]
    _enrich_with_cv(validation, products[0])

    # Prepare assets once for all formats
    if _preprocessed:
        clean_products, clean_logo = products, logo
    else:
        clean_products, clean_logo = preprocess_assets(products, logo)

    pipe = _init_stable_diffusion(spec.get("background_color") or None, variation_index)

    format_compliance: dict = {}
    export_sizes: dict = {}
    design_scores: dict = {}
    background_source = None
    any_alcohol = False

    # 4-8. Per-format render, verify, score, export
    for fmt in chosen_formats:
        W, H = FORMATS[fmt]
        try:
            bg, background_source = _background_for(
                (W, H), spec, mood, palette, pipe, variation_index, validation
            )
            img, layout_meta = compose_creative(
                bg, clean_products, clean_logo, spec, fmt, clean_products=False
            )
            any_alcohol = any_alcohol or bool(layout_meta.get("is_alcohol"))

            fmt_errors, checks, contrast_ratios = _post_composition_checks(
                img, layout_meta, clean_logo, fmt
            )
            bg_rgb = bg.convert("RGB").resize((1, 1)).getpixel((0, 0))
            design = score_creative(img, layout_meta, bg_rgb, palette, contrast_ratios)
            design_scores[fmt] = design.get("design_score")
            format_compliance[fmt] = {
                "pass": not fmt_errors,
                "errors": fmt_errors,
                "checks": checks,
                "design": design,
            }

            if fmt_errors:
                validation["warnings"].append(
                    f"Format '{fmt}' withheld ({len(fmt_errors)} compliance issue(s))."
                )
                outputs[fmt] = {"error": "; ".join(fmt_errors), "compliance_errors": fmt_errors}
                continue

            exported = export_both(img)
            checks.append(
                _check(
                    "Export under 500 KB (PNG and JPEG)",
                    "EXPORT_TOO_LARGE",
                    exported["within_limit"],
                    measured=f"png {exported['sizes_kb']['png']} KB / jpg {exported['sizes_kb']['jpg']} KB",
                    threshold="<= 500 KB each",
                )
            )
            if not exported["within_limit"]:
                err = f"[{ERROR_CODES['EXPORT_TOO_LARGE']}] {fmt}: export exceeds 500 KB"
                format_compliance[fmt].update({"pass": False, "errors": [err]})
                outputs[fmt] = {"error": err, "compliance_errors": [err]}
                continue

            export_sizes[fmt] = exported["sizes_kb"]
            outputs[fmt] = {
                "png": exported["png"],
                "jpg": exported["jpg"],
                "sizes_kb": exported["sizes_kb"],
                "width": W,
                "height": H,
                "design": design,
            }
        except ValueError as exc:  # composition-level hard failure for this format only
            logger.warning("Skipping %s: %s", fmt, exc)
            format_compliance[fmt] = {"pass": False, "errors": [str(exc)], "checks": []}
            outputs[fmt] = {"error": str(exc)}
        except Exception as exc:  # noqa: BLE001 - never crash the whole batch
            logger.exception("Unexpected failure rendering %s", fmt)
            format_compliance[fmt] = {
                "pass": False,
                "errors": [f"Render failure: {exc}"],
                "checks": [],
            }
            outputs[fmt] = {"error": f"Render failure: {exc}"}

    validation["format_compliance"] = format_compliance
    validation["background_source"] = background_source
    validation["export_sizes_kb"] = export_sizes
    validation["design_scores"] = design_scores
    scored = [s for s in design_scores.values() if s is not None]
    validation["design_score"] = int(round(sum(scored) / len(scored))) if scored else None
    exported_formats = [f for f in chosen_formats if "png" in (outputs.get(f) or {})]
    validation["exported_formats"] = exported_formats
    validation["requested_formats"] = chosen_formats
    validation["is_alcohol"] = bool(spec.get("is_alcohol")) or any_alcohol
    validation["generation_ms"] = int((time.perf_counter() - started) * 1000)
    if not exported_formats:
        validation["valid"] = False
        validation["errors"].append("No format passed post-composition compliance checks.")
    validation["stage"] = "complete"
    return outputs


def generate_variations(spec: dict, products, logo, n: int = 3, formats=None) -> list[dict]:
    """
    Produce `n` alternative creative sets from one brief. Each variation uses a
    different background treatment (and SD seed when SD is active) while passing
    through exactly the same compliance pipeline.
    """
    products = _as_list(products)
    clean_products, clean_logo = preprocess_assets(products, logo)
    seeds = [42, 123, 999, 2024, 7]
    results = []
    for i in range(n):
        spec_copy = dict(spec)
        spec_copy["sd_seed"] = seeds[i % len(seeds)]
        logger.info("Generating variation %d/%d", i + 1, n)
        result = generate_all(
            spec_copy,
            clean_products,
            clean_logo,
            formats=formats,
            variation_index=i,
            _preprocessed=True,
        )
        results.append(
            {
                "seed": spec_copy["sd_seed"],
                "variation_index": i,
                "style": (result.get("validation") or {}).get("variation_style"),
                "design_score": (result.get("validation") or {}).get("design_score"),
                "creatives": result,
            }
        )
    return results
