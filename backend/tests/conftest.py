"""
Shared fixtures. Environment is pinned *before* any backend module is imported so
config.settings sees deterministic values (no Stable Diffusion, fast colour-key
background removal, CORS wide open for the test client).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("CREO_ENV", "test")
os.environ.setdefault("CREO_SD_MODE", "off")
os.environ.setdefault("CREO_DISABLE_REMBG", "1")
os.environ.setdefault("CORS_ORIGINS", "*")
os.environ.setdefault("GENERATED_DIR", str(Path(__file__).resolve().parent / "_generated"))
os.environ.setdefault("LOG_LEVEL", "ERROR")

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import pytest  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402


def make_product(color=(220, 120, 40), size=(400, 600)) -> Image.Image:
    """A bottle-like opaque product on a white background (exercises background removal)."""
    img = Image.new("RGBA", size, (255, 255, 255, 255))
    d = ImageDraw.Draw(img)
    w, h = size
    d.rectangle([int(w * 0.3), int(h * 0.17), int(w * 0.7), int(h * 0.92)], fill=color + (255,))
    d.ellipse([int(w * 0.4), int(h * 0.07), int(w * 0.6), int(h * 0.2)], fill=(180, 90, 30, 255))
    return img


def make_logo() -> Image.Image:
    lg = Image.new("RGBA", (200, 100), (255, 255, 255, 0))
    ImageDraw.Draw(lg).ellipse([20, 20, 180, 80], fill=(0, 83, 159, 255))
    return lg


@pytest.fixture
def product() -> Image.Image:
    return make_product()


@pytest.fixture
def logo() -> Image.Image:
    return make_logo()


@pytest.fixture
def base_spec() -> dict:
    return {
        "main_message": "Taste the Season",
        "sub_message": "Crafted with care",
        "cta_text": "Learn more",
        "tesco_tag": "Only at Tesco",
        "template": "Standard",
    }


def png_bytes(img: Image.Image) -> bytes:
    import io

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
