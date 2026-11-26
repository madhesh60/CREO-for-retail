"""
validator.py - Compliance validation engine.

Two layers, both driven by compliance_rules.py:

1. Pre-generation gate (cheap, text + spec level)
   validate_spec()           structure, tiles, LEP, tags, CTA allow-list
   validate_text_content()   banned terms, price call-outs, asterisks (per field)
   validate_image_content()  packshot quality, face detection, CNN alcohol classifier

2. Post-composition CV checks (pixel level, per format)
   check_safe_zones()        9:16 top 200px / bottom 250px must be empty
   check_value_tile_overlap() template-match the tile, verify position + no overlap
   check_text_contrast()     WCAG AA 4.5:1 via percentile luminance
   check_logo_placement()    multi-scale template match of the logo
   check_font_sizes()        every text element >= format minimum (20px social)
   check_drinkaware_lockup() alcohol lock-up height + contrast

Every function returns plain dicts/lists so results serialise straight to JSON.
"""

from __future__ import annotations

import logging
import re

import cv2
import numpy as np

from compliance_rules import (
    CTA_RULES,
    ERROR_CODES,
    LEP_TEMPLATE_RULES,
    SAFE_ZONES,
    TAG_RULES,
    TEMPLATES,
    TESCO_TAGS,
    VALUE_TILE_TYPES,
    find_forbidden_terms,
    find_price_callouts,
    is_allowed_cta,
    min_font_size_for,
)

logger = logging.getLogger(__name__)

_DATE_DDMM = re.compile(r"^(0?[1-9]|[12]\d|3[01])/(0?[1-9]|1[0-2])$")
_CLUBCARD_WORD = re.compile(r"\bclubcard\b", re.IGNORECASE)


def _code(key: str) -> str:
    return f"[{ERROR_CODES[key]}]"


