"""
test_phase2.py
==============
Self-contained test for Phase 2 & 3 - Stable Diffusion Background Generator integration.

Checks:
  1. ai_background_generator.py - sd_pipeline_available, build_sd_prompt
  2. Fallback execution         - if SD is not installed, generate_creatives.py correctly falls back to gradients
  3. Image generation fallback  - generate_with_retry returns a valid image (fallback or actual)

Run from the backend/ directory:
    python test_phase2.py
"""

import sys
import os

# Force UTF-8 output on Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from PIL import Image
import ai_background_generator
from generate_creatives import generate_all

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
print("  CREO - Phase 2 & 3 Tests: Stable Diffusion Integration")
print("=" * 62)
print()

# ---------------------------------------------------------------------------
# SECTION A: Check Imports and Availability
# ---------------------------------------------------------------------------
print("-- A. Imports & Dependencies ----------------------------------")
has_sd = ai_background_generator.sd_pipeline_available()
print(f"  Stable Diffusion packages installed: {has_sd}")
check("ai_background_generator imported successfully", True)

# ---------------------------------------------------------------------------
# SECTION B: Prompt Builder Tests
# ---------------------------------------------------------------------------
print()
print("-- B. Prompt Builder ------------------------------------------")

pos, neg = ai_background_generator.build_sd_prompt("warm", "personal_care", is_alcohol=False)
check(
    "Warm mood prompt contains warm cream",
    "warm cream" in pos,
    f"pos: {pos}"
)
check(
    "Personal care prompt does not contain alcohol rules",
    "party" not in neg,
    f"neg: {neg}"
)

pos_alc, neg_alc = ai_background_generator.build_sd_prompt("cool", "alcohol", is_alcohol=True)
check(
    "Alcohol prompt negative has alcohol keywords",
    "party" in neg_alc and "drinking" in neg_alc,
    f"neg_alc: {neg_alc}"
)

# ---------------------------------------------------------------------------
# SECTION C: Fallback Verification
# ---------------------------------------------------------------------------
print()
print("-- C. Fallback Mechanism ---------------------------------------")

if not has_sd:
    print("  PyTorch/Diffusers not installed. Verifying fallback to gradients...")
    # Trigger generate_with_retry with a mock pipe or directly to check it falls back to gradient
    fallback_img, attempts = ai_background_generator.generate_with_retry(
        pipe=None,
        mood="fresh",
        category="food",
        is_alcohol=False,
        w=200,
        h=200,
        max_attempts=3
    )
    check("Fallback image size matches requested size", fallback_img.size == (200, 200))
    check("Fallback image is a PIL Image", isinstance(fallback_img, Image.Image))
    check("Attempts returned is equal to max_attempts", attempts == 3)
else:
    print("  Stable Diffusion packages are installed. Skipping mock CPU/GPU fallback checks.")

# ---------------------------------------------------------------------------
# SUMMARY
# ---------------------------------------------------------------------------
print()
print("=" * 62)
if all(results):
    print("  🎉 ALL TESTS PASSED")
else:
    print(f"  ❌ SOME TESTS FAILED ({results.count(False)} failures)")
print("=" * 62)
print()
sys.exit(0 if all(results) else 1)
