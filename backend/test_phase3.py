"""
test_phase3.py — CREO Phase 3 tests
===================================

Covers the classical CV core (cv_core.py), the copy engine, the hardened
safe-zone / logo validators, and a full end-to-end pipeline run asserting that
ALL THREE formats export (the Story safe-zone break is fixed).

Run as a script:   python test_phase3.py
"""

import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PASS, FAIL = 0, 0


def check(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [PASS]  {name}" + (f"  [{extra}]" if extra else ""))
    else:
        FAIL += 1
        print(f"  [FAIL]  {name}" + (f"  [{extra}]" if extra else ""))


# ---------------------------------------------------------------------------
def _make_product(color=(220, 120, 40)):
    p = Image.new("RGBA", (400, 600), (255, 255, 255, 0))
    d = ImageDraw.Draw(p)
    d.rectangle([120, 100, 280, 550], fill=color + (255,))
    d.ellipse([160, 40, 240, 120], fill=(180, 90, 30, 255))
    return p


def _make_logo():
    lg = Image.new("RGBA", (200, 100), (255, 255, 255, 0))
    ImageDraw.Draw(lg).ellipse([20, 20, 180, 80], fill=(0, 83, 159, 255))
    return lg


# ---------------------------------------------------------------------------
print("=" * 62)
print("  CREO — Phase 3 Tests: Classical CV Core + Pipeline Integrity")
print("=" * 62)

print("\n-- A. cv_core imports & quality metrics ----------------------")
import cv_core as cc

sharp = Image.new("RGB", (300, 300), (255, 255, 255))
ImageDraw.Draw(sharp).text((20, 130), "SHARP TEXT 123456", fill=(0, 0, 0))
blurry = sharp.filter(ImageFilter.GaussianBlur(5))

q_sharp = cc.image_quality_metrics(sharp)
q_blur = cc.image_quality_metrics(blurry)
check("quality metrics return a dict with focus", "focus" in q_sharp)
check("sharp image has higher focus than blurry", q_sharp["focus"] > q_blur["focus"],
      f"{q_sharp['focus']} > {q_blur['focus']}")
check("is_blurry detects blur", cc.is_blurry(blurry) and not cc.is_blurry(sharp))

print("\n-- B. Text region detection (MSER) ---------------------------")
dense = Image.new("RGB", (400, 200), (255, 255, 255))
dd = ImageDraw.Draw(dense)
for i in range(4):
    dd.text((10, 10 + i * 40), "THE QUICK BROWN FOX JUMPS 1234567890", fill=(0, 0, 0))
plain = Image.new("RGB", (400, 200), (120, 60, 200))
tr_dense = cc.detect_text_regions(dense)
tr_plain = cc.detect_text_regions(plain)
check("dense text yields many regions", tr_dense["count"] > tr_plain["count"],
      f"{tr_dense['count']} vs {tr_plain['count']}")
check("plain colour flags no text", not tr_plain["has_text"])

print("\n-- C. Saliency + layout helpers ------------------------------")
prod = _make_product()
sal = cc.saliency_map(prod)
check("saliency map matches image size", sal is not None and sal.shape == (600, 400))
check("saliency normalised to [0,1]", sal is not None and 0.0 <= sal.min() and sal.max() <= 1.0001)
bbox = cc.salient_bbox(prod)
check("salient bbox found around product", bbox is not None and bbox[2] > bbox[0] and bbox[3] > bbox[1])
flat = cc.find_flattest_region(prod, 120, 120)
check("flattest region returns a box", flat is not None and len(flat) == 4)
trimmed = cc.auto_trim(prod)
check("auto_trim crops transparent border", trimmed.size[0] < prod.size[0] and trimmed.size[1] < prod.size[1],
      f"{trimmed.size} < {prod.size}")

print("\n-- D. Colour intelligence ------------------------------------")
dc = cc.dominant_colors(prod, k=5)
check("dominant colours extracted", len(dc) >= 1 and "rgb" in dc[0])
harm = cc.palette_harmony(dc)
check("palette harmony returns scheme+score", "scheme" in harm and 0 <= harm["score"] <= 100)
check("WCAG contrast black/white == 21", cc.wcag_contrast_ratio((0, 0, 0), (255, 255, 255)) == 21.0)
color, cr, ok = cc.nearest_compliant_text_color((255, 255, 255))
check("nearest compliant colour meets 4.5 on white", ok and cr >= 4.5, f"{color} @ {cr}")
cb = cc.simulate_colorblindness(prod, "deuteranopia")
check("colour-blindness sim returns image", cb.size == prod.size)

print("\n-- E. Face detection -----------------------------------------")
faces = cc.detect_faces(prod)
check("no false-positive faces on product", faces["count"] == 0)

print("\n-- F. Copy engine --------------------------------------------")
from copy_engine import suggest_headlines, compliance_score
sug = suggest_headlines("beverage", "cool")
check("headline suggestions returned", len(sug["suggestions"]) > 0)
check("every suggested headline is compliant",
      all("*" not in s["headline"].lower() for s in sug["suggestions"]))
clean = compliance_score({"main_message": "Taste The Bold", "sub_message": "Flavour that shows up"})
bad = compliance_score({"main_message": "WIN a prize*", "sub_message": "50% off eco deal"})
check("clean copy scores safe/100", clean["score"] == 100 and clean["status"] == "safe")
check("banned copy scores blocked", bad["status"] == "blocked" and bad["score"] < 100)

print("\n-- G. Hardened safe-zone validator ---------------------------")
import cv2
from gradient_generator import generate_mood_background
from composer import compose_creative
from validator import check_safe_zones

for mood in ["bold", "cool", "minimal"]:
    bg = generate_mood_background(mood, 1080, 1920).convert("RGB")
    arr = cv2.cvtColor(np.array(bg), cv2.COLOR_RGB2BGR)
    r = check_safe_zones(arr, "instagram_story")
    check(f"pure {mood} gradient passes story safe-zone", r["pass"])

# True violation still caught
bg = generate_mood_background("bold", 1080, 1920)
img, _ = compose_creative(bg, [prod], _make_logo(),
                          {"main_message": "Hi", "sub_message": "There", "tesco_tag": "Only at Tesco"},
                          "instagram_story")
bad_img = img.convert("RGB").copy()
ImageDraw.Draw(bad_img).text((300, 1800), "ILLEGAL FOOTER TEXT BLOCK", fill=(0, 0, 0))
arr_bad = cv2.cvtColor(np.array(bad_img), cv2.COLOR_RGB2BGR)
check("injected footer violation is caught", not check_safe_zones(arr_bad, "instagram_story")["pass"])

print("\n-- H. Full pipeline: all 3 formats export --------------------")
from generate_creatives import generate_all
spec = {"main_message": "Taste the Season", "sub_message": "Crafted with care",
        "cta_text": "", "template": "Standard", "value_tile": "New", "tesco_tag": "Only at Tesco"}
out = generate_all(spec, [_make_product()], _make_logo())
v = out.get("validation", {})
exported = v.get("exported_formats", [])
check("pipeline reports valid", v.get("valid") is True)
check("facebook_feed exported", "facebook_feed" in exported)
check("instagram_post exported", "instagram_post" in exported)
check("instagram_story exported (safe-zone fix)", "instagram_story" in exported)
check("per-format compliance present", len(v.get("format_compliance", {})) == 3)
check("CV enrichment present (quality+harmony)",
      "packshot_quality" in v and "palette_harmony" in v)
for fmt in ["facebook_feed", "instagram_post", "instagram_story"]:
    item = out.get(fmt, {})
    check(f"{fmt} has PNG+JPEG", "png" in item and "jpg" in item)

print("\n" + "=" * 62)
if FAIL == 0:
    print(f"  ALL {PASS} TESTS PASSED")
else:
    print(f"  {PASS} passed, {FAIL} FAILED")
print("=" * 62)
sys.exit(0 if FAIL == 0 else 1)
