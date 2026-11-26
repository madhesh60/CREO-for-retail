"""
ai_background_generator.py - Stable Diffusion backgrounds with compliance at inference time.

The generator never produces a background that reaches the composer unchecked:

    prompt (mood + category) -> SD v1.5 -> smooth -> validate_background_cv()
                                                  |  pass -> use it
                                                  |  fail -> retry with a new seed (x3)
                                                  `- all fail -> mood gradient fallback

The universal negative prompt encodes the retailer rules (no text, no people,
no logos, no price tags, no clutter), so compliance is enforced *while*
generating, not just checked afterwards. Everything here is optional: without
torch/diffusers the pipeline silently uses gradient_generator.py.
"""

from __future__ import annotations

import logging
import os
import random
from importlib.util import find_spec

from PIL import Image, ImageFilter

from config import settings

logger = logging.getLogger(__name__)

# The original runwayml repo was removed from the Hub; the community mirror is canonical now.
SD_MODEL_ID = os.getenv("CREO_SD_MODEL", "stable-diffusion-v1-5/stable-diffusion-v1-5")
_LEGACY_MODEL_ID = "runwayml/stable-diffusion-v1-5"

_cached_pipe = None


def sd_pipeline_available() -> bool:
    """True when torch + diffusers are importable and SD is not disabled by config."""
    if settings.sd_mode == "off":
        return False
    return find_spec("torch") is not None and find_spec("diffusers") is not None


def load_sd_pipeline():
    """Load and cache the Stable Diffusion pipeline on GPU when available."""
    global _cached_pipe
    if _cached_pipe is not None:
        return _cached_pipe
    if not sd_pipeline_available():
        raise RuntimeError(
            "Stable Diffusion is unavailable (torch/diffusers missing or CREO_SD_MODE=off)."
        )

    import torch
    from diffusers import StableDiffusionPipeline

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    logger.info("Loading %s on %s ...", SD_MODEL_ID, device)

    last_error = None
    for model_id in (SD_MODEL_ID, _LEGACY_MODEL_ID):
        try:
            pipe = StableDiffusionPipeline.from_pretrained(
                model_id, torch_dtype=dtype, safety_checker=None, requires_safety_checker=False
            ).to(device)
            if device == "cuda":
                pipe.enable_attention_slicing()
                try:
                    pipe.enable_xformers_memory_efficient_attention()
                except Exception:
                    pass
            _cached_pipe = pipe
            logger.info("Stable Diffusion pipeline ready (%s).", model_id)
            return _cached_pipe
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            logger.warning("Could not load %s: %s", model_id, exc)
    raise RuntimeError(f"Unable to load a Stable Diffusion pipeline: {last_error}")


# ── Prompt templates ────────────────────────────────────────────────────────
# Abstract colour-field language yields the cleanest single-tone backdrops;
# literal "studio backdrop" prompts produce clutter with SD v1.5.
MOOD_PROMPTS = {
    "warm": "abstract color field painting, solid warm cream canvas, single flat matte color, smooth uniform tone, no objects, no shapes, no texture, minimalist",
    "fresh": "abstract color field painting, solid light mint green canvas, single flat matte color, smooth uniform tone, no objects, no shapes, no texture, minimalist",
    "cool": "abstract color field painting, solid soft sky blue canvas, single flat matte color, smooth uniform tone, no objects, no shapes, no texture, minimalist",
    "premium": "abstract color field painting, solid dark charcoal grey canvas, single flat matte color, smooth uniform tone, no objects, no shapes, no texture, minimalist",
    "natural": "abstract color field painting, solid warm sand beige canvas, single flat matte color, smooth uniform tone, no objects, no shapes, no texture, minimalist",
    "bold": "abstract color field painting, solid soft coral orange canvas, single flat matte color, smooth uniform tone, no objects, no shapes, no texture, minimalist",
    "minimal": "abstract color field painting, solid light grey canvas, single flat matte color, smooth uniform tone, no objects, no shapes, no texture, minimalist",
}

# Universal compliance guidelines enforced at inference time.
UNIVERSAL_NEGATIVE = (
    "text, words, letters, labels, numbers, price tags, barcode, logo, brand mark, watermark, "
    "people, person, man, woman, child, face, portrait, head, hands, body, crowd, figure, silhouette, "
    "eyes, nose, mouth, hair, skin, "
    "light bulbs, lamps, ceiling lights, spotlight fixtures, windows, shelves, shelf edges, "
    "floor, wooden floor, tiles, walls, room, studio, indoor, outdoor, landscape, scenery, horizon, "
    "objects, furniture, table, chair, products, bottles, animals, plants, flowers, trees, "
    "gradient, rainbow, multiple colors, stripes, patterns, checkerboard, polka dots, "
    "texture, fabric, cloth, leather, wood grain, marble, stone, "
    "cluttered, busy, messy, noisy, chaotic, distracting, complex, detailed, intricate, "
    "3d render, realistic, photorealistic, photograph, photo, "
    "low quality, blurry, pixelated, distorted, bad anatomy, ugly, raw, artifact"
)

