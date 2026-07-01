"""
gradient_generator.py
=====================
Gradient Background Generator for CREO.

Purpose
-------
Produces smooth, retail-quality gradient backgrounds as PIL Images.
This module serves TWO distinct roles in the pipeline:

  Role 1 — Immediate upgrade
    Replaces the old flat single-colour background_generator.py.
    The mood engine calls this directly so every creative gets a
    mood-appropriate gradient even before Stable Diffusion is set up.

  Role 2 — Guaranteed safe fallback
    If Stable Diffusion (Phase 3) generates a background that fails CV
    validation three times, this function is the last-resort fallback
    so the demo never crashes or returns a blank image.

Gradient Types
--------------
  linear_vertical   → colour flows top → bottom  (most common, cleanest)
  linear_horizontal → colour flows left → right
  radial            → colour radiates from the centre outward

Dependencies
------------
  - Pillow    (already in req.txt)
  - numpy     (already in req.txt)

Usage
-----
  from gradient_generator import generate_gradient_background, generate_mood_background
  from mood_engine import MOOD_STYLES

  # Direct usage with explicit colours:
  bg = generate_gradient_background(1080, 1080, (255, 235, 195), (230, 150, 60))

  # Mood-driven shorthand (most common usage):
  bg = generate_mood_background("warm", 1080, 1080)

  # Full-spec usage from generate_creatives.py:
  style = MOOD_STYLES["fresh"]
  bg    = generate_gradient_background(W, H, style["bg_top"], style["bg_bottom"])
"""

import numpy as np
from PIL import Image


# ---------------------------------------------------------------------------
# CORE GRADIENT ENGINE
# ---------------------------------------------------------------------------

def generate_gradient_background(
    width:          int,
    height:         int,
    colour_top:     tuple[int, int, int],
    colour_bottom:  tuple[int, int, int],
    gradient_type:  str = "linear_vertical",
    noise_strength: float = 4.0,
) -> Image.Image:
    """
    Generates a smooth gradient background image.

    Parameters
    ----------
    width, height : int
        Output image dimensions in pixels.
    colour_top : (R, G, B)
        Starting colour.  For vertical: top of image.
        For horizontal: left edge.  For radial: centre.
    colour_bottom : (R, G, B)
        Ending colour.  For vertical: bottom of image.
        For horizontal: right edge.  For radial: outer ring.
    gradient_type : str
        One of: "linear_vertical", "linear_horizontal", "radial".
        Defaults to "linear_vertical" — cleanest for retail ads.
    noise_strength : float
        Adds a tiny amount of grain so the gradient doesn't look
        machine-generated / flat.  0.0 = perfectly smooth.
        Default 4.0 — barely visible but adds professional texture.

    Returns
    -------
    PIL.Image in RGB mode, sized (width, height).
    """

    # ── Clamp colours to valid 0-255 range ────────────────────────────────────
    c_top = tuple(max(0, min(255, int(v))) for v in colour_top)
    c_bot = tuple(max(0, min(255, int(v))) for v in colour_bottom)

    # ── Build a (height, width) alpha map: 0.0 at start, 1.0 at end ──────────
    # alpha[y, x] tells us "how far along the gradient are we at this pixel?"
    if gradient_type == "linear_vertical":
        # alpha increases from top (0) to bottom (1)
        alpha = np.linspace(0.0, 1.0, height, dtype=np.float32)    # shape: (H,)
        alpha = np.tile(alpha[:, np.newaxis], (1, width))           # shape: (H, W)

    elif gradient_type == "linear_horizontal":
        # alpha increases from left (0) to right (1)
        alpha = np.linspace(0.0, 1.0, width, dtype=np.float32)     # shape: (W,)
        alpha = np.tile(alpha[np.newaxis, :], (height, 1))          # shape: (H, W)

    elif gradient_type == "radial":
        # alpha = 0 at centre, 1 at max distance from centre
        cy, cx = height / 2.0, width / 2.0
        ys = np.arange(height, dtype=np.float32) - cy
        xs = np.arange(width,  dtype=np.float32) - cx
        YY, XX = np.meshgrid(ys, xs, indexing="ij")                # shape: (H, W)
        dist   = np.sqrt(YY ** 2 + XX ** 2)
        max_dist = np.sqrt(cy ** 2 + cx ** 2)
        alpha  = np.clip(dist / max_dist, 0.0, 1.0)               # shape: (H, W)

    else:
        # Unrecognised type — fall back to vertical
        alpha = np.linspace(0.0, 1.0, height, dtype=np.float32)
        alpha = np.tile(alpha[:, np.newaxis], (1, width))

    # ── Interpolate each channel between colour_top and colour_bottom ─────────
    r = c_top[0] + (c_bot[0] - c_top[0]) * alpha   # shape: (H, W)
    g = c_top[1] + (c_bot[1] - c_top[1]) * alpha
    b = c_top[2] + (c_bot[2] - c_top[2]) * alpha

    # ── Optional subtle noise (adds organic texture) ──────────────────────────
    if noise_strength > 0:
        rng   = np.random.default_rng(seed=0)        # deterministic seed → same every run
        noise = rng.normal(0, noise_strength, (height, width)).astype(np.float32)
        r = r + noise
        g = g + noise
        b = b + noise

    # ── Clip and convert to uint8 ──────────────────────────────────────────────
    r = np.clip(r, 0, 255).astype(np.uint8)
    g = np.clip(g, 0, 255).astype(np.uint8)
    b = np.clip(b, 0, 255).astype(np.uint8)

    # ── Stack channels into (H, W, 3) and wrap in PIL ─────────────────────────
    img_array = np.stack([r, g, b], axis=2)            # shape: (H, W, 3)
    return Image.fromarray(img_array, mode="RGB")


# ---------------------------------------------------------------------------
# MOOD-DRIVEN SHORTHAND
# ---------------------------------------------------------------------------

def generate_mood_background(
    mood:  str,
    width: int,
    height: int,
    gradient_type: str = "linear_vertical",
) -> Image.Image:
    """
    Generates a gradient background matched to a named CREO mood.

    This is the most convenient entry point from generate_creatives.py.
    It looks up the mood in MOOD_STYLES and calls generate_gradient_background().

    Parameters
    ----------
    mood : str
        One of the seven mood names: warm, fresh, cool, premium,
        natural, bold, minimal.  Unknown values fall back to "cool".
    width, height : int
        Output image dimensions in pixels.
    gradient_type : str
        Gradient direction (see generate_gradient_background for options).

    Returns
    -------
    PIL.Image in RGB mode.

    Example
    -------
    bg = generate_mood_background("warm", 1080, 1080)
    """
    # Import here to avoid circular imports (mood_engine → gradient_generator → mood_engine)
    from mood_engine import MOOD_STYLES

    style = MOOD_STYLES.get(mood, MOOD_STYLES["cool"])

    return generate_gradient_background(
        width          = width,
        height         = height,
        colour_top     = style["bg_top"],
        colour_bottom  = style["bg_bottom"],
        gradient_type  = gradient_type,
    )


# ---------------------------------------------------------------------------
# LEGACY COMPATIBILITY WRAPPER
# ---------------------------------------------------------------------------
# generate_creatives.py currently calls:
#     from background_generator import generate_background
# We leave background_generator.py untouched and let this module be
# imported explicitly where the new mood-aware path is needed.
# No changes to existing callers required.
# ---------------------------------------------------------------------------
