"""Colour-key background removal: border-connected background only, interior preserved."""

import numpy as np
from PIL import Image, ImageDraw

from background_removal import has_transparency, remove_bg, remove_bg_simple


def test_simple_removal_keeps_white_label_inside_product():
    img = Image.new("RGBA", (200, 200), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([50, 30, 150, 170], fill=(200, 30, 30, 255))  # product
    d.rectangle([80, 80, 120, 120], fill=(255, 255, 255, 255))  # white label inside product

    out = remove_bg_simple(img)
    arr = np.array(out)
    assert arr[5, 5, 3] == 0  # corner background removed
    assert arr[100, 100, 3] == 255  # interior white label preserved
    assert arr[100, 60, 3] == 255  # product body opaque


def test_remove_bg_skips_images_that_already_have_transparency():
    img = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse([20, 20, 80, 80], fill=(10, 200, 10, 255))
    assert has_transparency(img)
    out = remove_bg(img)
    assert np.array(out)[50, 50, 3] == 255 and np.array(out)[2, 2, 3] == 0


def test_remove_bg_returns_rgba():
    img = Image.new("RGB", (120, 120), (255, 255, 255))
    ImageDraw.Draw(img).rectangle([30, 30, 90, 90], fill=(0, 0, 200))
    out = remove_bg(img)
    assert out.mode == "RGBA"
    assert np.array(out)[1, 1, 3] == 0
