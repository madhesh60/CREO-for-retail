"""Classical computer-vision core."""

from PIL import Image, ImageDraw, ImageFilter

import cv_core as cc
from tests.conftest import make_product


def test_quality_metrics_rank_sharp_above_blurry():
    sharp = Image.new("RGB", (300, 300), (255, 255, 255))
    ImageDraw.Draw(sharp).text((20, 130), "SHARP TEXT 123456", fill=(0, 0, 0))
    blurry = sharp.filter(ImageFilter.GaussianBlur(5))
    assert cc.image_quality_metrics(sharp)["focus"] > cc.image_quality_metrics(blurry)["focus"]
    assert cc.is_blurry(blurry) and not cc.is_blurry(sharp)


def test_text_region_detection_has_fallback():
    dense = Image.new("RGB", (400, 200), (255, 255, 255))
    d = ImageDraw.Draw(dense)
    for i in range(4):
        d.text((10, 10 + i * 40), "THE QUICK BROWN FOX JUMPS 1234567890", fill=(0, 0, 0))
    plain = Image.new("RGB", (400, 200), (120, 60, 200))
    tr_dense, tr_plain = cc.detect_text_regions(dense), cc.detect_text_regions(plain)
    assert tr_dense["count"] > tr_plain["count"] and tr_dense["has_text"]
    assert not tr_plain["has_text"]
    assert isinstance(tr_dense["text_ratio"], float)


def test_saliency_and_layout_helpers():
    prod = make_product()
    sal = cc.saliency_map(prod)
    assert sal is not None and sal.shape == (600, 400) and sal.min() >= 0.0 and sal.max() <= 1.0001
    bbox = cc.salient_bbox(prod)
    assert bbox and bbox[2] > bbox[0] and bbox[3] > bbox[1]
    assert cc.find_flattest_region(prod, 120, 120) is not None
    trimmed = cc.auto_trim(prod)
    assert trimmed.size[0] <= prod.size[0] and trimmed.size[1] <= prod.size[1]


def test_colour_intelligence():
    prod = make_product()
    dc = cc.dominant_colors(prod, k=5)
    assert dc and "rgb" in dc[0]
    harmony = cc.palette_harmony(dc)
    assert "scheme" in harmony and 0 <= harmony["score"] <= 100
    assert cc.wcag_contrast_ratio((0, 0, 0), (255, 255, 255)) == 21.0
    colour, ratio, ok = cc.nearest_compliant_text_color((255, 255, 255))
    assert ok and ratio >= 4.5
    assert cc.simulate_colorblindness(prod, "deuteranopia").size == prod.size


def test_no_false_positive_faces_on_product():
    assert cc.detect_faces(make_product())["count"] == 0
