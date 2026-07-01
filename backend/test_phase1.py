"""
test_phase1.py
==============
Self-contained test for Phase 1 - Colour Mood Engine.

Checks:
  1. mood_engine.py         - extract_colour_palette, map_colour_to_mood, analyse_product_mood
  2. gradient_generator.py  - generate_gradient_background, generate_mood_background
  3. Integration            - all seven moods produce valid gradient images

Run from the backend/ directory:
    python test_phase1.py

Expected output: a line-by-line test report ending with "ALL TESTS PASSED".
Output images are saved to backend/test_outputs/ so you can visually inspect them.
"""

import sys
import os

# Force UTF-8 output on Windows so print() never crashes on special chars
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Make sure we're running from the backend directory
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import numpy as np
from PIL import Image, ImageDraw

# Create output directory for visual inspection
OUTPUT_DIR = os.path.join(BACKEND_DIR, "test_outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)

PASS_LABEL = "  [PASS]"
FAIL_LABEL = "  [FAIL]"

results = []

def check(label, condition, detail=""):
    status = PASS_LABEL if condition else FAIL_LABEL
    line = f"{status}  {label}"
    if detail:
        line += f"  [{detail}]"
    print(line)
    results.append(condition)


print()
print("=" * 62)
print("  CREO - Phase 1 Tests: Colour Mood Engine")
print("=" * 62)
print()


# ---------------------------------------------------------------------------
# SECTION A: mood_engine imports
# ---------------------------------------------------------------------------
print("-- A. mood_engine.py ------------------------------------------")

try:
    from mood_engine import (
        extract_colour_palette,
        map_colour_to_mood,
        analyse_product_mood,
        MOOD_STYLES,
    )
    check("mood_engine imports successfully", True)
except Exception as e:
    check("mood_engine imports successfully", False, str(e))
    print()
    print("[ABORT] Cannot import mood_engine. Fix the error above and re-run.")
    print()
    sys.exit(1)

# A1 - MOOD_STYLES has all 7 moods
EXPECTED_MOODS = {"warm", "fresh", "cool", "premium", "natural", "bold", "minimal"}
check(
    "MOOD_STYLES contains all 7 moods",
    set(MOOD_STYLES.keys()) == EXPECTED_MOODS,
    "found: " + str(set(MOOD_STYLES.keys())),
)

# A2 - Each mood entry has required keys
all_valid = all(
    {"prompt", "bg_top", "bg_bottom", "text_hint"} <= set(v.keys())
    for v in MOOD_STYLES.values()
)
check("Each MOOD_STYLE entry has prompt, bg_top, bg_bottom, text_hint", all_valid)


# ---------------------------------------------------------------------------
# SECTION B: extract_colour_palette
# ---------------------------------------------------------------------------
print()
print("-- B. extract_colour_palette() --------------------------------")

# B1 - Works on a solid-colour RGB image
solid_red = Image.new("RGB", (100, 100), (200, 50, 50))
palette_solid = extract_colour_palette(solid_red, n_colours=3)
check("Returns a list", isinstance(palette_solid, list))
check("Each colour is a 3-tuple", all(len(c) == 3 for c in palette_solid))
check(
    "Dominant colour is close to red",
    palette_solid[0][0] > 150,
    str(palette_solid[0]),
)

# B2 - Works on an RGBA image with transparent background
rgba_img = Image.new("RGBA", (80, 80), (0, 0, 0, 0))       # fully transparent canvas
draw = ImageDraw.Draw(rgba_img)
draw.ellipse([10, 10, 70, 70], fill=(50, 100, 200, 255))   # blue circle on transparent bg
palette_rgba = extract_colour_palette(rgba_img, n_colours=3)
check("Works on RGBA with transparency", len(palette_rgba) > 0)
check(
    "Dominant colour from RGBA is bluish",
    palette_rgba[0][2] > 100,
    str(palette_rgba[0]),
)

# B3 - Works on a numpy array (BGR layout, as returned by OpenCV)
np_img_bgr = np.zeros((60, 60, 3), dtype=np.uint8)
np_img_bgr[:, :] = [40, 180, 40]   # BGR value -> green in RGB
palette_np = extract_colour_palette(np_img_bgr, n_colours=2)
check("Works on numpy BGR array", len(palette_np) > 0)

# B4 - Graceful fallback on a nearly-all-white image (no product pixels found)
white_img = Image.new("RGB", (50, 50), (250, 250, 250))
palette_white = extract_colour_palette(white_img)
check("Fallback for all-white image returns list", isinstance(palette_white, list))
check("Fallback palette is non-empty", len(palette_white) > 0)


# ---------------------------------------------------------------------------
# SECTION C: map_colour_to_mood
# ---------------------------------------------------------------------------
print()
print("-- C. map_colour_to_mood() ------------------------------------")

TEST_CASES = [
    # (R,   G,   B),      expected_mood
    ((220,  60,  40),     "bold"),      # vivid saturated red
    ((255, 190,  60),     "warm"),      # amber orange
    ((120, 190, 120),     "fresh"),     # mid green
    ((100, 170, 220),     "cool"),      # steel blue
    (( 20,  20,  30),     "premium"),   # near black / dark charcoal
    ((200, 175, 140),     "natural"),   # earthy beige
    ((245, 245, 248),     "minimal"),   # near white
]

for colour, expected in TEST_CASES:
    result = map_colour_to_mood(colour)
    check(
        "map_colour_to_mood" + str(colour) + " -> " + expected,
        result == expected,
        "got '" + result + "'",
    )

# Edge cases
black_mood = map_colour_to_mood((0, 0, 0))
check("Pure black maps to premium", black_mood == "premium", "got '" + black_mood + "'")

white_mood = map_colour_to_mood((255, 255, 255))
check("Pure white maps to minimal", white_mood == "minimal", "got '" + white_mood + "'")


# ---------------------------------------------------------------------------
# SECTION D: analyse_product_mood (high-level wrapper)
# ---------------------------------------------------------------------------
print()
print("-- D. analyse_product_mood() ----------------------------------")

# D1 - Warm product
warm_img = Image.new("RGB", (100, 100), (220, 130, 50))
result_warm = analyse_product_mood(warm_img)

check("Returns dict", isinstance(result_warm, dict))
check("Has 'mood' key",    "mood"    in result_warm)
check("Has 'palette' key", "palette" in result_warm)
check("Has 'style' key",   "style"   in result_warm)
check("Has 'error' key",   "error"   in result_warm)
check(
    "Warm image detected as warm (got '" + result_warm["mood"] + "')",
    result_warm["mood"] == "warm",
)

# D2 - Cool product (blue dominant)
cool_img = Image.new("RGB", (100, 100), (80, 160, 220))
result_cool = analyse_product_mood(cool_img)
check(
    "Cool image detected as cool (got '" + result_cool["mood"] + "')",
    result_cool["mood"] == "cool",
)

# D3 - Style dict is fully populated
check("Style has bg_top",    "bg_top"    in result_warm["style"])
check("Style has bg_bottom", "bg_bottom" in result_warm["style"])
check("Style has prompt",    "prompt"    in result_warm["style"])


# ---------------------------------------------------------------------------
# SECTION E: gradient_generator
# ---------------------------------------------------------------------------
print()
print("-- E. gradient_generator.py -----------------------------------")

try:
    from gradient_generator import generate_gradient_background, generate_mood_background
    check("gradient_generator imports successfully", True)
except Exception as e:
    check("gradient_generator imports successfully", False, str(e))
    print()
    print("[ABORT] Cannot import gradient_generator.")
    print()
    sys.exit(1)

# E1 - generate_gradient_background returns correct size and mode
img_grad = generate_gradient_background(200, 150, (255, 200, 100), (100, 50, 200))
check("Returns PIL Image",    isinstance(img_grad, Image.Image))
check("Correct width (200)",  img_grad.width  == 200)
check("Correct height (150)", img_grad.height == 150)
check("Mode is RGB",          img_grad.mode   == "RGB")

# E2 - Top pixel is close to colour_top
top_pixel = img_grad.getpixel((100, 0))
check(
    "Top pixel is close to colour_top (255, 200, 100)",
    abs(top_pixel[0] - 255) < 15 and abs(top_pixel[1] - 200) < 15,
    "got " + str(top_pixel),
)

# E3 - Bottom pixel is close to colour_bottom
bot_pixel = img_grad.getpixel((100, 149))
check(
    "Bottom pixel is close to colour_bottom (100, 50, 200)",
    abs(bot_pixel[2] - 200) < 15,
    "got " + str(bot_pixel),
)

# E4 - Horizontal gradient direction
img_horiz = generate_gradient_background(
    200, 150, (255, 0, 0), (0, 0, 255), "linear_horizontal"
)
left_px  = img_horiz.getpixel((0,   75))
right_px = img_horiz.getpixel((199, 75))
check(
    "Horizontal: left edge is reddish",
    left_px[0] > right_px[0],
    "left=" + str(left_px) + "  right=" + str(right_px),
)
check(
    "Horizontal: right edge is blueish",
    right_px[2] > left_px[2],
    "left=" + str(left_px) + "  right=" + str(right_px),
)

# E5 - Radial gradient (centre brighter than corner)
img_radial = generate_gradient_background(200, 200, (255, 255, 255), (0, 0, 0), "radial")
centre_px = img_radial.getpixel((100, 100))
corner_px = img_radial.getpixel((0, 0))
check(
    "Radial: centre is brighter than corner",
    sum(centre_px) > sum(corner_px),
    "centre=" + str(centre_px) + "  corner=" + str(corner_px),
)

# E6 - generate_mood_background for all 7 moods, save for visual inspection
print()
print("  Saving gradient images to: " + OUTPUT_DIR)
for mood_name in sorted(EXPECTED_MOODS):
    try:
        bg = generate_mood_background(mood_name, 512, 512)
        ok = isinstance(bg, Image.Image) and bg.width == 512 and bg.height == 512
        out_path = os.path.join(OUTPUT_DIR, "gradient_" + mood_name + ".png")
        bg.save(out_path)
        check(
            "generate_mood_background('" + mood_name + "') -> 512x512 PNG saved",
            ok,
        )
    except Exception as e:
        check("generate_mood_background('" + mood_name + "')", False, str(e))


# ---------------------------------------------------------------------------
# SUMMARY
# ---------------------------------------------------------------------------
print()
print("=" * 62)
passed = sum(results)
total  = len(results)
if passed == total:
    print("  ALL " + str(total) + " TESTS PASSED")
    print("  Gradient images saved to: " + OUTPUT_DIR)
else:
    failed = total - passed
    print("  " + str(failed) + "/" + str(total) + " TESTS FAILED")
    print("  Fix the failures above and re-run.")
print("=" * 62)
print()

sys.exit(0 if passed == total else 1)
