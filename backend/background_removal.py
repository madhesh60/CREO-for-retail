"""
background_removal.py - Packshot / logo background removal.

Primary: rembg (U^2-Net) when installed and not disabled via CREO_DISABLE_REMBG.
Fallback: a fast, vectorised colour-key that only removes background connected
to the image border (flood fill), so white labels *inside* a product survive.
Images that already carry transparency are returned untouched.
"""

from __future__ import annotations

import logging

import cv2
import numpy as np
from PIL import Image

from config import settings

logger = logging.getLogger(__name__)

try:
    from rembg import remove as _rembg_remove

    HAS_REMBG = True
except Exception as exc:  # noqa: BLE001 - optional dependency
    _rembg_remove = None
    HAS_REMBG = False
    logger.info("rembg not available (%s); using colour-key fallback.", exc)


def rembg_available() -> bool:
    return HAS_REMBG and not settings.disable_rembg


def has_transparency(img: Image.Image, threshold: int = 250) -> bool:
    """True if the image already has meaningful transparent pixels."""
    if img.mode not in ("RGBA", "LA", "P"):
        return False
    alpha = np.array(img.convert("RGBA"))[:, :, 3]
    return bool(alpha.min() < threshold and (alpha < threshold).mean() > 0.02)


def remove_bg_simple(img: Image.Image, bg_color=None, tol: int = 28) -> Image.Image:
    """
    Colour-key background removal, vectorised with NumPy + OpenCV flood fill.

    * `bg_color` defaults to the median colour of the four image corners.
    * Only background regions connected to the border are removed, so bright
      areas inside the product (labels, highlights) are preserved.
    * Edges get a 1px feather so the cut-out does not look jagged on gradients.
    """
    rgba = np.array(img.convert("RGBA"))
    h, w = rgba.shape[:2]
    rgb = rgba[:, :, :3].astype(np.int16)

    if bg_color is None:
        corners = np.array([rgb[0, 0], rgb[0, w - 1], rgb[h - 1, 0], rgb[h - 1, w - 1]])
        bg_color = np.median(corners, axis=0)
    bg = np.array(bg_color[:3], dtype=np.int16)

    close = (np.abs(rgb - bg).max(axis=2) <= tol).astype(np.uint8)  # 1 = background-coloured

    # Flood fill from every border pixel that is background-coloured.
    mask = np.zeros((h + 2, w + 2), np.uint8)
    seeds = [(x, 0) for x in range(0, w, max(1, w // 64))] + [
        (x, h - 1) for x in range(0, w, max(1, w // 64))
    ]
    seeds += [(0, y) for y in range(0, h, max(1, h // 64))] + [
        (w - 1, y) for y in range(0, h, max(1, h // 64))
    ]
    fill_src = close.copy()
    for x, y in seeds:
        if fill_src[y, x] == 1 and mask[y + 1, x + 1] == 0:
            cv2.floodFill(fill_src, mask, (x, y), 2, flags=4 | cv2.FLOODFILL_MASK_ONLY)
    background = mask[1:-1, 1:-1].astype(bool)

    if not background.any():  # nothing border-connected matched, fall back to global key
        background = close.astype(bool)

    alpha = rgba[:, :, 3].copy()
    alpha[background] = 0
    # Feather the boundary slightly.
    soft = cv2.GaussianBlur(alpha.astype(np.float32), (3, 3), 0)
    alpha = np.where(background, np.minimum(alpha, soft), alpha).astype(np.uint8)

    out = rgba.copy()
    out[:, :, 3] = alpha
    return Image.fromarray(out, "RGBA")


def remove_bg(img: Image.Image) -> Image.Image:
    """Remove the background of a packshot or logo, always returning RGBA."""
    if img is None:
        return img
    if has_transparency(img):
        return img.convert("RGBA")

    if rembg_available():
        try:
            result = _rembg_remove(img.convert("RGBA"))
            if isinstance(result, (bytes, bytearray)):
                import io

                result = Image.open(io.BytesIO(result))
            return result.convert("RGBA")
        except Exception as exc:  # noqa: BLE001
            logger.warning("rembg failed (%s); using colour-key fallback.", exc)

    return remove_bg_simple(img)
