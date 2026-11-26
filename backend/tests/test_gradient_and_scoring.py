"""Gradient engine, variation palettes, mood mapping and design scoring."""

import numpy as np
from PIL import Image

from gradient_generator import (
    VARIATION_STYLES,
    derive_palette_gradient,
    generate_gradient_background,
    generate_mood_background,
    generate_variation_background,
)
from layout_scoring import score_creative
from mood_engine import MOOD_STYLES, analyse_product_mood, map_colour_to_mood
from tests.conftest import make_product


def test_all_moods_render():
    for mood in MOOD_STYLES:
        img = generate_mood_background(mood, 120, 80)
        assert img.size == (120, 80) and img.mode == "RGB"


def test_gradient_types():
    for kind in ("linear_vertical", "linear_horizontal", "radial", "diagonal"):
        img = generate_gradient_background(
            64, 48, (255, 255, 255), (0, 0, 0), kind, noise_strength=0
        )
        assert img.size == (64, 48)
    vertical = np.array(
        generate_gradient_background(10, 50, (255, 255, 255), (0, 0, 0), noise_strength=0)
    )
    assert vertical[0, 0].mean() > vertical[-1, 0].mean()


def test_variations_are_visually_distinct():
    palette = [(220, 120, 40), (180, 90, 30)]
    images = [
        generate_variation_background("warm", palette, i, 64, 64)[0]
        for i in range(len(VARIATION_STYLES))
    ]
    means = [tuple(np.array(img).reshape(-1, 3).mean(axis=0).round()) for img in images]
    assert len(set(means)) == len(means)


def test_palette_gradient_has_light_top_and_darker_bottom():
    top, bottom = derive_palette_gradient([(220, 120, 40)], "palette_tint")
    assert sum(top) > sum(bottom)


def test_mood_mapping_rules():
    assert map_colour_to_mood((0, 0, 0)) == "premium"
    assert map_colour_to_mood((255, 255, 255)) == "minimal"
    assert map_colour_to_mood((100, 190, 120)) == "fresh"
    assert map_colour_to_mood((100, 170, 220)) == "cool"
    result = analyse_product_mood(make_product())
    assert result["mood"] in MOOD_STYLES and result["palette"]


def test_design_score_is_bounded_and_explainable():
    img = Image.new("RGB", (400, 400), (240, 240, 240))
    meta = {"font_sizes": {"headline": 60, "subhead": 30, "tesco_tag": 20}}
    result = score_creative(
        img, meta, (240, 240, 240), [(220, 120, 40)], {"headline": 9.0, "subhead": 5.0}
    )
    assert 0 <= result["design_score"] <= 100
    assert set(result["breakdown"]) == {
        "balance",
        "breathing",
        "hierarchy",
        "harmony",
        "legibility",
    }
    assert result["verdict"] in {"Agency-grade", "Professional", "Acceptable", "Needs work"}
