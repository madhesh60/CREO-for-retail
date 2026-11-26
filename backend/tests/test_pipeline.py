"""End-to-end pipeline runs (slow: full renders of every format)."""

import pytest

from autopilot import build_autopilot_spec
from formats import FORMATS
from generate_creatives import generate_all, generate_variations

pytestmark = pytest.mark.slow


def test_full_pipeline_exports_every_format(product, logo, base_spec):
    out = generate_all({**base_spec, "value_tile_type": "New"}, [product], logo)
    v = out["validation"]
    assert v["valid"] is True, v["errors"]
    assert v["exported_formats"] == list(FORMATS.keys())
    assert v["design_score"] is not None and 0 <= v["design_score"] <= 100
    assert v["background_source"] == "mood_gradient"
    for fmt in FORMATS:
        item = out[fmt]
        assert "png" in item and "jpg" in item
        assert item["sizes_kb"]["png"] <= 500 and item["sizes_kb"]["jpg"] <= 500
        compliance = v["format_compliance"][fmt]
        assert compliance["pass"] and compliance["checks"]
        assert all("measured" in c for c in compliance["checks"])


def test_banned_copy_blocks_before_any_render(product, logo):
    out = generate_all({"main_message": "Win a prize", "sub_message": "50% off"}, [product], logo)
    v = out["validation"]
    assert v["valid"] is False and v["stage"] == "content"
    assert all(fmt not in out for fmt in FORMATS)
    assert any("[E002]" in e for e in v["errors"])


def test_spec_errors_fail_fast(product, logo, base_spec):
    out = generate_all({**base_spec, "cta_text": "Shop now"}, [product], logo)
    assert out["validation"]["stage"] == "spec"
    assert any("[E012]" in e for e in out["validation"]["errors"])


def test_alcohol_keyword_adds_drinkaware_lockup(product, logo):
    spec = {
        "main_message": "Golden Lager Nights",
        "sub_message": "Brewed for sharing",
        "tesco_tag": "Available at Tesco",
        "value_tile_type": "Clubcard Value Tile",
        "clubcard_price": "£3.50",
        "clubcard_date": "23/06",
    }
    out = generate_all(spec, [product], logo, formats=["facebook_feed", "instagram_post"])
    v = out["validation"]
    assert v["valid"], (v["errors"], v["format_compliance"])
    assert v["is_alcohol"] is True
    for fmt in ("facebook_feed", "instagram_post"):
        rules = [c["rule"] for c in v["format_compliance"][fmt]["checks"]]
        assert any("Drinkaware" in r for r in rules)


def test_user_colour_always_wins(product, logo, base_spec):
    out = generate_all(
        {**base_spec, "background_color": "#00539F"}, [product], logo, formats=["facebook_feed"]
    )
    assert out["validation"]["background_source"] == "solid_colour"
    assert out["validation"]["exported_formats"] == ["facebook_feed"]


def test_format_subset_is_respected(product, logo, base_spec):
    out = generate_all(base_spec, [product], logo, formats=["instagram_story"])
    assert set(out["validation"]["format_compliance"]) == {"instagram_story"}


def test_variations_differ(product, logo, base_spec):
    variations = generate_variations(base_spec, [product], logo, n=3, formats=["facebook_feed"])
    assert len(variations) == 3
    styles = [v["style"]["name"] for v in variations]
    assert len(set(styles)) == 3
    pngs = [v["creatives"]["facebook_feed"]["png"] for v in variations]
    assert len(set(pngs)) == 3


def test_autopilot_builds_compliant_spec(product):
    spec, meta = build_autopilot_spec([product], {"value_tile_type": "New"})
    assert spec["main_message"] and spec["sub_message"]
    assert spec["tesco_tag"] in (
        "Only at Tesco",
        "Available at Tesco",
        "Selected stores. While stocks last.",
    )
    assert spec["value_tile_type"] == "New"
    assert meta["mood"] and "alternatives" in meta
