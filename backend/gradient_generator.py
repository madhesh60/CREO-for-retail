"""
gradient_generator.py - Deterministic, retail-quality gradient backgrounds.

Roles in the pipeline
---------------------
1. Default background engine: every creative gets a mood-matched gradient even
   on a laptop without a GPU.
2. Guaranteed fallback: if Stable Diffusion is unavailable or its output fails
   the CV compliance check three times, this module is the last resort.
3. Variation engine: `generate_variation_background` derives alternative
   palettes from the product's own dominant colours so "Suggest variations"
   produces visibly different, still harmonious options without any AI model.
"""

from __future__ import annotations

import colorsys

import numpy as np
from PIL import Image

RGB = tuple[int, int, int]


def _clamp(c) -> RGB:
    return tuple(max(0, min(255, int(round(v)))) for v in c)  # type: ignore[return-value]


def _mix(a: RGB, b: RGB, t: float) -> RGB:
    return _clamp(tuple(a[i] + (b[i] - a[i]) * t for i in range(3)))


def _shift_hue(rgb: RGB, degrees: float, sat_scale: float = 1.0, val_scale: float = 1.0) -> RGB:
    r, g, b = [v / 255.0 for v in rgb]
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    h = (h + degrees / 360.0) % 1.0
    s = max(0.0, min(1.0, s * sat_scale))
    v = max(0.0, min(1.0, v * val_scale))
    return _clamp(tuple(x * 255 for x in colorsys.hsv_to_rgb(h, s, v)))


# ---------------------------------------------------------------------------
# CORE GRADIENT ENGINE
# ---------------------------------------------------------------------------
def generate_gradient_background(
    width: int,
    height: int,
    colour_top: RGB,
    colour_bottom: RGB,
    gradient_type: str = "linear_vertical",
    noise_strength: float = 1.5,
) -> Image.Image:
    """
    Smooth two-colour gradient as an RGB PIL image.

    gradient_type: linear_vertical | linear_horizontal | radial | diagonal
    noise_strength: tiny deterministic grain so flat areas do not band. Kept low
    so PNG exports compress well under the 500 KB limit.
    """
    c_top, c_bot = _clamp(colour_top), _clamp(colour_bottom)

    if gradient_type == "linear_horizontal":
        alpha = np.tile(np.linspace(0.0, 1.0, width, dtype=np.float32)[np.newaxis, :], (height, 1))
    elif gradient_type == "radial":
        cy, cx = height / 2.0, width / 2.0
        ys = np.arange(height, dtype=np.float32) - cy
        xs = np.arange(width, dtype=np.float32) - cx
        yy, xx = np.meshgrid(ys, xs, indexing="ij")
        alpha = np.clip(np.sqrt(yy**2 + xx**2) / np.sqrt(cy**2 + cx**2), 0.0, 1.0)
    elif gradient_type == "diagonal":
        v = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, np.newaxis]
        h = np.linspace(0.0, 1.0, width, dtype=np.float32)[np.newaxis, :]
        alpha = np.clip((v + h) / 2.0, 0.0, 1.0)
    else:  # linear_vertical (default)
        alpha = np.tile(np.linspace(0.0, 1.0, height, dtype=np.float32)[:, np.newaxis], (1, width))

    channels = [c_top[i] + (c_bot[i] - c_top[i]) * alpha for i in range(3)]

    if noise_strength > 0:
        rng = np.random.default_rng(seed=0)
        noise = rng.normal(0, noise_strength, (height, width)).astype(np.float32)
        channels = [ch + noise for ch in channels]

    arr = np.stack([np.clip(ch, 0, 255).astype(np.uint8) for ch in channels], axis=2)
    return Image.fromarray(arr, mode="RGB")


# ---------------------------------------------------------------------------
# MOOD-DRIVEN SHORTHAND
# ---------------------------------------------------------------------------
def generate_mood_background(
    mood: str, width: int, height: int, gradient_type: str = "linear_vertical"
) -> Image.Image:
    """Gradient matched to one of the seven CREO moods (unknown moods fall back to 'cool')."""
    from mood_engine import MOOD_STYLES  # local import avoids a circular dependency

    style = MOOD_STYLES.get(mood, MOOD_STYLES["cool"])
    return generate_gradient_background(
        width, height, style["bg_top"], style["bg_bottom"], gradient_type
    )


# ---------------------------------------------------------------------------
# VARIATION ENGINE
# ---------------------------------------------------------------------------
VARIATION_STYLES = [
    {"name": "Mood gradient", "gradient_type": "linear_vertical", "source": "mood"},
    {"name": "Product-tinted radial", "gradient_type": "radial", "source": "palette_tint"},
    {"name": "Analogous diagonal", "gradient_type": "diagonal", "source": "palette_analogous"},
    {
        "name": "Complementary accent",
        "gradient_type": "linear_horizontal",
        "source": "palette_complement",
    },
]


def derive_palette_gradient(palette: list[RGB], variant: str) -> tuple[RGB, RGB]:
    """
    Turn the product's dominant colours into a background pair that keeps the
    product readable: a pale tint on one end and a richer tone on the other.
    """
    dominant = _clamp(palette[0]) if palette else (120, 170, 220)
    white, black = (255, 255, 255), (20, 20, 30)

    if variant == "palette_analogous":
        shifted = _shift_hue(dominant, 30, sat_scale=0.8)
        return _mix(shifted, white, 0.78), _mix(_shift_hue(dominant, -20), black, 0.15)
    if variant == "palette_complement":
        comp = _shift_hue(dominant, 180, sat_scale=0.55)
        return _mix(comp, white, 0.80), _mix(comp, black, 0.25)
    # palette_tint (default): soft tint of the dominant colour fading to a deeper shade
    return _mix(dominant, white, 0.82), _mix(dominant, black, 0.20)


def generate_variation_background(
    mood: str, palette: list[RGB], variation_index: int, width: int, height: int
) -> tuple[Image.Image, dict]:
    """Return (background, style_info) for the n-th suggested variation."""
    style = VARIATION_STYLES[variation_index % len(VARIATION_STYLES)]
    if style["source"] == "mood":
        bg = generate_mood_background(mood, width, height, style["gradient_type"])
    else:
        top, bottom = derive_palette_gradient(palette, style["source"])
        bg = generate_gradient_background(width, height, top, bottom, style["gradient_type"])
    return bg, {
        "name": style["name"],
        "gradient_type": style["gradient_type"],
        "source": style["source"],
    }
