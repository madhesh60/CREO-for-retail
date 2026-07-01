import os
import random
from PIL import Image

# Global cache for the pipeline
_cached_pipe = None

def sd_pipeline_available() -> bool:
    """
    Safely checks if torch and diffusers are installed and can be imported.
    Returns True if available, False otherwise. Guaranteed not to throw exceptions.
    """
    try:
        import torch
        import diffusers
        return True
    except ImportError:
        return False

def load_sd_pipeline():
    """
    Loads and returns the Stable Diffusion pipeline (caching it in memory).
    Detects if GPU (cuda) is available and loads optimized version.
    """
    global _cached_pipe
    if _cached_pipe is not None:
        return _cached_pipe

    if not sd_pipeline_available():
        raise RuntimeError("Stable Diffusion dependencies (torch, diffusers) are not installed.")

    import torch
    from diffusers import StableDiffusionPipeline

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32

    print(f"[SD Generator] Loading runwayml/stable-diffusion-v1-5 on {device}...")
    try:
        pipe = StableDiffusionPipeline.from_pretrained(
            "runwayml/stable-diffusion-v1-5",
            torch_dtype=dtype,
            safety_checker=None,
            requires_safety_checker=False
        )
        pipe = pipe.to(device)

        if device == "cuda":
            pipe.enable_attention_slicing()
            try:
                pipe.enable_xformers_memory_efficient_attention()
            except Exception:
                pass
        
        _cached_pipe = pipe
        print("[SD Generator] Stable Diffusion pipeline loaded and cached successfully.")
        return _cached_pipe
    except Exception as e:
        print(f"[SD Generator] Error loading pipeline: {e}")
        raise e

# ── Prompt Templates ──────────────────────────────────────────────
# Key insight: SD v1.5 generates wild psychedelic results when you say
# "studio backdrop" because it tries to render a literal photography studio.
# Instead we use abstract color-field language that produces flat, smooth,
# single-tone outputs — exactly like the solid pastel blue in contextImg.png.
MOOD_PROMPTS = {
    "warm":    "a flat solid warm cream color, plain background, single color, no objects, no gradients, smooth, matte",
    "fresh":   "a flat solid light mint green color, plain background, single color, no objects, no gradients, smooth, matte",
    "cool":    "a flat solid soft sky blue color, plain background, single color, no objects, no gradients, smooth, matte",
    "premium": "a flat solid dark charcoal grey color, plain background, single color, no objects, no gradients, smooth, matte",
    "natural": "a flat solid warm sand beige color, plain background, single color, no objects, no gradients, smooth, matte",
    "bold":    "a flat solid soft coral orange color, plain background, single color, no objects, no gradients, smooth, matte",
    "minimal": "a flat solid light grey color, plain background, single color, no objects, no gradients, smooth, matte",
}

# Universal compliance guidelines enforced at inference time
UNIVERSAL_NEGATIVE = (
    "text, words, letters, labels, numbers, price tags, barcode, logo, brand mark, watermark, "
    "people, person, man, woman, face, hands, body, crowd, "
    "light bulbs, lamps, ceiling lights, spotlight fixtures, windows, shelves, shelf edges, "
    "floor, wooden floor, tiles, walls, room, studio, indoor, outdoor, landscape, scenery, "
    "objects, furniture, table, chair, products, bottles, "
    "gradient, rainbow, multiple colors, stripes, patterns, texture, "
    "cluttered, busy, messy, noisy, chaotic, distracting, "
    "low quality, blurry, pixelated, distorted, bad anatomy, ugly, raw"
)

# Extra compliance rules for alcohol backgrounds
ALCOHOL_NEGATIVE_ADDITION = "party, drinking, cups, glasses, bar, pub, drunk people, underage, celebration"

def build_sd_prompt(mood: str, category: str, is_alcohol: bool = False):
    """
    Builds the positive and negative prompts based on product attributes and compliance requirements.
    """
    positive = MOOD_PROMPTS.get(mood.lower(), MOOD_PROMPTS["minimal"])
    
    negative = UNIVERSAL_NEGATIVE
    if is_alcohol or category.lower() == "alcohol":
        negative += ", " + ALCOHOL_NEGATIVE_ADDITION
        
    return positive, negative

