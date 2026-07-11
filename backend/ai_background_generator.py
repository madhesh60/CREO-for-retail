import os
import random
from PIL import Image, ImageFilter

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
# SD v1.5 generates chaotic results with literal descriptions like
# "studio backdrop". Using abstract color-field painting language
# produces the cleanest single-tone / soft-gradient outputs.
MOOD_PROMPTS = {
    "warm":    "abstract color field painting, solid warm cream canvas, single flat matte color, smooth uniform tone, no objects, no shapes, no texture, minimalist",
    "fresh":   "abstract color field painting, solid light mint green canvas, single flat matte color, smooth uniform tone, no objects, no shapes, no texture, minimalist",
    "cool":    "abstract color field painting, solid soft sky blue canvas, single flat matte color, smooth uniform tone, no objects, no shapes, no texture, minimalist",
    "premium": "abstract color field painting, solid dark charcoal grey canvas, single flat matte color, smooth uniform tone, no objects, no shapes, no texture, minimalist",
    "natural": "abstract color field painting, solid warm sand beige canvas, single flat matte color, smooth uniform tone, no objects, no shapes, no texture, minimalist",
    "bold":    "abstract color field painting, solid soft coral orange canvas, single flat matte color, smooth uniform tone, no objects, no shapes, no texture, minimalist",
    "minimal": "abstract color field painting, solid light grey canvas, single flat matte color, smooth uniform tone, no objects, no shapes, no texture, minimalist",
}

# Universal compliance guidelines enforced at inference time.
# Heavily reinforced negative prompt to eliminate all figurative content.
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

# Extra compliance rules for alcohol backgrounds
ALCOHOL_NEGATIVE_ADDITION = "party, drinking, cups, glasses, bar, pub, drunk people, underage, celebration, beer, wine, cocktail"

def build_sd_prompt(mood: str, category: str, is_alcohol: bool = False):
    """
    Builds the positive and negative prompts based on product attributes and compliance requirements.
    """
    positive = MOOD_PROMPTS.get(mood.lower(), MOOD_PROMPTS["minimal"])
    
    negative = UNIVERSAL_NEGATIVE
    if is_alcohol or category.lower() == "alcohol":
        negative += ", " + ALCOHOL_NEGATIVE_ADDITION
        
    return positive, negative

def _smooth_sd_output(pil_image: Image.Image) -> Image.Image:
    """
    Applies a light Gaussian blur to the raw SD output to smooth away
    micro-texture and noise that SD v1.5 always introduces.
    This dramatically reduces false positives in edge density and
    uniformity checks without visibly degrading the background quality.
    """
    return pil_image.filter(ImageFilter.GaussianBlur(radius=3))

