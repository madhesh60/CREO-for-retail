"""
exporter.py - Size-guaranteed PNG + JPEG export.

The brief requires downloadable PNG *and* JPEG under 500 KB. JPEG is easy
(quality ladder); PNG of a 1080x1920 photo-realistic creative is not. The PNG
strategy therefore escalates: lossless -> palette quantisation (256/128/64
colours with Floyd-Steinberg dithering) -> gentle downscale. Every export
returns metadata describing which step was needed so the UI can show it.
"""

from __future__ import annotations

import base64
import io
import logging

from PIL import Image

from compliance_rules import EXPORT_RULES

logger = logging.getLogger(__name__)

MAX_EXPORT_KB = EXPORT_RULES["max_file_kb"]


def _flatten(img: Image.Image) -> Image.Image:
    """Composite any transparency on white; final creatives are always opaque."""
    if img.mode == "RGB":
        return img
    if img.mode in ("RGBA", "LA", "P"):
        rgba = img.convert("RGBA")
        base = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        return Image.alpha_composite(base, rgba).convert("RGB")
    return img.convert("RGB")


def _png_bytes(img: Image.Image, colors: int | None) -> bytes:
    buf = io.BytesIO()
    if colors:
        quant = img.quantize(
            colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG
        )
        quant.save(buf, format="PNG", optimize=True, compress_level=9)
    else:
        img.save(buf, format="PNG", optimize=True, compress_level=9)
    return buf.getvalue()


def _jpeg_bytes(img: Image.Image, quality: int) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality, optimize=True, progressive=True)
    return buf.getvalue()


def export_image_bytes(
    img: Image.Image, fmt: str = "PNG", max_size_kb: int = MAX_EXPORT_KB
) -> tuple[bytes, dict]:
    """
    Encode `img` as PNG or JPEG guaranteed (where physically possible) to be
    under `max_size_kb`. Returns (bytes, meta).
    """
    fmt = fmt.upper()
    if fmt == "JPG":
        fmt = "JPEG"
    if fmt not in ("PNG", "JPEG"):
        fmt = "PNG"

    limit = max_size_kb * 1024
    flat = _flatten(img)
    meta = {"format": fmt, "width": flat.width, "height": flat.height, "scale": 1.0}

    if fmt == "JPEG":
        best = None
        work = flat
        for scale in (1.0, 0.9, 0.8, 0.7):
            if scale != 1.0:
                work = flat.resize(
                    (int(flat.width * scale), int(flat.height * scale)), Image.Resampling.LANCZOS
                )
            for quality in (92, 88, 84, 80, 75, 70, 65, 60, 55, 50, 45, 40):
                data = _jpeg_bytes(work, quality)
                if best is None or len(data) < len(best[0]):
                    best = (
                        data,
                        {
                            "quality": quality,
                            "scale": scale,
                            "width": work.width,
                            "height": work.height,
                        },
                    )
                if len(data) <= limit:
                    meta.update(best[1])
                    meta.update({"size_kb": round(len(data) / 1024, 1), "within_limit": True})
                    return data, meta
        data, info = best
        meta.update(info)
        meta.update({"size_kb": round(len(data) / 1024, 1), "within_limit": False})
        logger.warning(
            "JPEG export could not reach %d KB (got %.1f KB)", max_size_kb, len(data) / 1024
        )
        return data, meta

    # PNG ladder: lossless -> palette -> downscale.
    best = None
    work = flat
    for scale in (1.0, 0.85, 0.7, 0.6, 0.5):
        if scale != 1.0:
            work = flat.resize(
                (int(flat.width * scale), int(flat.height * scale)), Image.Resampling.LANCZOS
            )
        for colors in (None, 256, 128, 64):
            if scale != 1.0 and colors is None:
                continue  # lossless at reduced scale never beats palette at full scale
            data = _png_bytes(work, colors)
            info = {
                "colors": colors or "truecolor",
                "scale": scale,
                "width": work.width,
                "height": work.height,
            }
            if best is None or len(data) < len(best[0]):
                best = (data, info)
            if len(data) <= limit:
                meta.update(info)
                meta.update({"size_kb": round(len(data) / 1024, 1), "within_limit": True})
                return data, meta
    data, info = best
    meta.update(info)
    meta.update({"size_kb": round(len(data) / 1024, 1), "within_limit": False})
    logger.warning("PNG export could not reach %d KB (got %.1f KB)", max_size_kb, len(data) / 1024)
    return data, meta


def export_image(img: Image.Image, format: str = "PNG", max_size_kb: int = MAX_EXPORT_KB) -> str:  # noqa: A002
    """Backwards-compatible helper returning base64 text."""
    data, _meta = export_image_bytes(img, format, max_size_kb)
    return base64.b64encode(data).decode()


def export_both(img: Image.Image, max_size_kb: int = MAX_EXPORT_KB) -> dict:
    """Export PNG + JPEG and return base64 payloads with size metadata."""
    png_bytes, png_meta = export_image_bytes(img, "PNG", max_size_kb)
    jpg_bytes, jpg_meta = export_image_bytes(img, "JPEG", max_size_kb)
    return {
        "png": base64.b64encode(png_bytes).decode(),
        "jpg": base64.b64encode(jpg_bytes).decode(),
        "sizes_kb": {"png": png_meta["size_kb"], "jpg": jpg_meta["size_kb"]},
        "within_limit": bool(png_meta["within_limit"] and jpg_meta["within_limit"]),
        "export_meta": {"png": png_meta, "jpg": jpg_meta},
    }
