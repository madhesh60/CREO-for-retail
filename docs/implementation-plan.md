# CREO — Production Plan (Revised)
# Generative AI-Powered Retail Creative Studio

> Every section maps to real files in the codebase.
> Phases are ordered: each one must work before the next begins.

---

## Current State — What Works Today

| Capability | Files | Status |
|---|---|---|
| Compliance Validator | `backend/validator.py`, `backend/compliance_rules.py` | ✅ Done |
| CNN Product Classifier | `backend/classify_packshot.py` | ✅ Done |
| Face Detection | `backend/validator.py` | ✅ Done |
| Layout Composer | `backend/composer.py` | ✅ Done |
| Multi-Format Export | `backend/formats.py`, `backend/exporter.py` | ✅ Done |
| Background Removal | `backend/background_removal.py` | ✅ Done |
| Colour Mood Engine | `backend/mood_engine.py` | ✅ Phase 1 Done |
| Gradient Generator (fallback) | `backend/gradient_generator.py` | ✅ Phase 1 Done |
| AI Background Generator | `backend/ai_background_generator.py` | ✅ Phase 2 & 3 Done |
| Mood wired into pipeline | `backend/generate_creatives.py` | ✅ Phase 2 & 3 Done |

---

## Architecture — Full Target Flow

```
Product image uploaded
        ↓
CNN Classifier  →  category (alcohol / food / beverage / personal_care)
        ↓
Colour Mood Engine  →  palette + mood  (warm / cool / fresh / premium / natural / bold / minimal)
        ↓
SD Prompt Builder:
  positive = "a {mood} gradient background, clean empty retail backdrop, soft lighting"
  negative = "text, words, logos, people, faces, price tags, numbers, cluttered, blurry"
        ↓
Stable Diffusion generates background image
        ↓
CV Background Validator checks: no text / no faces / not too busy
        ↓
  PASS? ──No──> Retry (max 3 attempts with new seed)
        ↓               ↓ (still failing after 3)
        ↓         Fallback: gradient_generator.py  (instant, guaranteed safe)
        ↓ Yes
compose_creative()  →  compliance checks  →  export PNG + JPEG
```

---

## Why No LoRA Fine-Tuning

SD already knows gradients and colours natively.
The **negative prompt is the rule enforcement** — it encodes Tesco's compliance rules
directly into the generation constraint at inference time.

| Tesco Rule | Enforcement |
|---|---|
| No text in background | `"text, words, letters"` in negative prompt |
| No people | `"people, faces, hands, body"` in negative prompt |
| No logos | `"logos, brand marks, watermarks"` in negative prompt |
| No price claims | `"price tags, numbers, £, offers"` in negative prompt |
| No busy backgrounds | `"cluttered, busy, noisy, distracting"` in negative prompt |
| Mood matches product | Positive prompt driven by `mood_engine.py` |

---

## Phase 1 — Colour Mood Engine ✅ COMPLETE

**Files created:**
- `backend/mood_engine.py` — extracts dominant palette from product, maps to 7 moods
- `backend/gradient_generator.py` — smooth gradient backgrounds (fallback)
- `backend/generate_creatives.py` — wired: mood detected after validation, before composition

**What it does now:**
- Every generated creative uses a gradient background matched to the product's colour
- If user picks a manual hex colour, that is respected instead
- `validation["mood"]` and `validation["palette"]` returned to frontend

---

## Phase 2 — Install Stable Diffusion Dependencies

> **Goal**: Get SD running on this machine before writing any integration code.
> Do this phase manually in the terminal, verify it works, then proceed.

### Step 1 — Install Python packages

Add to `backend/req.txt`:
```
torch
diffusers
transformers
accelerate
```

Install them:
```bash
pip install torch --index-url https://download.pytorch.org/whl/cu121   # if CUDA GPU
pip install torch                                                         # if CPU only
pip install diffusers transformers accelerate
```

### Step 2 — Check if GPU is available

