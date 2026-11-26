"""
generate_samples.py - Produce the sample creatives shown in the README.

Runs the real pipeline (no Stable Diffusion required) on a packshot from the
dataset plus a synthetic brand logo, writing one JPEG per format to docs/samples
along with a contact sheet and the compliance report. Usage:

    python scripts/generate_samples.py [--packshot path/to/image.png]
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("CREO_SD_MODE", "off")
os.environ.setdefault("LOG_LEVEL", "WARNING")

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from autopilot import build_autopilot_spec  # noqa: E402
from campaign_pack import build_compliance_report  # noqa: E402
from formats import FORMATS  # noqa: E402
from generate_creatives import generate_all  # noqa: E402

SAMPLES = ROOT / "docs" / "samples"


def synthetic_logo() -> Image.Image:
    """A wordmark-style logo so the samples do not depend on any brand asset."""
    logo = Image.new("RGBA", (520, 180), (255, 255, 255, 0))
    draw = ImageDraw.Draw(logo)
    font_path = BACKEND / "assets" / "fonts" / "Montserrat-Bold.ttf"
    font = (
        ImageFont.truetype(str(font_path), 92) if font_path.exists() else ImageFont.load_default()
    )
    draw.rounded_rectangle([0, 20, 150, 160], radius=28, fill=(0, 83, 159, 255))
    draw.text((75, 90), "N", anchor="mm", fill="white", font=font)
    draw.text((175, 90), "NORTH", anchor="lm", fill=(0, 83, 159, 255), font=font)
    return logo


def pick_packshot(explicit: str | None) -> Image.Image:
    if explicit:
        return Image.open(explicit).convert("RGBA")
    dataset = ROOT / "creo_dataset"
    candidates = sorted(p for p in dataset.rglob("*.png")) if dataset.exists() else []
    for path in candidates:
        try:
            img = Image.open(path).convert("RGBA")
            if min(img.size) >= 300:
                return img
        except Exception:  # noqa: BLE001
            continue
    # Fallback: synthetic bottle so the script always works.
    img = Image.new("RGBA", (500, 760), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([160, 150, 340, 700], radius=50, fill=(206, 84, 40, 255))
    d.rectangle([205, 60, 295, 170], fill=(60, 40, 30, 255))
    d.rounded_rectangle([190, 330, 310, 560], radius=14, fill=(250, 240, 220, 255))
    return img


def contact_sheet(images: dict[str, Image.Image], path: Path) -> None:
    thumbs = []
    for fmt, img in images.items():
        scale = 420 / max(img.size)
        thumbs.append(
            (
                fmt,
                img.resize(
                    (int(img.width * scale), int(img.height * scale)), Image.Resampling.LANCZOS
                ),
            )
        )
    gap = 24
    width = sum(t.width for _, t in thumbs) + gap * (len(thumbs) + 1)
    height = max(t.height for _, t in thumbs) + gap * 2 + 30
    sheet = Image.new("RGB", (width, height), (245, 240, 235))
    draw = ImageDraw.Draw(sheet)
    x = gap
    for fmt, t in thumbs:
        sheet.paste(t, (x, gap))
        draw.text((x, gap + t.height + 8), fmt, fill=(90, 90, 90))
        x += t.width + gap
    sheet.save(path, format="JPEG", quality=88, optimize=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--packshot", help="Path to a product image (defaults to the first dataset image)"
    )
    args = parser.parse_args()

    SAMPLES.mkdir(parents=True, exist_ok=True)
    packshot = pick_packshot(args.packshot)
    logo = synthetic_logo()

    # 1. Autopilot: zero copy supplied, the engine writes the brief.
    spec, meta = build_autopilot_spec([packshot], {"value_tile_type": "New"})
    outputs = generate_all(spec, [packshot], logo)
    validation = outputs["validation"]
    print(
        f"Autopilot brief: {meta['category']} / {meta['mood']} -> '{meta['headline']}' | valid={validation['valid']}"
    )

    rendered: dict[str, Image.Image] = {}
    for fmt in FORMATS:
        item = outputs.get(fmt)
        if not item or "jpg" not in item:
            print(f"  {fmt}: withheld -> {item.get('error') if item else 'n/a'}")
            continue
        data = base64.b64decode(item["jpg"])
        (SAMPLES / f"{fmt}.jpg").write_bytes(data)
        rendered[fmt] = Image.open(SAMPLES / f"{fmt}.jpg").convert("RGB")
        print(
            f"  {fmt}: {item['sizes_kb']['jpg']} KB jpg / {item['sizes_kb']['png']} KB png, design {item['design']['design_score']}"
        )

    if rendered:
        contact_sheet(rendered, SAMPLES / "contact_sheet.jpg")

    # 2. A Clubcard creative with the alcohol lock-up, to show the stricter paths.
    spec2 = {
        "main_message": "Golden Lager Nights",
        "sub_message": "Brewed for sharing",
        "tesco_tag": "Available at Tesco",
        "value_tile_type": "Clubcard Value Tile",
        "clubcard_price": "£3.50",
        "clubcard_date": "23/06",
        "background_color": "#F2E8D5",
        # The classifier flags alcohol; the advertiser confirms the mandatory lock-up.
        "confirm_drinkaware": True,
    }
    out2 = generate_all(spec2, [packshot], logo, formats=["facebook_feed"])
    if out2.get("facebook_feed", {}).get("jpg"):
        (SAMPLES / "clubcard_alcohol_feed.jpg").write_bytes(
            base64.b64decode(out2["facebook_feed"]["jpg"])
        )
        print("  clubcard_alcohol_feed.jpg written")

    report = build_compliance_report(validation)
    (SAMPLES / "compliance_report.json").write_text(
        json.dumps(report, indent=2, default=str), encoding="utf-8"
    )
    (SAMPLES / "autopilot_brief.json").write_text(
        json.dumps(
            {"spec": {k: v for k, v in spec.items() if v not in (None, "")}, "autopilot": meta},
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )
    print(f"Samples written to {SAMPLES}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
