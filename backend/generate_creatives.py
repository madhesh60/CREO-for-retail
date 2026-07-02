from formats import FORMATS
from background_generator import generate_background
from gradient_generator import generate_mood_background, generate_gradient_background
from mood_engine import analyse_product_mood, MOOD_STYLES
from composer import compose_creative
from exporter import export_image
from validator import (
    validate_text_content,
    validate_image_content,
    validate_spec,
    check_safe_zones,
    check_value_tile_overlap,
    check_text_contrast,
    check_logo_placement
)

def generate_all(spec, products, logo):
    """
    Full generation pipeline.

    Steps
    -----
    0. Spec validation            (fail fast — blocks everything below)
    1. Text content validation    (banned words, forbidden phrases)
    2. Image content validation   (face detection, CNN alcohol classifier)
    3. Colour Mood Engine         (NEW — extracts mood from primary product)
    4. Per-format composition     (background → compose → post-CV checks)
    5. Export                     (PNG + JPEG ≤ 500 KB)

    The mood detected in step 3 is:
      - Stored in spec["detected_mood"] so the composer can read it
      - Used to generate a gradient background matched to the product
      - Returned to the frontend inside validation["mood"] for display
    """
    outputs = {}

    # Legacy support — accept single PIL Image or list
    if not isinstance(products, list):
        products = [products]

    # 0. Spec Validation (Fail Fast)
    spec_errors = validate_spec(spec)
    if spec_errors:
        return {
            "validation": {
                "valid": False, 
                "errors": spec_errors, 
                "warnings": []
            }
        }

    # 1. Text Validation
    validation = validate_text_content(
        spec.get("main_message") or "",
        spec.get("sub_message") or "",
        spec.get("cta_text") or ""
    )
    
    # 2. Image Validation (Iterate all products)
    for prod in products:
        img_val = validate_image_content(prod)
        
        # Populate classification metrics on validation dictionary
        if "category" in img_val:
            validation["category"] = img_val["category"]
            validation["confidence"] = img_val["confidence"]
            validation["all_scores"] = img_val["all_scores"]
        
        # Capture warnings
        if img_val.get("warning") and img_val.get("message"):
            validation["warnings"].append(img_val["message"])
        
        if not img_val["valid"]:
            # Handle People Detection
            if img_val.get("type") == "people":
                if not spec.get("confirm_people", False):
                    validation["valid"] = False
                    validation["errors"].append(img_val["message"])
                    validation["requires_confirmation"] = True
                    break # Stop at first error
            
            # Handle Alcohol Detection
            elif img_val.get("type") == "alcohol":
                if not spec.get("confirm_drinkaware", False):
                    validation["valid"] = False
                    validation["errors"].append(img_val["message"])
                    validation["requires_compliance"] = True
                    break
                else:
                    # User confirmed compliance, force alcohol mode in composer
                    spec["is_alcohol"] = True
            
            # Handle general errors (like packshot size / quality failures)
            else:
                validation["valid"] = False
                validation["errors"].append(img_val["message"])
                break

    outputs["validation"] = validation

    # Block generation on hard failure
    if not validation["valid"]:
        return outputs

    # ── Step 3: Colour Mood Engine ────────────────────────────────────────────
    # Analyse the primary product packshot to detect its dominant mood.
    # This drives background generation for ALL formats below.
    #
    # Rules:
    #   - Always runs on the first (primary) product image.
    #   - If the user manually picked a background_color in the spec, we
    #     respect that and skip mood-driven generation for that colour.
    #   - The detected mood is stored in spec so composer can access it.
    # ─────────────────────────────────────────────────────────────────────────
    user_picked_colour = spec.get("background_color")    # hex string or None

    mood_result = analyse_product_mood(products[0])
    detected_mood = mood_result["mood"]                   # e.g. "warm", "cool"

    # Persist mood into spec so composer and future modules can read it
    spec["detected_mood"] = detected_mood

    # Also expose it on the validation block so the frontend can display it
    validation["mood"] = detected_mood
    validation["palette"] = [
        list(colour) for colour in mood_result["palette"][:3]  # top 3 as JSON-safe lists
    ]

    print(f"[Pipeline] Mood detected: {detected_mood} | User colour: {user_picked_colour}")

    # Check if AI background generation (Stable Diffusion) is available and should be used
    sd_available = False
    pipe = None
    if not user_picked_colour:
        try:
            from ai_background_generator import sd_pipeline_available, load_sd_pipeline, generate_with_retry
            if sd_pipeline_available():
                pipe = load_sd_pipeline()
                sd_available = True
                print("[Pipeline] Stable Diffusion background generator is active.")
        except Exception as e:
            print(f"[Pipeline] Failed to initialize Stable Diffusion pipeline: {e}. Falling back to gradients.")

    # Clean logo background once before layout composition and validation checks
    if logo:
        try:
            from background_removal import remove_bg
            logo = remove_bg(logo)
            print("[Pipeline] Logo background cleaned successfully.")
        except Exception as e:
            print(f"[Pipeline] Logo background cleaning failed: {e}")

    for fmt, (W, H) in FORMATS.items():

        # ── Background selection ───────────────────────────────────────────
        # Priority order:
        #   1. User manually set a hex colour → use flat background (respect user intent)
        #   2. No user colour AND SD available → generate mood-driven AI background using SD
        #   3. No user colour AND SD unavailable → use mood-driven gradient background (fallback)
        # This means: if the user picks a colour we never override it.
        # ──────────────────────────────────────────────────────────────────
        if user_picked_colour:
            # User explicitly chose a background colour — honour it.
            bg = generate_background("clean", W, H, custom_color=user_picked_colour)
        elif sd_available and pipe is not None:
            # Generate AI background using Stable Diffusion with retry/fallback
            category = validation.get("category", "personal_care")
            is_alcohol = spec.get("is_alcohol", False)
            bg, attempts = generate_with_retry(pipe, detected_mood, category, is_alcohol, W, H)
            validation["bg_attempts"] = validation.get("bg_attempts", 0) + attempts
        else:
            # No manual colour → generate gradient from detected product mood.
            bg = generate_mood_background(detected_mood, W, H)
        
        try:
            # Pass list of products to composer (returns canvas, layout_meta)
            img, layout_meta = compose_creative(bg, products, logo, spec, fmt)
            
            # --- Addition 2: Safe Zone Checker with actual pixel measurement ---
            import cv2
            import numpy as np
            from compliance_rules import ERROR_CODES
            
            img_np = np.array(img)
            if img_np.shape[2] == 4:
                img_cv = cv2.cvtColor(img_np, cv2.COLOR_RGBA2BGR)
            else:
                img_cv = cv2.cvtColor(img_np, cv2.COLOR_RGB2BGR)
                
            sz_res = check_safe_zones(img_cv, fmt)
            if not sz_res["pass"]:
                validation["valid"] = False
                validation["errors"].append(f"[{ERROR_CODES['SAFE_ZONE_VIOLATION']}] {fmt}: {sz_res['reason']}")

            # --- Addition 3: Value Tile Position and Overlap Detection ---
            if layout_meta.get("tile_box") and layout_meta.get("tile_template"):
                vt_res = check_value_tile_overlap(
                    img_cv=img_cv,
                    template_img=layout_meta["tile_template"],
                    expected_box=layout_meta["tile_box"],
                    product_box=layout_meta["product_box"],
                    logo_box=layout_meta["logo_box"]
                )
                if not vt_res["pass"]:
                    validation["valid"] = False
                    validation["errors"].append(f"[{ERROR_CODES['TILE_OVERLAP']}] {fmt}: {vt_res['reason']}")
            
            # --- Addition 5: Contrast Checker ---
            text_boxes = layout_meta.get("text_boxes", {})
            for name, box in text_boxes.items():
                if box:
                    ct_res = check_text_contrast(img_cv, box)
                    if not ct_res["pass"]:
                        validation["valid"] = False
                        validation["errors"].append(
                            f"[{ERROR_CODES['ACCESSIBILITY_CONTRAST']}] {fmt}: Low text contrast in {name} "
                            f"({ct_res['contrast_ratio']}:1 contrast ratio fails WCAG AA, needs at least 4.5:1)"
                        )

            # --- Addition 6: Logo Detection & Size ---
            if layout_meta.get("logo_box") and logo:
                logo_res = check_logo_placement(
                    img_cv=img_cv,
                    logo_img=logo,
                    expected_box=layout_meta["logo_box"]
                )
                if not logo_res["pass"]:
                    validation["valid"] = False
                    validation["errors"].append(f"[{ERROR_CODES['STRUCTURE_MISSING']}] {fmt}: {logo_res['reason']}")
            
            # Requirement: Enable download in final Jpeg and Png.
            # We generate both
            png_b64 = export_image(img, format="PNG")
            jpg_b64 = export_image(img, format="JPEG", max_size_kb=500)
            
            outputs[fmt] = {
                "png": png_b64,
                "jpg": jpg_b64
            }
        except ValueError as e:
            # Handle specific composition failures (e.g. Mandatory Tag missing)
            # We return a simple error object or just skip this format
            print(f"Skipping format {fmt} due to error: {e}")
            outputs[fmt] = {"error": str(e)}

    # Block generation on post-generation validation failure (e.g. Safe Zones)
    if not validation["valid"]:
        return {"validation": validation}

    return outputs