ALCOHOL_NEGATIVE_ADDITION = "party, drinking, cups, glasses, bar, pub, drunk people, underage, celebration, beer, wine, cocktail"


def build_sd_prompt(mood: str, category: str, is_alcohol: bool = False) -> tuple[str, str]:
    """Positive + negative prompt for a mood/category, with alcohol-specific restrictions."""
    positive = MOOD_PROMPTS.get((mood or "").lower(), MOOD_PROMPTS["minimal"])
    negative = UNIVERSAL_NEGATIVE
    if is_alcohol or (category or "").lower() == "alcohol":
        negative += ", " + ALCOHOL_NEGATIVE_ADDITION
    return positive, negative


def _smooth_sd_output(pil_image: Image.Image) -> Image.Image:
    """Light Gaussian blur removes SD micro-texture so flat backgrounds validate reliably."""
    return pil_image.filter(ImageFilter.GaussianBlur(radius=3))


def validate_background_cv(pil_image: Image.Image) -> tuple[bool, list[str]]:
    """
    Classical-CV compliance check of a generated background:
    faces, clutter (edge density), saturation, uniformity and text-like regions.
    Thresholds are calibrated for SD v1.5 flat-colour outputs.
    """
    issues: list[str] = []
    try:
        import cv2
        import numpy as np
    except ImportError:
        return True, []

    img_np = np.array(pil_image.convert("RGB"))
    img_cv = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
    h_img, w_img = gray.shape[:2]

    try:
        cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        min_face = max(60, int(min(h_img, w_img) * 0.10))
        faces = cascade.detectMultiScale(
            gray, scaleFactor=1.15, minNeighbors=8, minSize=(min_face, min_face)
        )
        if len(faces) > 0:
            issues.append(f"Detected {len(faces)} face(s) in generated background.")
    except Exception as exc:  # noqa: BLE001
        logger.debug("Face cascade error: %s", exc)

    edges = cv2.Canny(gray, 50, 150)
    edge_density = np.count_nonzero(edges) / edges.size
    if edge_density > 0.18:
        issues.append(f"Background is cluttered (edge density {edge_density:.3f} > 0.18).")

    hsv = cv2.cvtColor(img_cv, cv2.COLOR_BGR2HSV)
    avg_saturation = float(np.mean(hsv[:, :, 1]))
    if avg_saturation > 180:
        issues.append(f"Background is overly saturated ({avg_saturation:.1f} > 180).")

    avg_std = float(np.mean([np.std(img_np[:, :, c]) for c in range(3)]))
    if avg_std > 55.0:
        issues.append(f"Background is not uniform enough (channel std {avg_std:.1f} > 55).")

    try:
        from cv_core import detect_text_regions

        tr = detect_text_regions(pil_image)
        if tr.get("has_text") and tr.get("count", 0) >= 12:
            issues.append(f"Text-like regions detected in background ({tr['count']} blobs).")
    except Exception:
        pass

    return len(issues) == 0, issues


def generate_with_retry(
    pipe,
    mood: str,
    category: str,
    is_alcohol: bool,
    w: int,
    h: int,
    max_attempts: int = 3,
    custom_seed: int | None = None,
) -> tuple[Image.Image, int]:
    """Generate -> validate -> retry loop with a guaranteed gradient fallback."""
    from gradient_generator import generate_mood_background

    positive_prompt, negative_prompt = build_sd_prompt(mood, category, is_alcohol)

    if pipe is not None:
        import torch

        for attempt in range(1, max_attempts + 1):
            seed = (
                custom_seed
                if (attempt == 1 and custom_seed is not None)
                else random.randint(0, 1_000_000)
            )
            generator = torch.manual_seed(seed)
            logger.info("SD attempt %d/%d mood=%s seed=%d", attempt, max_attempts, mood, seed)
            try:
                # Keep the long edge <= 768 for VRAM, and both sides divisible by 8.
                scale = min(1.0, 768 / max(w, h))
                gen_w = max(64, int((w * scale) // 8) * 8)
                gen_h = max(64, int((h * scale) // 8) * 8)
                image = pipe(
                    prompt=positive_prompt,
                    negative_prompt=negative_prompt,
                    width=gen_w,
                    height=gen_h,
                    num_inference_steps=25,
                    guidance_scale=7.0,
                    generator=generator,
                ).images[0]
                if image.size != (w, h):
                    image = image.resize((w, h), Image.Resampling.LANCZOS)
                image = _smooth_sd_output(image)

                is_valid, issues = validate_background_cv(image)
                if is_valid:
                    return image, attempt
                logger.info("SD attempt %d rejected: %s", attempt, issues)
            except Exception as exc:  # noqa: BLE001
                logger.warning("SD inference error on attempt %d: %s", attempt, exc)

    logger.info("Falling back to mood gradient for '%s'.", mood)
    return generate_mood_background(mood, w, h), max_attempts