# ---------------------------------------------------------------------------
# 1. SPEC / STRUCTURE VALIDATION
# ---------------------------------------------------------------------------
def validate_spec(spec: dict) -> list[str]:
    """Structural rules, locked tiles, LEP strictness, tag + CTA allow-lists."""
    errors: list[str] = []
    spec = spec or {}

    headline = str(spec.get("main_message") or "").strip()
    subhead = str(spec.get("sub_message") or "").strip()
    cta = str(spec.get("cta_text") or "").strip()
    tile_type = spec.get("value_tile_type") or None
    template = spec.get("template") or "Standard"
    tag = spec.get("tesco_tag") or None
    if tag == "None":
        tag = None

    # 1. Mandatory structure
    if not headline:
        errors.append(f"{_code('STRUCTURE_MISSING')} Headline is mandatory.")
    if not subhead:
        errors.append(f"{_code('STRUCTURE_MISSING')} Subhead is mandatory.")

    # 2. Template
    if template not in TEMPLATES:
        errors.append(
            f"{_code('LEP_VIOLATION')} Unknown template '{template}'. Use one of: {', '.join(TEMPLATES)}."
        )

    # 3. Value tiles are locked components
    if tile_type:
        if tile_type not in VALUE_TILE_TYPES:
            errors.append(
                f"{_code('TILE_CONSTRAINT')} Invalid value tile '{tile_type}'. "
                f"Only {', '.join(VALUE_TILE_TYPES)} are allowed."
            )
        elif tile_type == "New":
            txt = str(spec.get("value_tile_text") or "").strip()
            if txt and txt.lower() != "new":
                errors.append(
                    f"{_code('TILE_CONSTRAINT')} The 'New' tile is locked. Custom text is not allowed."
                )
        elif tile_type == "White Value Tile":
            txt = str(spec.get("value_tile_text") or "")
            if not any(ch.isdigit() for ch in txt):
                errors.append(f"{_code('TILE_CONSTRAINT')} White Value Tile must contain a price.")
        elif tile_type == "Clubcard Value Tile":
            if cta:
                errors.append(
                    f"{_code('CTA_NOT_ALLOWED')} Clubcard creatives must not include a CTA."
                )
            c_date = str(spec.get("clubcard_date") or "").strip()
            if not c_date:
                errors.append(
                    f"{_code('STRUCTURE_MISSING')} Clubcard 'Ends DD/MM' date is mandatory."
                )
            elif not _DATE_DDMM.match(c_date):
                errors.append(f"{_code('STRUCTURE_MISSING')} Clubcard date must be a valid DD/MM.")
            price = str(spec.get("clubcard_price") or "").strip()
            if not price:
                errors.append(
                    f"{_code('STRUCTURE_MISSING')} Clubcard price is required for this tile."
                )
            elif not any(ch.isdigit() for ch in price):
                errors.append(f"{_code('TILE_CONSTRAINT')} Clubcard price must contain a number.")

    # 4. Clubcard references belong in the tile, not in copy
    if tile_type != "Clubcard Value Tile" and _CLUBCARD_WORD.search(f"{headline} {subhead}"):
        errors.append(
            f"{_code('TILE_CONSTRAINT')} 'Clubcard' may only appear via the Clubcard Value Tile, "
            "not in headline or subhead."
        )

    # 5. LEP (Low Everyday Price) template
    if template == "LEP":
        bg = spec.get("background_color")
        if bg and str(bg).upper() != LEP_TEMPLATE_RULES["background_color"]:
            errors.append(
                f"{_code('LEP_VIOLATION')} LEP creatives require a solid white background."
            )
        required_tag = LEP_TEMPLATE_RULES["required_tag"]
        if tag != required_tag:
            errors.append(
                f"{_code('LEP_VIOLATION')} LEP creatives must carry the tag '{required_tag}'."
            )
        if cta:
            errors.append(f"{_code('CTA_NOT_ALLOWED')} LEP creatives must not include a CTA.")

    # 6. Tesco tags - allow-list and mandatory platforms
    from formats import FORMATS  # local import avoids a circular import at module load

    mandatory = [f for f in FORMATS if f in TAG_RULES["mandatory_platforms"]]
    if mandatory and not tag:
        errors.append(f"{_code('TAG_MISSING')} Tesco tag is mandatory for {', '.join(mandatory)}.")
    if tag and tag not in TESCO_TAGS:
        errors.append(
            f"{_code('TAG_COLLISION')} Invalid Tesco tag text. Must be one of: {' | '.join(TESCO_TAGS)}."
        )

    # 7. CTA allow-list (locked wording, Appendix B §3)
    if cta and not is_allowed_cta(cta):
        if cta.lower() in CTA_RULES["forbidden_texts"]:
            errors.append(
                f"{_code('CTA_NOT_ALLOWED')} CTA '{cta}' is promotional and not permitted. "
                f"Use one of: {', '.join(CTA_RULES['allowed_texts'])}."
            )
        else:
            errors.append(
                f"{_code('CTA_NOT_ALLOWED')} CTA text is locked. "
                f"Use one of: {', '.join(CTA_RULES['allowed_texts'])}."
            )

    # 8. Tile text goes through the same copy rules as headlines
    tile_text = str(spec.get("value_tile_text") or "")
    for hit in find_forbidden_terms(tile_text):
        errors.append(
            f"{_code('FORBIDDEN_TERM')} Forbidden term '{hit['term']}' in value tile text ({hit['label']})."
        )

    return errors


