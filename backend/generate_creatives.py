from formats import FORMATS
from background_generator import generate_background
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
    outputs = {}
    
    # Legacy support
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
    
    for fmt, (W, H) in FORMATS.items():
        bg = generate_background("clean", W, H, custom_color=spec.get("background_color"))
        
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