"""
campaign_pack.py - Package a generated creative set as a campaign-ready ZIP.

The archive is what an advertiser would hand to a retail media team:

    creo_campaign_<timestamp>.zip
    ├── facebook_feed.png / .jpg
    ├── instagram_post.png / .jpg
    ├── instagram_portrait.png / .jpg
    ├── instagram_story.png / .jpg
    ├── manifest.json            formats, dimensions, file sizes, spec, engine info
    └── compliance_report.json   every rule checked per format with measured evidence
"""

from __future__ import annotations

import base64
import io
import json
import zipfile
from datetime import datetime, timezone

from config import settings
from formats import FORMAT_META, FORMATS


def _safe_spec(spec: dict) -> dict:
    """Drop internal/ephemeral keys before writing the spec into the manifest."""
    hidden = {"sd_seed", "detected_mood", "confirm_people", "confirm_drinkaware"}
    return {k: v for k, v in (spec or {}).items() if k not in hidden and v not in (None, "")}


def build_compliance_report(validation: dict) -> dict:
    """Human + machine readable audit: one entry per format, one line per rule checked."""
    formats = {}
    for fmt, result in (validation.get("format_compliance") or {}).items():
        formats[fmt] = {
            "pass": result.get("pass"),
            "errors": result.get("errors", []),
            "checks": result.get("checks", []),
            "design": result.get("design"),
        }
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "engine": {"name": settings.app_name, "version": settings.version},
        "overall_pass": bool(validation.get("valid")),
        "stage": validation.get("stage"),
        "content_gate": {
            "errors": validation.get("errors", []),
            "warnings": validation.get("warnings", []),
            "issues": validation.get("issues", []),
            "category": validation.get("category"),
            "category_confidence": validation.get("confidence"),
            "alcohol": validation.get("is_alcohol", False),
        },
        "mood": validation.get("mood"),
        "palette": validation.get("palette"),
        "background_source": validation.get("background_source"),
        "design_score": validation.get("design_score"),
        "formats": formats,
    }


def build_campaign_pack(outputs: dict, spec: dict, extra: dict | None = None) -> tuple[bytes, str]:
    """Return (zip_bytes, filename) for all exported formats in `outputs`."""
    validation = outputs.get("validation") or {}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    filename = f"creo_campaign_{stamp}.zip"

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "engine": {"name": settings.app_name, "version": settings.version},
        "spec": _safe_spec(spec),
        "mood": validation.get("mood"),
        "category": validation.get("category"),
        "background_source": validation.get("background_source"),
        "design_score": validation.get("design_score"),
        "formats": [],
    }
    if extra:
        manifest.update(extra)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fmt in FORMATS:
            item = outputs.get(fmt)
            if not item or "png" not in item:
                continue
            zf.writestr(f"{fmt}.png", base64.b64decode(item["png"]))
            zf.writestr(f"{fmt}.jpg", base64.b64decode(item["jpg"]))
            w, h = FORMATS[fmt]
            manifest["formats"].append(
                {
                    "key": fmt,
                    "label": FORMAT_META.get(fmt, {}).get("label", fmt),
                    "channels": FORMAT_META.get(fmt, {}).get("channels", []),
                    "width": w,
                    "height": h,
                    "files": {"png": f"{fmt}.png", "jpg": f"{fmt}.jpg"},
                    "sizes_kb": item.get("sizes_kb"),
                    "design_score": (item.get("design") or {}).get("design_score"),
                }
            )
        zf.writestr("manifest.json", json.dumps(manifest, indent=2, default=str))
        zf.writestr(
            "compliance_report.json",
            json.dumps(build_compliance_report(validation), indent=2, default=str),
        )
    return buf.getvalue(), filename