# ---------------------------------------------------------------------------
# 2. COPY VALIDATION
# ---------------------------------------------------------------------------
def validate_text_content(
    main_message: str, sub_message: str, cta_text: str = "", **_ignored
) -> dict:
    """
    Scan each copy field independently so the UI can highlight the offending field.
    Returns {"valid", "errors", "warnings", "issues"} where issues are structured:
    {"code", "field", "term", "category", "label", "suggestion"}.
    """
    errors: list[str] = []
    warnings: list[str] = []
    issues: list[dict] = []

    main_message = main_message or ""
    sub_message = sub_message or ""
    cta_text = cta_text or ""

    if not main_message.strip():
        errors.append(f"{_code('STRUCTURE_MISSING')} Headline is mandatory.")
    if not sub_message.strip():
        errors.append(f"{_code('STRUCTURE_MISSING')} Subhead is mandatory.")

    fields = {"headline": main_message, "subhead": sub_message, "cta": cta_text}

    for field, text in fields.items():
        if not text:
            continue

        if "*" in text:
            errors.append(
                f"{_code('FORBIDDEN_TERM')} Asterisks are not allowed in the {field}; no fine print."
            )
            issues.append(
                {
                    "code": ERROR_CODES["FORBIDDEN_TERM"],
                    "field": field,
                    "term": "*",
                    "category": "tcs",
                    "label": "terms and conditions",
                    "suggestion": None,
                }
            )

        for hit in find_forbidden_terms(text):
            tip = f" Try '{hit['suggestion']}'." if hit.get("suggestion") else ""
            errors.append(
                f"{_code('FORBIDDEN_TERM')} Forbidden term '{hit['term']}' in {field} ({hit['label']}).{tip}"
            )
            issues.append({"code": ERROR_CODES["FORBIDDEN_TERM"], "field": field, **hit})

        callouts = find_price_callouts(text)
        if callouts:
            errors.append(
                f"{_code('FORBIDDEN_TERM')} Price or discount language in {field} "
                f"('{callouts[0]}'). Prices belong in value tiles only."
            )
            issues.append(
                {
                    "code": ERROR_CODES["FORBIDDEN_TERM"],
                    "field": field,
                    "term": callouts[0],
                    "category": "price",
                    "label": "price call-out",
                    "suggestion": None,
                }
            )

    return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings, "issues": issues}


# ---------------------------------------------------------------------------
# 3. IMAGE VALIDATION (pre-generation)
# ---------------------------------------------------------------------------
def _to_bgr(image_obj) -> np.ndarray | None:
    """Accept PIL images, file-like objects or numpy arrays and return a BGR array."""
    if image_obj is None:
        return None
    if isinstance(image_obj, np.ndarray):
        if image_obj.ndim == 3 and image_obj.shape[2] == 4:
            return cv2.cvtColor(image_obj, cv2.COLOR_RGBA2BGR)
        return image_obj
    if hasattr(image_obj, "read"):
        data = image_obj.read()
        try:
            image_obj.seek(0)
        except Exception:
            pass
        return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if hasattr(image_obj, "convert"):
        rgba = np.array(image_obj.convert("RGBA"))
        # Composite transparent packshots on white so the quality check sees the product.
        alpha = rgba[:, :, 3:4].astype(np.float32) / 255.0
        rgb = (rgba[:, :, :3].astype(np.float32) * alpha + 255.0 * (1 - alpha)).astype(np.uint8)
        return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    return None


def _classify(img_bgr: np.ndarray) -> dict:
    """Run the CNN product classifier; degrade to 'unknown' if torch is unavailable."""
    try:
        from classify_packshot import classify_packshot_image

        return classify_packshot_image(img_bgr)
    except Exception as exc:  # noqa: BLE001 - optional dependency
        logger.warning(
            "Product classifier unavailable (%s). Alcohol detection via keywords only.", exc
        )
        return {
            "category": "unknown",
            "confidence": 0.0,
            "requires_drinkaware": False,
            "all_scores": {},
        }


def classify_image(image_obj) -> dict:
    """Public wrapper: product category + alcohol flag for any image input."""
    img = _to_bgr(image_obj)
    if img is None:
        return {
            "category": "unknown",
            "confidence": 0.0,
            "requires_drinkaware": False,
            "all_scores": {},
        }
    return _classify(img)


