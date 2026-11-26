"""
formats.py - Output formats for Facebook and Instagram placements.

Each creative is *re-laid-out* per format by composer.py (not stretched): the
story format gets a vertical stack with the 200/250px exclusion zones, the
landscape format puts copy to the right of the product, and square / portrait
use the centred stack. Add a format here and the whole pipeline (layout, CV
checks, export, UI) picks it up.
"""

from __future__ import annotations

FORMATS: dict[str, tuple[int, int]] = {
    "facebook_feed": (1080, 1080),
    "instagram_post": (1200, 628),
    "instagram_portrait": (1080, 1350),
    # 9:16 story - dimensions fixed by the Tesco safe-zone rule (Appendix B §4) so the
    # 200px / 250px exclusion zones line up with Instagram / Facebook's own UI overlays.
    "instagram_story": (1080, 1920),
}

FORMAT_META: dict[str, dict] = {
    "facebook_feed": {
        "label": "Feed square",
        "channels": ["Facebook feed", "Instagram feed"],
        "ratio": "1:1",
        "layout": "centred stack",
    },
    "instagram_post": {
        "label": "Landscape link post",
        "channels": ["Facebook link post", "Instagram landscape"],
        "ratio": "1.91:1",
        "layout": "product left, copy right",
    },
    "instagram_portrait": {
        "label": "Portrait feed",
        "channels": ["Instagram feed (4:5)", "Facebook feed"],
        "ratio": "4:5",
        "layout": "centred stack",
    },
    "instagram_story": {
        "label": "Story / Reel",
        "channels": ["Instagram Stories", "Facebook Stories", "Reels cover"],
        "ratio": "9:16",
        "layout": "vertical stack with UI safe zones",
    },
}

DEFAULT_FORMATS = list(FORMATS.keys())


def resolve_formats(requested) -> list[str]:
    """Normalise a user-supplied list of format keys; unknown keys are ignored, empty -> all."""
    if not requested:
        return list(DEFAULT_FORMATS)
    if isinstance(requested, str):
        requested = [part.strip() for part in requested.split(",")]
    chosen = [f for f in requested if f in FORMATS]
    return chosen or list(DEFAULT_FORMATS)


def describe_formats() -> list[dict]:
    """JSON-ready list for GET /formats and the UI format picker."""
    return [
        {"key": key, "width": w, "height": h, **FORMAT_META.get(key, {})}
        for key, (w, h) in FORMATS.items()
    ]