def validate_background_cv(pil_image) -> tuple[bool, list[str]]:
    """
    Uses Computer Vision (OpenCV + optional EasyOCR) to detect if the generated background
    violates compliance rules (contains faces, is too busy/cluttered, has text, or is not
    a clean single-color background).
    
    Thresholds are calibrated for SD v1.5 output which always has some soft texture/gradient.
    The goal is catching genuine violations (a person's face, readable text, psychedelic
    multi-color chaos) while allowing the natural imperfections of AI-generated solid fills.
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
    h_img, w_img = gray.shape[:2]

    # 1. Face Detection — tuned to avoid false positives on soft textures.
    #    minNeighbors=8 requires very strong overlapping detections to fire.
    #    minSize is 10% of the smallest image dimension — small texture patches
    #    that Haar incorrectly sees as "faces" are always smaller than this.
    try:
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        min_face_dim = max(60, int(min(h_img, w_img) * 0.10))
        faces = face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.15,
            minNeighbors=8,
            minSize=(min_face_dim, min_face_dim)
        )
        if len(faces) > 0:
            issues.append(f"Detected {len(faces)} face(s) in generated background.")
    except Exception as e:
        print(f"[CV Background Validator] Face cascade error: {e}")

    # 2. Edge Density / Clutter Check
    #    Threshold 0.18: SD v1.5 "flat" outputs typically land at 0.03-0.12.
    #    Genuine clutter (objects, scenes, text) is usually 0.25+.
    #    0.18 catches real problems while allowing SD's inherent softness.
    edges = cv2.Canny(gray, 50, 150)
    edge_density = np.sum(edges > 0) / (edges.shape[0] * edges.shape[1])
    if edge_density > 0.18:
        issues.append(f"Background contains high clutter density ({edge_density:.4f} > 0.18).")

    # 3. Saturation Checker
    #    Threshold 180: rejects neon/rainbow psychedelic outputs (avg sat 200+)
    #    but allows valid pastels and warm tones (avg sat 80-160).
    hsv = cv2.cvtColor(img_cv, cv2.COLOR_BGR2HSV)
    avg_saturation = np.mean(hsv[:, :, 1])
    if avg_saturation > 180:
        issues.append(f"Background color is overly saturated (avg saturation {avg_saturation:.1f} > 180).")

    # 4. Color Uniformity Check
    #    Threshold 55: SD will never produce perfectly uniform solid fills;
    #    even its best "flat color" outputs have std ~15-40 across channels.
    #    Multi-color psychedelic outputs have std 60-100+.
    #    55 catches genuine multi-color chaos while accepting SD's natural softness.
    std_r = np.std(img_np[:, :, 0])
    std_g = np.std(img_np[:, :, 1])
    std_b = np.std(img_np[:, :, 2])
    avg_std = (std_r + std_g + std_b) / 3.0
    if avg_std > 55.0:
        issues.append(f"Background is not uniform enough (avg channel std {avg_std:.1f} > 55.0). Multi-colored output rejected.")

    # 5. Text Detection via EasyOCR (Optional, if installed)
    try:
        import easyocr
        import torch
        device = "cuda" if torch.cuda.is_available() else "cpu"
        reader = easyocr.Reader(['en'], gpu=(device == "cuda"))
        results = reader.readtext(img_np)
        # Higher confidence threshold (0.5) to avoid false hits on noise patterns
        detected_text = [res[1] for res in results if res[2] > 0.5]
        if detected_text:
            issues.append(f"Detected readable text in background: {detected_text}")
    except Exception:
        # EasyOCR might not be loaded or installed, skip silently
        pass

    # 6. MSER text-region fallback (classical CV, no heavy deps).
    #    Works even when EasyOCR is absent. Conservative: only fires when many
    #    letter-sized stable regions cluster, so it won't trip on SD's soft grain.
    try:
        from cv_core import detect_text_regions
        tr = detect_text_regions(pil_image)
        if tr.get("has_text") and tr.get("count", 0) >= 12:
            issues.append(f"MSER detected text-like regions in background ({tr['count']} blobs).")
    except Exception:
        pass

    is_valid = len(issues) == 0
    return is_valid, issues

def generate_with_retry(pipe, mood: str, category: str, is_alcohol: bool, w: int, h: int, max_attempts: int = 3, custom_seed: int = None):
    """
    Full background generation loop with seed variations, CV checks, and fallback to gradients.
    Uses guidance_scale=7.0 (strong prompt adherence) and 25 steps for cleaner flat-color outputs.
    Post-processes with Gaussian blur to smooth away micro-texture before validation.
    """
    import torch
    from gradient_generator import generate_mood_background

    positive_prompt, negative_prompt = build_sd_prompt(mood, category, is_alcohol)

    for attempt in range(1, max_attempts + 1):
        if attempt == 1 and custom_seed is not None:
            seed = custom_seed
        else:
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
                num_inference_steps=25,
                guidance_scale=7.0,
                generator=generator
            ).images[0]

            # Resize the image back to the exact target format size
            if image.size != (w, h):
                image = image.resize((w, h), Image.Resampling.LANCZOS)

            # Smooth away SD micro-texture before validation
            image = _smooth_sd_output(image)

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