def validate_background_cv(pil_image) -> tuple[bool, list[str]]:
    """
    Uses Computer Vision (OpenCV + optional EasyOCR) to detect if the generated background
    violates compliance rules (contains faces, is too busy/cluttered, has text, or is not
    a clean single-color background).
    """
    issues = []
    try:
        import cv2
        import numpy as np
    except ImportError:
        # If cv2 isn't installed, fail open/safe or skip check
        return True, []

    # Convert PIL Image to OpenCV BGR and Grayscale format
    img_np = np.array(pil_image)
    img_cv = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)
    gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)

    # 1. Face Cascade Check
    try:
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=3, minSize=(30, 30))
        if len(faces) > 0:
            issues.append(f"Detected {len(faces)} face(s) in generated background.")
    except Exception as e:
        print(f"[CV Background Validator] Face cascade error: {e}")

    # 2. Edge Density / Clutter Check (tightened from 0.15 to 0.08)
    edges = cv2.Canny(gray, 50, 150)
    edge_density = np.sum(edges > 0) / (edges.shape[0] * edges.shape[1])
    if edge_density > 0.08:
        issues.append(f"Background contains high clutter density ({edge_density:.4f} > 0.08).")

    # 3. Saturation Checker (tightened from 220 to 120 to reject neon/rainbow)
    hsv = cv2.cvtColor(img_cv, cv2.COLOR_BGR2HSV)
    avg_saturation = np.mean(hsv[:, :, 1])
    if avg_saturation > 120:
        issues.append(f"Background color is overly saturated (avg saturation {avg_saturation:.1f} > 120).")

    # 4. Color Uniformity Check (NEW — rejects multi-colored psychedelic outputs)
    # A clean solid background should have low standard deviation across all channels.
    std_r = np.std(img_np[:, :, 0])
    std_g = np.std(img_np[:, :, 1])
    std_b = np.std(img_np[:, :, 2])
    avg_std = (std_r + std_g + std_b) / 3.0
    if avg_std > 35.0:
        issues.append(f"Background is not uniform enough (avg channel std {avg_std:.1f} > 35.0). Multi-colored output rejected.")

    # 5. Text Detection via EasyOCR (Optional, if installed)
    try:
        import easyocr
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
        reader = easyocr.Reader(['en'], gpu=(device == "cuda"))
        results = reader.readtext(img_np)
        detected_text = [res[1] for res in results if res[2] > 0.3]
        if detected_text:
            issues.append(f"Detected readable text in background: {detected_text}")
    except Exception:
        # EasyOCR might not be loaded or installed, skip silently
        pass

    is_valid = len(issues) == 0
    return is_valid, issues

def generate_with_retry(pipe, mood: str, category: str, is_alcohol: bool, w: int, h: int, max_attempts: int = 3):
    """
    Full background generation loop with seed variations, CV checks, and fallback to gradients.
    Uses low guidance_scale (4.5) and fewer steps for clean, flat, solid-color outputs.
    """
    import torch
    from gradient_generator import generate_mood_background

    positive_prompt, negative_prompt = build_sd_prompt(mood, category, is_alcohol)

    for attempt in range(1, max_attempts + 1):
        seed = random.randint(0, 1000000)
        generator = torch.manual_seed(seed)
        print(f"[SD Generator] Attempt {attempt}/{max_attempts} for mood '{mood}' (Seed: {seed})...")

        try:
            # Stable Diffusion requires width and height to be divisible by 8.
            # We scale down large dimensions (max 768) to prevent VRAM OOM and speed up inference,
            # then round both to the nearest multiple of 8.
            max_dim = 768
            if max(w, h) > max_dim:
                scale = max_dim / max(w, h)
                gen_w = int((w * scale) // 8) * 8
                gen_h = int((h * scale) // 8) * 8
            else:
                gen_w = int(w // 8) * 8
                gen_h = int(h // 8) * 8

            gen_w = max(64, gen_w)
            gen_h = max(64, gen_h)

            image = pipe(
                prompt=positive_prompt,
                negative_prompt=negative_prompt,
                width=gen_w,
                height=gen_h,
                num_inference_steps=20,
                guidance_scale=4.5,
                generator=generator
            ).images[0]

            # Resize the image back to the exact target format size
            if image.size != (w, h):
                image = image.resize((w, h), Image.Resampling.LANCZOS)

            is_valid, issues = validate_background_cv(image)
            if is_valid:
                print(f"[SD Generator] Attempt {attempt} passed validation.")
                return image, attempt
            else:
                print(f"[SD Generator] Attempt {attempt} rejected. Issues: {issues}")
        except Exception as e:
            print(f"[SD Generator] Inference error during attempt {attempt}: {e}")

    # Fallback to gradient if all attempts fail
    print("[SD Generator] All AI background generation attempts failed or were rejected. Falling back to mood gradient.")
    fallback_image = generate_mood_background(mood, w, h)
    return fallback_image, max_attempts