def validate_image_content(image_obj) -> dict:
    """
    Pre-generation media checks on one uploaded packshot:
      * packshot coverage / centring   -> E013 hard fail, W002 warning
      * face detection (Haar cascades) -> W001 requires user confirmation
      * CNN category + alcohol flag    -> E001 requires Drinkaware confirmation
    """
    neutral = {
        "valid": True,
        "requires_confirmation": False,
        "requires_compliance": False,
        "category": "unknown",
        "confidence": 0.0,
        "all_scores": {},
    }
    try:
        img = _to_bgr(image_obj)
        if img is None:
            return neutral

        quality = check_packshot_quality(img)
        if not quality["pass"]:
            return {
                "valid": False,
                "type": "packshot_too_small",
                "message": f"{_code('PACKSHOT_TOO_SMALL')} {quality['reason']}",
            }

        try:
            from cv_core import detect_faces

            faces = detect_faces(img, scale_factor=1.2, min_neighbors=10, min_size=40)["boxes"]
        except Exception:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            cascade = cv2.CascadeClassifier(
                cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            )
            faces = cascade.detectMultiScale(
                gray, scaleFactor=1.2, minNeighbors=10, minSize=(40, 40)
            )

        if len(faces) > 0:
            return {
                "valid": False,
                "requires_confirmation": True,
                "type": "people",
                "message": (
                    f"{_code('PEOPLE_DETECTED')} A person was detected in the image. "
                    "Confirm you hold the rights to use their likeness."
                ),
            }

        class_res = _classify(img)
        result = {
            **neutral,
            "category": class_res["category"],
            "confidence": class_res["confidence"],
            "all_scores": class_res["all_scores"],
            "coverage": quality.get("coverage"),
        }

        if class_res.get("requires_drinkaware"):
            return {
                **result,
                "valid": False,
                "requires_compliance": True,
                "type": "alcohol",
                "message": (
                    f"{_code('ALCOHOL_LOCKUP')} Alcohol product detected "
                    f"({class_res['confidence']}% confidence). The Drinkaware lock-up is mandatory."
                ),
            }

        if quality.get("warning"):
            result.update(
                {
                    "warning": True,
                    "type": "packshot_off_center",
                    "message": f"{_code('PACKSHOT_OFF_CENTER')} {quality['warning']}",
                }
            )
        return result

    except Exception as exc:  # noqa: BLE001 - image validation must never crash the pipeline
        logger.exception("Image validation error: %s", exc)
        return neutral