```python
import torch
print(torch.cuda.is_available())          # True = GPU available
print(torch.cuda.get_device_name(0))      # e.g. "NVIDIA GeForce RTX 3060"
```

**If True → use GPU (fast, ~3-5 seconds per image)**
**If False → CPU mode (slow, ~60-120 seconds per image)**

### Step 3 — Download and test the SD model

The model downloads automatically the first time — about 4 GB, stored in
`~/.cache/huggingface/hub/`. You only download once.

```python
from diffusers import StableDiffusionPipeline
import torch

# First run downloads ~4 GB to cache
pipe = StableDiffusionPipeline.from_pretrained(
    "runwayml/stable-diffusion-v1-5",
    torch_dtype=torch.float16,   # use float32 if CPU
)
pipe = pipe.to("cuda")           # or "cpu"

# Test generation — should produce a clean blue gradient in ~5 seconds on GPU
image = pipe(
    prompt          = "a cool blue gradient background, clean empty backdrop, no text",
    negative_prompt = "text, logos, people, faces, cluttered",
    width=512, height=512,
    num_inference_steps=30,
    guidance_scale=7.5,
).images[0]

image.save("test_sd_output.png")
print("SD is working!")
```

### Step 4 — Verify output

Open `test_sd_output.png`.
- It should be a clean blue background with no text or logos
- If you see text or faces: increase `guidance_scale` to 9.0 and retry
- If generation crashes: check VRAM — if OOM, use `torch_dtype=torch.float32`

**Only proceed to Phase 3 after this test passes.**

---

## Phase 3 — Build ai_background_generator.py

> **Goal**: Wrap the verified SD pipeline into a production module with
> mood-driven prompts, CV validation, and a retry + fallback loop.

### New file: `backend/ai_background_generator.py`

| Function | What it does |
|---|---|
| `sd_pipeline_available()` | Checks if `torch` + `diffusers` are installed AND GPU/CPU is ready. Returns `True/False`. Safe to call without crashing. |
| `load_sd_pipeline()` | Loads SD pipeline once, caches in memory. Called at server startup. |
| `build_sd_prompt(mood, category, is_alcohol)` | Builds the positive + negative prompt pair from mood and product category. Alcohol products get extra-conservative negative prompts. |
| `generate_ai_background(pipe, prompt, neg_prompt, w, h, seed)` | Single SD inference call. Returns a PIL Image. |
| `validate_background_cv(pil_image)` | CV checks on the generated image: edge density (detects text), face cascade check, over-saturation check. Returns `(is_valid, issues_list)`. |
| `generate_with_retry(pipe, mood, category, is_alcohol, w, h, max_attempts=3)` | The full loop: generate → validate → retry with new seed → fallback to gradient on 3rd failure. Returns `(PIL Image, attempts_used)`. |

### Prompt templates per mood

```python
MOOD_PROMPTS = {
    "warm":    "warm golden amber gradient background, soft retail backdrop",
    "fresh":   "fresh clean green gradient background, natural retail backdrop",
    "cool":    "cool icy blue gradient background, clean refreshing backdrop",
    "premium": "deep dark luxury gradient background, elegant premium backdrop",
    "natural": "earthy organic neutral gradient background, wholesome backdrop",
    "bold":    "vibrant energetic gradient background, dynamic retail backdrop",
    "minimal": "clean minimal white gradient background, modern simple backdrop",
}

# Applied to every generation regardless of mood
UNIVERSAL_NEGATIVE = (
    "text, words, letters, numbers, price, logo, brand, watermark, "
    "people, faces, hands, person, body, crowd, "
    "cluttered, busy, noisy, complex, distracting, "
    "low quality, blurry, pixelated, distorted, artefacts"
)
```

### Modify: `backend/generate_creatives.py`

