"""
mood_engine.py
==============
Colour Mood Engine for CREO.

Purpose
-------
Analyses an uploaded product packshot and answers two questions:
  1. What are the dominant colours in this product?          → extract_colour_palette()
  2. What "mood" do those colours communicate?              → map_colour_to_mood()

The detected mood is passed downstream to:
  - gradient_generator.py  (deterministic fallback backgrounds)
  - ai_background_generator.py  (Stable Diffusion prompt builder)

Mood Taxonomy
-------------
Seven moods cover the full retail colour space:

  warm     → oranges, reds, ambers, golds      (spices, coffee, beer, chocolate)
  fresh    → greens, lime, mint, spring tones  (produce, health drinks, salads)
  cool     → blues, aquas, silvers, icy tones  (water, skincare, dairy, spirits)
  premium  → deep navy, charcoal, dark purple  (wine, cosmetics, luxury goods)
  natural  → earthy browns, beige, terracotta  (organic, whole foods, grains)
  bold     → vivid reds, electric yellows      (energy drinks, snacks, sports)
  minimal  → near-white, very pale grey        (lifestyle brands, simple packs)

Dependencies
------------
  - Pillow          (already in req.txt)
  - numpy           (already in req.txt)
  - scikit-learn    (already in req.txt — needed for KMeans)
  - opencv-python   (already in req.txt)

Usage
-----
  from mood_engine import extract_colour_palette, map_colour_to_mood, MOOD_STYLES

  palette = extract_colour_palette(pil_image_or_numpy_array)
  mood    = map_colour_to_mood(palette[0])   # dominant colour decides mood
  style   = MOOD_STYLES[mood]
"""

import numpy as np
import cv2
from PIL import Image
from sklearn.cluster import KMeans


# ---------------------------------------------------------------------------
# MOOD STYLE DICTIONARY
# ---------------------------------------------------------------------------
# Each entry carries:
#   prompt      → fragment used in Stable Diffusion / gradient label
#   bg_top      → RGB tuple for the TOP (lighter) end of the gradient
#   bg_bottom   → RGB tuple for the BOTTOM (richer) end of the gradient
#   text_hint   → suggested text colour family for the composer
# ---------------------------------------------------------------------------

MOOD_STYLES: dict = {
    "warm": {
        "prompt": "warm golden amber sunset gradient, cosy retail backdrop",
        "bg_top":    (255, 235, 195),   # pale peach / cream
        "bg_bottom": (230, 150,  60),   # deep amber
        "text_hint": "dark",
    },
    "fresh": {
        "prompt": "fresh clean green nature gradient, healthy lifestyle backdrop",
        "bg_top":    (225, 245, 220),   # very pale green
        "bg_bottom": (100, 190, 120),   # medium leaf green
        "text_hint": "dark",
    },
    "cool": {
        "prompt": "cool icy blue aqua gradient, clean refreshing retail backdrop",
        "bg_top":    (215, 235, 250),   # very pale sky blue
        "bg_bottom": (100, 170, 220),   # medium steel blue
        "text_hint": "dark",
    },
    "premium": {
        "prompt": "deep luxury dark gradient, sophisticated premium retail backdrop",
        "bg_top":    ( 45,  45,  65),   # dark charcoal / midnight
        "bg_bottom": ( 15,  15,  25),   # near-black
        "text_hint": "light",
    },
    "natural": {
        "prompt": "earthy organic neutral gradient, wholesome artisan retail backdrop",
        "bg_top":    (235, 220, 200),   # warm cream / linen
        "bg_bottom": (180, 150, 110),   # mid-brown / terracotta
        "text_hint": "dark",
    },
    "bold": {
        "prompt": "vibrant bold energetic gradient, dynamic retail advertisement backdrop",
        "bg_top":    (255, 220,  60),   # vivid yellow
        "bg_bottom": (220,  50,  40),   # vivid red
        "text_hint": "light",
    },
    "minimal": {
        "prompt": "clean minimal soft white gradient, modern minimal retail backdrop",
        "bg_top":    (252, 252, 255),   # near white with cool cast
        "bg_bottom": (225, 225, 235),   # very light cool grey
        "text_hint": "dark",
    },
}


# ---------------------------------------------------------------------------
# STEP 1 — EXTRACT DOMINANT COLOURS FROM A PRODUCT IMAGE
# ---------------------------------------------------------------------------