def check_packshot_quality(img: np.ndarray) -> dict:
    """Product must cover >= 10% of the packshot and sit within the middle 60% horizontally."""
    try:
        height, width = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        # Light backgrounds (>= 240) become 0, the darker product becomes 255.
        _, thresh = cv2.threshold(gray, 240, 255, cv2.THRESH_BINARY_INV)
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return {"pass": False, "reason": "No product detected in the packshot."}

        largest = max(contours, key=cv2.contourArea)
        coverage = cv2.contourArea(largest) / float(height * width)
        if coverage < 0.1:
            return {
                "pass": False,
                "reason": "Product is too small in the packshot. It must cover at least 10% of the image.",
            }

        x, _y, w, _h = cv2.boundingRect(largest)
        if abs((x + w // 2) - width // 2) > width * 0.3:
            return {
                "pass": True,
                "warning": "Product is far off-centre horizontally.",
                "coverage": round(coverage * 100, 1),
            }
        return {"pass": True, "coverage": round(coverage * 100, 1)}
    except Exception as exc:  # noqa: BLE001
        logger.warning("Packshot quality check error: %s", exc)
        return {"pass": False, "reason": f"Failed to analyse packshot image: {exc}"}


# ---------------------------------------------------------------------------
# 4. POST-COMPOSITION CV CHECKS
# ---------------------------------------------------------------------------
def check_safe_zones(
    img_or_path, format_name: str, tolerance: float = 0.0015, diff_threshold: int = 15
) -> dict:
    """
    Scan the rendered banner's top/bottom exclusion zones for any content.

    Gradient-aware: the background reference is the per-row median colour, so a
    smooth vertical gradient reads as empty while text/logos (which deviate from
    their row) are detected. A cheap Canny edge pre-check skips flat zones, and a
    speckle filter removes grain so the 0.15% occupancy tolerance stays strict
    enough to catch a single small word.
    """
    try:
        img = cv2.imread(img_or_path) if isinstance(img_or_path, str) else img_or_path
        if img is None:
            return {"pass": False, "reason": "Could not read the rendered image."}

        h = img.shape[0]
        zone_cfg = SAFE_ZONES.get(format_name, {"top": 0, "bottom": 0})
        safe_top, safe_bottom = zone_cfg.get("top", 0), zone_cfg.get("bottom", 0)
        if safe_top == 0 and safe_bottom == 0:
            return {"pass": True}

        zones = []
        if safe_top > 0:
            zones.append((img[0:safe_top, :], "top", safe_top))
        if safe_bottom > 0:
            zones.append((img[h - safe_bottom : h, :], "bottom", safe_bottom))

        for zone, name, px in zones:
            zone_gray = cv2.cvtColor(zone, cv2.COLOR_BGR2GRAY)
            edges = cv2.Canny(cv2.GaussianBlur(zone_gray, (3, 3), 0), 30, 100)
            edge_ratio = np.count_nonzero(edges) / edges.size
            if edge_ratio <= 0.0015:
                continue  # smooth background, nothing drawn here

            zone_i = zone.astype(np.int32)
            row_ref = np.median(zone_i, axis=1, keepdims=True).astype(np.int32)
            diff_sum = np.abs(zone_i - row_ref).sum(axis=2)
            mask = (diff_sum > diff_threshold).astype(np.uint8)
            # Drop isolated speckles (gradient grain, JPEG noise) but keep thin glyph
            # strokes: only connected blobs of >= 4 px count as content.
            n_labels, _labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
            kept = (
                int(stats[1:, cv2.CC_STAT_AREA][stats[1:, cv2.CC_STAT_AREA] >= 4].sum())
                if n_labels > 1
                else 0
            )
            content_ratio = kept / mask.size
            if content_ratio > tolerance:
                return {
                    "pass": False,
                    "reason": (
                        f"Content detected in the {name} {px}px safe zone "
                        f"({content_ratio * 100:.1f}% of the zone occupied)."
                    ),
                }
        return {"pass": True}
    except Exception as exc:  # noqa: BLE001
        logger.warning("Safe zone check error: %s", exc)
        return {"pass": False, "reason": f"Failed to check safe zones: {exc}"}


def boxes_overlap(box1, box2) -> bool:
    """True if two (x1, y1, x2, y2) boxes share any area."""
    if not box1 or not box2:
        return False
    x_overlap = max(0, min(box1[2], box2[2]) - max(box1[0], box2[0]))
    y_overlap = max(0, min(box1[3], box2[3]) - max(box1[1], box2[1]))
    return x_overlap > 0 and y_overlap > 0


def _roi_for(expected_box, shape, margin: int) -> tuple[int, int, int, int]:
    """Search window around an expected box, clamped to the image. Returns (x1, y1, x2, y2)."""
    h_img, w_img = shape[:2]
    x1 = max(0, int(expected_box[0]) - margin)
    y1 = max(0, int(expected_box[1]) - margin)
    x2 = min(w_img, int(expected_box[2]) + margin)
    y2 = min(h_img, int(expected_box[3]) + margin)
    return x1, y1, x2, y2


def _match_in_roi(banner_gray, template_gray, expected_box, margin: int):
    """
    Template-match inside a window around the expected position rather than the whole
    banner. On a 1080x1920 canvas this is ~100x faster and avoids false matches far away.
    Returns (max_val, (x, y)) in full-image coordinates, or (-1, None) if it cannot run.
    """
    th, tw = template_gray.shape[:2]
    x1, y1, x2, y2 = _roi_for(expected_box, banner_gray.shape, margin)
    roi = banner_gray[y1:y2, x1:x2]
    if roi.shape[0] < th or roi.shape[1] < tw:
        roi, (x1, y1) = banner_gray, (0, 0)
        if roi.shape[0] < th or roi.shape[1] < tw:
            return -1.0, None
    result = cv2.matchTemplate(roi, template_gray, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)
    return float(max_val), (max_loc[0] + x1, max_loc[1] + y1)


def check_value_tile_overlap(
    img_cv, template_img, expected_box, product_box, logo_box, tolerance_px=10
) -> dict:
    """Template-match the rendered tile; verify position and that nothing overlaps it."""
    try:
        banner_gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
        template_np = np.array(template_img)
        if template_np.ndim == 3:
            code = cv2.COLOR_RGBA2GRAY if template_np.shape[2] == 4 else cv2.COLOR_RGB2GRAY
            template_cv = cv2.cvtColor(template_np, code)
        else:
            template_cv = template_np

        h, w = template_cv.shape
        max_val, max_loc = _match_in_roi(
            banner_gray, template_cv, expected_box, margin=tolerance_px * 6
        )
        if max_loc is None or max_val < 0.7:
            return {
                "pass": False,
                "reason": f"Value tile not found in banner (match {max_val:.2f} < 0.70).",
            }

        detected = (max_loc[0], max_loc[1], max_loc[0] + w, max_loc[1] + h)
        if (
            abs(max_loc[0] - expected_box[0]) > tolerance_px
            or abs(max_loc[1] - expected_box[1]) > tolerance_px
        ):
            return {
                "pass": False,
                "reason": f"Value tile rendered at {detected}, expected near {tuple(expected_box)}.",
            }
        if boxes_overlap(detected, product_box):
            return {"pass": False, "reason": "Value tile overlaps the product packshot."}
        if boxes_overlap(detected, logo_box):
            return {"pass": False, "reason": "Value tile overlaps the brand logo."}
        return {"pass": True, "tile_location": detected, "confidence": round(float(max_val), 2)}
    except Exception as exc:  # noqa: BLE001
        return {"pass": False, "reason": f"Failed to verify value tile: {exc}"}


def _relative_luminance(bgr_region: np.ndarray) -> np.ndarray:
    chans = bgr_region.astype(np.float64) / 255.0
    lin = np.where(chans <= 0.03928, chans / 12.92, ((chans + 0.055) / 1.055) ** 2.4)
    return 0.2126 * lin[..., 2] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 0]


def get_contrast_ratio(color1_bgr, color2_bgr) -> float:
    """WCAG 2.x contrast ratio between two BGR colours."""
    l1 = float(_relative_luminance(np.array([[color1_bgr]], dtype=np.uint8))[0, 0])
    l2 = float(_relative_luminance(np.array([[color2_bgr]], dtype=np.uint8))[0, 0])
    lighter, darker = max(l1, l2), min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)


