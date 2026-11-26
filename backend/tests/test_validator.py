"""Spec/structure validation and the post-composition CV checks."""

import cv2
import numpy as np
import pytest
from PIL import Image, ImageDraw

from validator import (
    boxes_overlap,
    check_font_sizes,
    check_logo_placement,
    check_safe_zones,
    check_text_contrast,
    check_value_tile_overlap,
    get_contrast_ratio,
    validate_spec,
    validate_text_content,
)


# ── validate_spec ───────────────────────────────────────────────────────────
def test_headline_and_subhead_mandatory():
    errors = validate_spec({})
    assert any("Headline is mandatory" in e for e in errors)
    assert any("Subhead is mandatory" in e for e in errors)


def test_valid_standard_spec_has_no_errors(base_spec):
    assert validate_spec(base_spec) == []


def test_cta_must_be_from_allow_list(base_spec):
    errors = validate_spec({**base_spec, "cta_text": "Shop now"})
    assert any("[E012]" in e and "promotional" in e for e in errors)
    assert validate_spec({**base_spec, "cta_text": "View range"}) == []


def test_clubcard_requirements(base_spec):
    spec = {**base_spec, "cta_text": "", "value_tile_type": "Clubcard Value Tile"}
    errors = validate_spec(spec)
    assert any("date is mandatory" in e for e in errors)
    assert any("price is required" in e for e in errors)

    bad_date = validate_spec({**spec, "clubcard_date": "45/13", "clubcard_price": "£3"})
    assert any("valid DD/MM" in e for e in bad_date)

    ok = validate_spec({**spec, "clubcard_date": "23/06", "clubcard_price": "£3.50"})
    assert ok == []

    with_cta = validate_spec(
        {**spec, "cta_text": "Learn more", "clubcard_date": "23/06", "clubcard_price": "£3.50"}
    )
    assert any("[E012]" in e for e in with_cta)


def test_clubcard_word_only_allowed_with_tile(base_spec):
    errors = validate_spec({**base_spec, "main_message": "Clubcard Prices here"})
    assert any("[E004]" in e for e in errors)


def test_new_tile_is_locked(base_spec):
    errors = validate_spec(
        {**base_spec, "value_tile_type": "New", "value_tile_text": "New arrival"}
    )
    assert any("locked" in e for e in errors)
    assert validate_spec({**base_spec, "value_tile_type": "New", "value_tile_text": "new"}) == []


def test_white_tile_requires_price(base_spec):
    assert any(
        "must contain a price" in e
        for e in validate_spec({**base_spec, "value_tile_type": "White Value Tile"})
    )
    assert (
        validate_spec(
            {**base_spec, "value_tile_type": "White Value Tile", "value_tile_text": "£1.50"}
        )
        == []
    )


def test_lep_template_rules(base_spec):
    lep = {
        **base_spec,
        "template": "LEP",
        "cta_text": "",
        "tesco_tag": "Only at Tesco",
        "background_color": "#ff0000",
    }
    errors = validate_spec(lep)
    assert any("white background" in e for e in errors)
    assert any("Selected stores. While stocks last." in e for e in errors)

    ok = {
        **base_spec,
        "template": "LEP",
        "cta_text": "",
        "tesco_tag": "Selected stores. While stocks last.",
    }
    assert validate_spec(ok) == []


def test_tag_must_be_from_allow_list(base_spec):
    errors = validate_spec({**base_spec, "tesco_tag": "Exclusive at Tesco"})
    assert any("[E009]" in e for e in errors)


# ── validate_text_content ───────────────────────────────────────────────────
def test_text_validation_reports_field_and_suggestion():
    res = validate_text_content("Win big", "Only £5", "Learn more")
    assert not res["valid"]
    fields = {issue["field"] for issue in res["issues"]}
    assert fields == {"headline", "subhead"}
    assert any("Try 'enjoy'" in e for e in res["errors"])


def test_asterisk_is_fine_print():
    res = validate_text_content("Great taste*", "Honestly", "")
    assert any("Asterisks" in e for e in res["errors"])


def test_clean_copy_passes():
    res = validate_text_content("Taste the Season", "Crafted with care", "Learn more")
    assert res["valid"] and res["issues"] == []


# ── geometry + contrast ─────────────────────────────────────────────────────
def test_boxes_overlap():
    assert boxes_overlap((0, 0, 10, 10), (5, 5, 15, 15))
    assert not boxes_overlap((0, 0, 10, 10), (11, 11, 20, 20))
    assert not boxes_overlap((0, 0, 10, 10), (10, 0, 20, 10))  # touching edges


def test_contrast_ratio_extremes():
    assert get_contrast_ratio((0, 0, 0), (255, 255, 255)) >= 21.0
    assert get_contrast_ratio((204, 204, 204), (255, 255, 255)) < 4.5