def extract_colour_palette(
    image,
    n_colours: int = 5,
    sample_pixels: int = 4000,
) -> list[tuple[int, int, int]]:
    """
    Extracts the dominant colours from a product packshot using KMeans clustering.

    The function automatically strips away the background (white and near-white
    pixels, and transparent pixels if the image has an alpha channel) so that
    only the actual product colours influence the result.

    Parameters
    ----------
    image : PIL.Image | numpy.ndarray | str
        The product image.  Accepts:
          - PIL Image (RGBA or RGB)
          - numpy array (HxWxC, uint8)
          - file path string
    n_colours : int
        Number of dominant colours to extract.  Default 5.
    sample_pixels : int
        Maximum pixels sent to KMeans (downsampling for speed).  Default 4000.

    Returns
    -------
    list of (R, G, B) tuples, ordered most-dominant first.
    Falls back to [(168, 218, 239)] — the CREO default sky blue — on any error.
    """

    FALLBACK = [(168, 218, 239)]  # safe default: CREO light blue

    try:
        # ── 1. Normalise input to a numpy RGBA array ──────────────────────────
        if isinstance(image, str):
            image = Image.open(image).convert("RGBA")
        elif isinstance(image, np.ndarray):
            # OpenCV returns BGR; convert to RGB then wrap in PIL
            if image.ndim == 3 and image.shape[2] == 3:
                image = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB)).convert("RGBA")
            elif image.ndim == 3 and image.shape[2] == 4:
                image = Image.fromarray(image).convert("RGBA")
            else:
                return FALLBACK
        elif hasattr(image, "convert"):
            # PIL Image — convert to RGBA so alpha is always present
            image = image.convert("RGBA")
        else:
            return FALLBACK

        img_np = np.array(image)          # shape: (H, W, 4)
        r, g, b, a = img_np[:, :, 0], img_np[:, :, 1], img_np[:, :, 2], img_np[:, :, 3]

        # ── 2. Build a mask that removes background pixels ────────────────────
        # A pixel is considered background if:
        #   (a) it is fully transparent (alpha < 30), OR
        #   (b) it is very light / white  (all RGB channels > 230)
        #       — covers white-background product shots that weren't pre-removed
        transparent_mask = a < 30
        white_mask       = (r > 230) & (g > 230) & (b > 230)
        background_mask  = transparent_mask | white_mask

        # Keep only foreground pixels
        fg_r = r[~background_mask]
        fg_g = g[~background_mask]
        fg_b = b[~background_mask]

        # ── 3. Guard: if almost no foreground pixels, fall back ───────────────
        if fg_r.size < 50:
            print("[MoodEngine] Warning: Very few foreground pixels found. Using fallback palette.")
            return FALLBACK

        # ── 4. Stack into (N, 3) pixel array and optionally downsample ────────
        pixels = np.stack([fg_r, fg_g, fg_b], axis=1).astype(np.float32)

        if len(pixels) > sample_pixels:
            # Random subsample for speed — reproducible via fixed seed
            rng = np.random.default_rng(seed=42)
            idx = rng.choice(len(pixels), size=sample_pixels, replace=False)
            pixels = pixels[idx]

        # ── 5. KMeans clustering to find dominant colour centres ──────────────
        actual_k = min(n_colours, len(pixels))   # can't have more clusters than points
        kmeans = KMeans(n_clusters=actual_k, random_state=42, n_init="auto")
        kmeans.fit(pixels)

        centres   = kmeans.cluster_centers_              # shape: (k, 3)
        labels    = kmeans.labels_                        # shape: (N,)

        # ── 6. Sort clusters by population (most pixels first) ────────────────
        counts = np.bincount(labels)
        order  = np.argsort(counts)[::-1]                # descending

        palette = [
            tuple(int(c) for c in centres[i])
            for i in order
        ]

        return palette  # list of (R, G, B) tuples, most dominant first

    except Exception as exc:
        print(f"[MoodEngine] extract_colour_palette error: {exc}")
        return FALLBACK


# ---------------------------------------------------------------------------
# STEP 2 — MAP A DOMINANT COLOUR TO ONE OF SEVEN MOODS
# ---------------------------------------------------------------------------