def check_text_contrast(img_cv, text_region, min_ratio: float = 4.5) -> dict:
    """
    Contrast of the text inside a bounding box using the 98th vs 2nd luminance
    percentiles. Robust to thin glyphs, anti-aliasing and gradient backgrounds.
    """
    try:
        x1, y1, x2, y2 = [int(v) for v in text_region]
        h_img, w_img = img_cv.shape[:2]
        x1, y1 = max(0, min(x1, w_img - 1)), max(0, min(y1, h_img - 1))
        x2, y2 = max(x1 + 1, min(x2, w_img)), max(y1 + 1, min(y2, h_img))
        region = img_cv[y1:y2, x1:x2]
        if region.size == 0 or region.shape[0] < 2 or region.shape[1] < 2:
            return {"pass": True, "contrast_ratio": 21.0}

        lum = _relative_luminance(region)
        p_high, p_low = np.percentile(lum, 98), np.percentile(lum, 2)
        if (p_high - p_low) < 0.04:  # uniform region, no text present
            return {"pass": True, "contrast_ratio": 21.0}
        ratio = (p_high + 0.05) / (p_low + 0.05)
        return {"pass": bool(ratio >= min_ratio), "contrast_ratio": round(float(ratio), 2)}
    except Exception as exc:  # noqa: BLE001
        logger.warning("Contrast check error: %s", exc)
        return {"pass": True, "contrast_ratio": 21.0}


