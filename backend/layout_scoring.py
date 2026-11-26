"""
layout_scoring.py - Quantified design quality ("does this look professional?").

Compliance tells you a creative is *allowed*; this module estimates whether it
is *good*. It scores a rendered creative on five classical design heuristics,
all computed with OpenCV/NumPy so it runs in milliseconds and needs no model:

  balance     - how close the visual centre of mass sits to the canvas centre
                (and to the rule-of-thirds lines) using a saliency map
  breathing   - share of calm/uniform area around the content (white space)
  hierarchy   - headline is clearly larger than subhead, which is larger than
                the tag (ratios from the composer's font sizes)
  harmony     - hue relationship between background and product palette
  legibility  - measured WCAG contrast of each text box (from validator)

The aggregate `design_score` (0-100) and the per-dimension breakdown are
returned to the UI as an explainable "designer's second opinion".
"""

from __future__ import annotations

import logging

import numpy as np

logger = logging.getLogger(__name__)

WEIGHTS = {
    "balance": 0.25,
    "breathing": 0.20,
    "hierarchy": 0.20,
    "harmony": 0.15,
    "legibility": 0.20,
}


def _balance_score(img) -> tuple[float, dict]:
    from cv_core import saliency_map

    sal = saliency_map(img)
    if sal is None:
        return 60.0, {}
    h, w = sal.shape
    total = float(sal.sum()) + 1e-6
    ys, xs = np.mgrid[0:h, 0:w]
    cx = float((sal * xs).sum() / total) / w  # 0..1
    cy = float((sal * ys).sum() / total) / h
    # Distance from the canvas centre (0 = perfect) and from the nearest thirds line.
    centre_dist = ((cx - 0.5) ** 2 + (cy - 0.5) ** 2) ** 0.5
    thirds_dist = min(abs(cx - 1 / 3), abs(cx - 2 / 3)) + min(abs(cy - 1 / 3), abs(cy - 2 / 3))
    score = 100 * max(0.0, 1 - min(centre_dist / 0.35, thirds_dist / 0.45))
    return round(score, 1), {"centre_of_mass": [round(cx, 3), round(cy, 3)]}


def _breathing_score(img) -> tuple[float, dict]:
    from cv_core import busyness_score

    b = busyness_score(img)
    # A professional retail creative sits around 0.25-0.45 busyness: not empty, not chaotic.
    busy = b.get("busyness", 0.5)
    if busy <= 0.45:
        score = 100 - max(0.0, (0.15 - busy)) * 200  # slight penalty when almost empty
    else:
        score = max(0.0, 100 - (busy - 0.45) * 220)
    return round(float(score), 1), {"busyness": busy, "edge_density": b.get("edge_density")}


def _hierarchy_score(font_sizes: dict) -> tuple[float, dict]:
    head = font_sizes.get("headline")
    sub = font_sizes.get("subhead")
    tag = font_sizes.get("tesco_tag") or font_sizes.get("clubcard_disclaimer")
    if not head:
        return 50.0, {}
    score = 100.0
    ratios = {}
    if sub:
        ratios["headline/subhead"] = round(head / sub, 2)
        if head / sub < 1.4:
            score -= 25
        elif head / sub > 3.0:
            score -= 10
    if tag:
        ratios["subhead/tag"] = round((sub or head) / tag, 2)
        if (sub or head) / tag < 1.15:
            score -= 15
    return round(score, 1), ratios


def _harmony_score(background_rgb, palette) -> tuple[float, dict]:
    from cv_core import palette_harmony

    if not palette:
        return 70.0, {}
    harmony = palette_harmony([tuple(background_rgb), tuple(palette[0])])
    return float(harmony.get("score", 70)), {"scheme": harmony.get("scheme")}


def _legibility_score(contrast_ratios: dict) -> tuple[float, dict]:
    if not contrast_ratios:
        return 80.0, {}
    scores = []
    for ratio in contrast_ratios.values():
        if ratio >= 7.0:
            scores.append(100)
        elif ratio >= 4.5:
            scores.append(85)
        else:
            scores.append(30)
    return round(float(np.mean(scores)), 1), {"min_contrast": min(contrast_ratios.values())}


def score_creative(
    img, layout_meta: dict, background_rgb, palette, contrast_ratios: dict | None = None
) -> dict:
    """
    Score a rendered creative. Never raises; returns neutral values on failure.

    Returns {"design_score": int, "breakdown": {dimension: {"score", "weight", ...evidence}}, "verdict": str}
    """
    try:
        results = {}
        results["balance"] = _balance_score(img)
        results["breathing"] = _breathing_score(img)
        results["hierarchy"] = _hierarchy_score(layout_meta.get("font_sizes") or {})
        results["harmony"] = _harmony_score(background_rgb, palette)
        results["legibility"] = _legibility_score(contrast_ratios or {})

        total = sum(results[k][0] * WEIGHTS[k] for k in WEIGHTS)
        breakdown = {
            k: {"score": results[k][0], "weight": WEIGHTS[k], **results[k][1]} for k in WEIGHTS
        }
        total_int = int(round(total))
        if total_int >= 85:
            verdict = "Agency-grade"
        elif total_int >= 70:
            verdict = "Professional"
        elif total_int >= 55:
            verdict = "Acceptable"
        else:
            verdict = "Needs work"
        return {"design_score": total_int, "breakdown": breakdown, "verdict": verdict}
    except Exception as exc:  # noqa: BLE001
        logger.debug("Design scoring skipped: %s", exc)
        return {"design_score": None, "breakdown": {}, "verdict": "unscored"}