def map_colour_to_mood(colour: tuple[int, int, int]) -> str:
    """
    Maps a single dominant RGB colour to one of the seven CREO moods.

    Decision logic uses HSV colour space because hue, saturation, and value
    are much more intuitive for mood mapping than raw RGB channels.

    Parameters
    ----------
    colour : (R, G, B) tuple with values 0-255.

    Returns
    -------
    str — one of: "warm", "fresh", "cool", "premium", "natural", "bold", "minimal"
    """

    r, g, b = [max(0, min(255, int(c))) for c in colour]

    # ── Convert to HSV for decision tree ──────────────────────────────────────
    # cv2.cvtColor expects a 3D array, so we create a 1×1 image
    pixel_bgr = np.array([[[b, g, r]]], dtype=np.uint8)
    pixel_hsv = cv2.cvtColor(pixel_bgr, cv2.COLOR_BGR2HSV)[0, 0]

    h = int(pixel_hsv[0])    # Hue          0-179  (OpenCV range)
    s = int(pixel_hsv[1])    # Saturation   0-255
    v = int(pixel_hsv[2])    # Value        0-255

    # ── RULE 1: Minimal — very light, very low saturation ─────────────────────
    # Near-white and pale-grey dominant colours.
    if v > 220 and s < 30:
        return "minimal"

    # ── RULE 2: Premium — very dark colours ───────────────────────────────────
    # Dark reds, dark blues, charcoal, near-black.
    if v < 60:
        return "premium"

    # ── RULE 3: Natural — low-mid saturation, warm earth tones ───────────────
    # Browns, beiges, tans, terracottas.
    # Hue 10-35 (orange-yellow range) with low-moderate saturation.
    if 10 <= h <= 35 and s < 140 and 60 <= v <= 200:
        return "natural"

    # ── RULE 4: Bold — extremely vivid saturated primaries ────────────────────
    # Only fires on colours that are BOTH highly saturated AND high-brightness.
    # This separates electric reds/yellows (bold) from rich ambers/golds (warm).
    #
    # Threshold reasoning:
    #   vivid red  (220,60,40)  → S=209, V=220  → fires  (bold) ✓
    #   amber      (255,190,60) → S=195, V=255  → does NOT fire (warm) ✓
    #   gold       (220,130,50) → S=197, V=220  → does NOT fire (warm) ✓
    #
    # s > 205 catches the most saturated primaries while leaving amber/gold below.
    # Threshold breakdown:
    #   vivid red  (220, 60,  40) → S=209 → fires bold  ✓
    #   amber      (255,190,  60) → S=195 → falls to warm ✓
    #   gold       (220,130,  50) → S=197 → falls to warm ✓
    # v > 150 additionally excludes dark, rich tones (those go to premium).
    if s > 205 and v > 150:
        # Only in the red-orange-yellow hue arc
        if h <= 35 or h >= 165:
            return "bold"

    # ── RULE 5: Warm — reds, oranges, ambers, golds ──────────────────────────
    # Catches the full warm hue arc (hue ≤ 25 = red/orange, hue ≥ 165 = near-red).
    # Also catches warm yellows (h 26-35) that didn't trigger bold above.
    if h <= 35 or h >= 165:
        return "warm"

    # ── RULE 6: Fresh — greens (any saturation) ───────────────────────────────
    if 35 < h <= 85:
        return "fresh"

    # ── RULE 7: Cool — blues, aquas, cyans ────────────────────────────────────
    if 85 < h <= 145:
        return "cool"

    # ── Default fallback (145-165 = blue-purple / indigo)
    return "cool"


# ---------------------------------------------------------------------------
# CONVENIENCE WRAPPER — analyse a product in one call
# ---------------------------------------------------------------------------

def analyse_product_mood(
    image,
    n_colours: int = 5,
) -> dict:
    """
    High-level wrapper used by generate_creatives.py.

    Runs the full palette extraction + mood mapping pipeline and returns
    a structured result dictionary ready to merge into the generation spec.

    Parameters
    ----------
    image : PIL.Image | numpy.ndarray | str
        The product packshot (primary product image).
    n_colours : int
        Number of palette colours to extract.  Default 5.

    Returns
    -------
    dict with keys:
        palette  → list of (R, G, B) tuples, most dominant first
        mood     → str, one of the seven CREO mood names
        style    → dict from MOOD_STYLES[mood]
        error    → str | None — set if something went wrong (mood still valid)

    Example return value
    --------------------
    {
        "palette": [(210, 60, 40), (240, 200, 160), (30, 30, 30)],
        "mood":    "bold",
        "style": {
            "prompt":    "vibrant bold energetic gradient, ...",
            "bg_top":    (255, 220, 60),
            "bg_bottom": (220, 50, 40),
            "text_hint": "light",
        },
        "error": None
    }
    """

    error = None

    try:
        palette = extract_colour_palette(image, n_colours=n_colours)
    except Exception as exc:
        print(f"[MoodEngine] analyse_product_mood — palette extraction failed: {exc}")
        palette = [(168, 218, 239)]
        error   = str(exc)

    dominant_colour = palette[0]

    try:
        mood = map_colour_to_mood(dominant_colour)
    except Exception as exc:
        print(f"[MoodEngine] analyse_product_mood — mood mapping failed: {exc}")
        mood  = "cool"
        error = str(exc)

    style = MOOD_STYLES.get(mood, MOOD_STYLES["cool"])

    print(
        f"[MoodEngine] Palette: {palette[:3]} | "
        f"Dominant: {dominant_colour} | "
        f"Mood: {mood}"
    )

    return {
        "palette":  palette,
        "mood":     mood,
        "style":    style,
        "error":    error,
    }