```python
# After mood is detected, before format loop:
from ai_background_generator import sd_pipeline_available, generate_with_retry, load_sd_pipeline

if sd_pipeline_available():
    pipe = load_sd_pipeline()
    for fmt, (W, H) in FORMATS.items():
        bg, n_attempts = generate_with_retry(
            pipe, detected_mood, category, spec.get("is_alcohol", False), W, H
        )
else:
    for fmt, (W, H) in FORMATS.items():
        bg = generate_mood_background(detected_mood, W, H)   # gradient fallback
```

### Modify: `backend/main.py`

Wire the `/ai-generate` endpoint that currently returns `501 Not Implemented`:
```python
@app.post("/ai-generate")
async def ai_generate(mood: str = Form("cool"), category: str = Form("food")):
    from ai_background_generator import load_sd_pipeline, generate_with_retry
    pipe = load_sd_pipeline()
    img, attempts = generate_with_retry(pipe, mood, category, False, 512, 512)
    return {"image": export_image(img, format="PNG"), "attempts": attempts}
```

---

## Phase 4 — Suggest Variations

> **Goal**: Meet hackathon brief — *"Suggest similar visually appealing creatives."*

### How it works
Run the full pipeline 3 times with different random seeds.
Return 3 complete creative sets (background + composed layout).
Frontend shows a carousel for the user to pick from.

### Modify: `backend/generate_creatives.py`

Add `generate_variations(spec, products, logo, n=3)`:
```python
def generate_variations(spec, products, logo, n=3):
    results = []
    for seed in [42, 123, 999]:          # 3 different seeds = 3 different backgrounds
        spec_copy = spec.copy()
        spec_copy["sd_seed"] = seed
        result = generate_all(spec_copy, products, logo)
        results.append(result)
    return results
```

### Modify: `frontend/src/Chat.jsx`
- Add "Generate Variations" button
- Show 3 cards side by side, each with a "Use This" button

---

## Phase 5 — Frontend Integration

> **Goal**: Make the mood engine and AI generation visible to the user.

### Modify: `frontend/src/Chat.jsx`

| UI Addition | Data source |
|---|---|
| Mood badge: "Detected mood: warm 🟠" | `validation.mood` from API response |
| Colour palette swatches (3 dots) | `validation.palette` from API response |
| Toggle: "AI Background / Manual Colour" | New checkbox in the form spec |
| Generation attempt counter | `validation.bg_attempts` from API response |
| "Generate Variations" button | Calls new `/generate-variations` endpoint |

### Modify: `frontend/src/AIGen.jsx`

Connect the existing AI Concept Generator page to the real `/ai-generate`
endpoint instead of showing a static placeholder.

---

## Phase Order (Strict — Do Not Skip Steps)

```
Phase 1  ✅  Colour Mood Engine + Gradient Fallback
Phase 2  ✅  Install torch/diffusers, download SD model, verify test_sd_output.png
Phase 3  ✅  Build ai_background_generator.py, wire into pipeline
Phase 4  🔴  Suggest Variations (3 seeds, frontend carousel)
Phase 5  🔴  Frontend mood display, AI toggle, palette swatches
```

---

## Hackathon Pitch Line

> "We use computer vision to read the product's colour mood directly from pixels,
> then drive Stable Diffusion with that mood plus a negative prompt that encodes
> Tesco's compliance rules at generation time — no text, no people, no logos.
> Every AI background passes a CV validator before use, with a guaranteed-safe
> gradient fallback so the pipeline never crashes during a demo."

---

## Files: Touch vs Leave Alone

### Leave untouched
`validator.py`, `compliance_rules.py`, `composer.py`, `classify_packshot.py`,
`exporter.py`, `background_removal.py`, `mood_engine.py`, `gradient_generator.py`

### Modify in Phase 3
`generate_creatives.py`, `main.py`, `req.txt`

### New in Phase 3
`backend/ai_background_generator.py`

### Modify in Phase 4-5
`generate_creatives.py` (add variations), `frontend/src/Chat.jsx`, `frontend/src/AIGen.jsx`
