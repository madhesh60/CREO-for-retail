"""
autopilot.py - Campaign-ready creatives from minimal input.

Give Autopilot a packshot and a logo and it writes the brief for you:

    classify product  ->  detect colour mood  ->  pick compliant copy  ->  choose tag
    (CNN / CLIP)          (KMeans + HSV)          (validated pool)        (allow-list)

The resulting spec goes through exactly the same compliance pipeline as a
hand-written one, so "autonomous" never means "unchecked". Alcohol products
automatically receive the mandatory Drinkaware lock-up; people in imagery still
require an explicit human confirmation (usage rights are a legal decision).
"""

from __future__ import annotations

import logging

from compliance_rules import TESCO_TAGS, VALUE_TILE_TYPES
from copy_engine import suggest_headlines
from mood_engine import analyse_product_mood
from validator import classify_image

logger = logging.getLogger(__name__)

# Product category -> the tag that reads most naturally for that category.
_DEFAULT_TAG = {
    "alcohol": "Available at Tesco",
    "beverage": "Available at Tesco",
    "food": "Only at Tesco",
    "personal_care": "Available at Tesco",
    "unknown": "Available at Tesco",
}


def build_autopilot_spec(products, overrides: dict | None = None) -> tuple[dict, dict]:
    """
    Build a complete, compliant spec from the primary packshot.

    `overrides` may pin any spec field the advertiser *does* care about
    (e.g. a Clubcard tile and price). Returns (spec, autopilot_meta).
    """
    overrides = {k: v for k, v in (overrides or {}).items() if v not in (None, "", "None")}
    primary = products[0]

    classification = classify_image(primary)
    category = classification.get("category") or "unknown"

    mood_result = analyse_product_mood(primary)
    mood = mood_result["mood"]

    copy = suggest_headlines(category if category != "unknown" else "food", mood, n=4)
    suggestions = copy["suggestions"] or [
        {"headline": "Made For Every Day", "subhead": "Quality you can taste"}
    ]
    chosen = suggestions[0]

    tag = overrides.get("tesco_tag") or _DEFAULT_TAG.get(category, "Available at Tesco")
    if tag not in TESCO_TAGS:
        tag = "Available at Tesco"

    tile = overrides.get("value_tile_type")
    if tile not in VALUE_TILE_TYPES:
        tile = None

    spec = {
        "main_message": overrides.get("main_message") or chosen["headline"],
        "sub_message": overrides.get("sub_message") or chosen["subhead"],
        "cta_text": overrides.get("cta_text") or "",
        "template": overrides.get("template") or "Standard",
        "tesco_tag": tag,
        "value_tile_type": tile,
        "value_tile_text": overrides.get("value_tile_text"),
        "clubcard_price": overrides.get("clubcard_price"),
        "regular_price": overrides.get("regular_price"),
        "clubcard_date": overrides.get("clubcard_date"),
        "background_color": overrides.get("background_color"),
        "formats": overrides.get("formats"),
        # Alcohol: the lock-up is a legal requirement, so Autopilot applies it automatically.
        "confirm_drinkaware": bool(classification.get("requires_drinkaware")),
        "confirm_people": bool(overrides.get("confirm_people", False)),
        "autopilot": True,
    }
    if spec["confirm_drinkaware"]:
        spec["is_alcohol"] = True
        spec["cta_text"] = ""  # keep alcohol creatives informational

    meta = {
        "category": category,
        "confidence": classification.get("confidence", 0.0),
        "mood": mood,
        "palette": [list(c) for c in mood_result["palette"][:3]],
        "headline": spec["main_message"],
        "subhead": spec["sub_message"],
        "tesco_tag": tag,
        "alternatives": suggestions[1:],
        "drinkaware_applied": spec["confirm_drinkaware"],
    }
    logger.info("Autopilot brief: %s / %s -> '%s'", category, mood, spec["main_message"])
    return spec, meta