def test_check_text_contrast_on_regions():
    img = np.full((100, 200, 3), 255, dtype=np.uint8)
    cv2.rectangle(img, (70, 40), (130, 60), (0, 0, 0), -1)
    assert check_text_contrast(img, (50, 30, 150, 70))["pass"]

    low = np.full((100, 200, 3), 255, dtype=np.uint8)
    cv2.rectangle(low, (70, 40), (130, 60), (240, 240, 240), -1)
    assert not check_text_contrast(low, (50, 30, 150, 70))["pass"]


def test_check_font_sizes():
    assert check_font_sizes({"headline": 60, "tesco_tag": 20}, "instagram_story")["pass"]
    res = check_font_sizes({"headline": 60, "clubcard_disclaimer": 16}, "facebook_feed")
    assert not res["pass"] and "clubcard_disclaimer" in res["violations"][0]


def test_value_tile_template_matching():
    banner = np.full((500, 500), 255, dtype=np.uint8)
    banner[200:250, 300:400] = 100
    banner[220:230, 320:380] = 200
    banner[240:245, 340:360] = 50
    template = np.full((50, 100), 100, dtype=np.uint8)
    template[20:30, 20:80] = 200
    template[40:45, 40:60] = 50
    img_cv = cv2.cvtColor(banner, cv2.COLOR_GRAY2BGR)
    tpl = Image.fromarray(template)
    expected = (300, 200, 400, 250)

    assert check_value_tile_overlap(
        img_cv, tpl, expected, (100, 100, 250, 400), (200, 50, 300, 100)
    )["pass"]
    shifted = check_value_tile_overlap(
        img_cv, tpl, (200, 200, 300, 250), (100, 100, 250, 400), (200, 50, 300, 100)
    )
    assert not shifted["pass"]
    overlap = check_value_tile_overlap(
        img_cv, tpl, expected, (280, 220, 350, 300), (200, 50, 300, 100)
    )
    assert not overlap["pass"] and "packshot" in overlap["reason"]


def test_logo_placement_matching():
    banner = np.full((500, 500, 3), 255, dtype=np.uint8)
    logo_img = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    ImageDraw.Draw(logo_img).ellipse([10, 10, 90, 90], fill=(0, 83, 159, 255))
    logo_np = np.array(logo_img)
    alpha = logo_np[:, :, 3:4] / 255.0
    banner[50:150, 200:300] = (
        logo_np[:, :, :3] * alpha + banner[50:150, 200:300] * (1 - alpha)
    ).astype(np.uint8)
    # Banner array is RGB here; the logo is symmetric blue so channel order does not matter for matching.
    assert check_logo_placement(banner, logo_img, (200, 50, 300, 150), min_size_ratio=0.01)["pass"]
    assert not check_logo_placement(banner, logo_img, (100, 50, 200, 150), min_size_ratio=0.01)[
        "pass"
    ]
    # A 20px logo on a 500px banner is below both the area floor and the 8% width floor.
    tiny_banner = np.full((500, 500, 3), 255, dtype=np.uint8)
    tiny = logo_img.resize((20, 20))
    tiny_np = np.array(tiny)
    a = tiny_np[:, :, 3:4] / 255.0
    tiny_banner[50:70, 200:220] = (
        tiny_np[:, :, :3] * a + tiny_banner[50:70, 200:220] * (1 - a)
    ).astype(np.uint8)
    too_small = check_logo_placement(tiny_banner, tiny, (200, 50, 220, 70))
    assert not too_small["pass"] and "too small" in too_small["reason"]


def test_safe_zones_gradient_passes_and_text_fails():
    from gradient_generator import generate_mood_background

    for mood in ("bold", "cool", "minimal"):
        bg = generate_mood_background(mood, 1080, 1920)
        arr = cv2.cvtColor(np.array(bg), cv2.COLOR_RGB2BGR)
        assert check_safe_zones(arr, "instagram_story")["pass"], mood

    bad = generate_mood_background("bold", 1080, 1920).copy()
    ImageDraw.Draw(bad).text((300, 1800), "ILLEGAL FOOTER TEXT BLOCK", fill=(0, 0, 0))
    arr_bad = cv2.cvtColor(np.array(bad), cv2.COLOR_RGB2BGR)
    res = check_safe_zones(arr_bad, "instagram_story")
    assert not res["pass"] and "bottom" in res["reason"]


@pytest.mark.parametrize("fmt", ["facebook_feed", "instagram_post", "instagram_portrait"])
def test_safe_zones_not_applicable_for_feed_formats(fmt):
    arr = np.zeros((100, 100, 3), dtype=np.uint8)
    assert check_safe_zones(arr, fmt)["pass"]