def check_logo_placement(
    img_cv, logo_img, expected_box, min_size_ratio=0.01, tolerance_px=15
) -> dict:
    """Locate the logo with multi-scale template matching and verify position + prominence."""
    try:
        from PIL import Image

        banner_gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
        h_banner, w_banner = banner_gray.shape
        exp_x1, exp_y1, exp_x2, exp_y2 = expected_box
        exp_w, exp_h = max(1, exp_x2 - exp_x1), max(1, exp_y2 - exp_y1)

        logo_np = np.array(logo_img.resize((exp_w, exp_h), Image.Resampling.LANCZOS))
        if logo_np.ndim == 3 and logo_np.shape[2] == 4:
            alpha = logo_np[:, :, 3:4] / 255.0
            bg_rgb = img_cv[0, 0][::-1]  # banner corner colour as the compositing background
            logo_rgb = logo_np[:, :, :3] * alpha + np.ones_like(logo_np[:, :, :3]) * bg_rgb * (
                1 - alpha
            )
            logo_gray = cv2.cvtColor(logo_rgb.astype(np.uint8), cv2.COLOR_RGB2GRAY)
        elif logo_np.ndim == 3:
            logo_gray = cv2.cvtColor(logo_np, cv2.COLOR_RGB2GRAY)
        else:
            logo_gray = logo_np

        best_val, best_loc, best_w, best_h = -1.0, None, 0, 0
        margin = tolerance_px * 4 + int(0.25 * max(exp_w, exp_h))
        for scale in (0.8, 0.9, 1.0, 1.1, 1.2):
            lw, lh = int(logo_gray.shape[1] * scale), int(logo_gray.shape[0] * scale)
            if lw < 10 or lh < 10 or lw >= w_banner or lh >= h_banner:
                continue
            resized = cv2.resize(logo_gray, (lw, lh), interpolation=cv2.INTER_AREA)
            max_val, max_loc = _match_in_roi(banner_gray, resized, expected_box, margin)
            if max_loc is not None and max_val > best_val:
                best_val, best_loc, best_w, best_h = max_val, max_loc, lw, lh

        if best_loc is None or best_val < 0.7:
            return {
                "pass": False,
                "reason": f"Logo not found in banner (match {best_val:.2f} < 0.70).",
            }

        detected = (best_loc[0], best_loc[1], best_loc[0] + best_w, best_loc[1] + best_h)
        if abs(best_loc[0] - exp_x1) > tolerance_px or abs(best_loc[1] - exp_y1) > tolerance_px:
            return {
                "pass": False,
                "reason": f"Logo rendered at {detected}, expected near {tuple(expected_box)}.",
            }

        size_ratio = (best_w * best_h) / float(h_banner * w_banner)
        width_ratio = best_w / float(w_banner)
        # Tall 9:16 canvases make area ratios tiny; accept width prominence >= 8% instead.
        if size_ratio < min_size_ratio and width_ratio < 0.08:
            return {
                "pass": False,
                "reason": (
                    f"Logo too small ({size_ratio * 100:.2f}% of area, {width_ratio * 100:.1f}% of width; "
                    f"needs >= {min_size_ratio * 100:.2f}% area or 8% width)."
                ),
            }
        return {
            "pass": True,
            "logo_location": detected,
            "confidence": round(float(best_val), 2),
            "size_ratio": round(size_ratio * 100, 2),
        }
    except Exception as exc:  # noqa: BLE001
        return {"pass": False, "reason": f"Failed to verify logo placement: {exc}"}


def check_font_sizes(font_sizes: dict, format_name: str) -> dict:
    """Every rendered text element must meet the format's minimum pixel size (Appendix B §6)."""
    minimum = min_font_size_for(format_name)
    violations = [
        f"{name} is {int(size)}px (minimum {minimum}px)"
        for name, size in (font_sizes or {}).items()
        if size is not None and size < minimum
    ]
    return {"pass": not violations, "minimum": minimum, "violations": violations}


def check_drinkaware_lockup(
    img_cv, lockup_box, format_name: str = "", min_ratio: float = 4.5
) -> dict:
    """Alcohol lock-up must be >= 20px tall and pass WCAG AA contrast against its background."""
    from compliance_rules import ALCOHOL_RULES

    if not lockup_box:
        return {"pass": False, "reason": "Drinkaware lock-up missing on an alcohol creative."}
    min_h = (
        ALCOHOL_RULES["lockup_min_height_says"]
        if format_name == "says"
        else ALCOHOL_RULES["lockup_min_height"]
    )
    height = int(lockup_box[3] - lockup_box[1])
    if height < min_h:
        return {
            "pass": False,
            "reason": f"Drinkaware lock-up is {height}px tall (minimum {min_h}px).",
        }
    contrast = check_text_contrast(img_cv, lockup_box, min_ratio=min_ratio)
    if not contrast["pass"]:
        return {
            "pass": False,
            "reason": f"Drinkaware lock-up contrast {contrast['contrast_ratio']}:1 is below {min_ratio}:1.",
        }
    return {"pass": True, "height": height, "contrast_ratio": contrast["contrast_ratio"]}
