"""Exports must be under 500 KB for both PNG and JPEG, even for noisy full-size stories."""

import base64

import numpy as np
from PIL import Image

from exporter import MAX_EXPORT_KB, export_both, export_image, export_image_bytes


def _noisy_story() -> Image.Image:
    rng = np.random.default_rng(1)
    arr = rng.integers(0, 255, size=(1920, 1080, 3), dtype=np.uint8)  # worst case for PNG
    return Image.fromarray(arr, "RGB")


def test_png_and_jpeg_under_limit_for_noise():
    result = export_both(_noisy_story())
    assert result["within_limit"]
    assert result["sizes_kb"]["png"] <= MAX_EXPORT_KB
    assert result["sizes_kb"]["jpg"] <= MAX_EXPORT_KB
    assert base64.b64decode(result["png"])[:8] == b"\x89PNG\r\n\x1a\n"
    assert base64.b64decode(result["jpg"])[:2] == b"\xff\xd8"


def test_lossless_png_kept_when_small():
    img = Image.new("RGBA", (800, 800), (120, 180, 220, 255))
    data, meta = export_image_bytes(img, "PNG")
    assert meta["colors"] == "truecolor" and meta["within_limit"] and meta["scale"] == 1.0
    assert len(data) / 1024 <= MAX_EXPORT_KB


def test_legacy_base64_helper_round_trips():
    img = Image.new("RGB", (64, 64), (200, 10, 10))
    b64 = export_image(img, "JPEG")
    assert base64.b64decode(b64)[:2] == b"\xff\xd8"
