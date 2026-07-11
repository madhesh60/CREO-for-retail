import re
import cv2
import numpy as np
from compliance_rules import FORBIDDEN_TERMS, REQUIRED_TEXT_PATTERNS, PRICE_PATTERNS, ERROR_CODES, TILE_SCHEMAS, LEP_TEMPLATE_RULES

def validate_spec(spec):
    """
    Validates structural rules, Tile constraints, and LEP strictness.
    """
    errors = []
    
    # 1. Structure Check - Check for MISSING keys or empty values
    if not spec.get("main_message") or not str(spec.get("main_message")).strip():
         errors.append(f"[{ERROR_CODES['STRUCTURE_MISSING']}] Headline is mandatory.")
    if not spec.get("sub_message") or not str(spec.get("sub_message")).strip():
         errors.append(f"[{ERROR_CODES['STRUCTURE_MISSING']}] Subhead is mandatory.")
         
    # 2. Tile Constraints
    tile_type = spec.get("value_tile_type")
    if tile_type:
        ALLOWED = ["New", "White Value Tile", "Clubcard Value Tile"]
        if tile_type not in ALLOWED:
             errors.append(f"[{ERROR_CODES['TILE_CONSTRAINT']}] Invalid Tile Type. Only {', '.join(ALLOWED)} allowed.")
        
        # Strict Content Locking
        if tile_type == "New":
            # Must be empty or "New"
            txt = (spec.get("value_tile_text") or "").strip()
            if txt and txt.lower() != "new":
                errors.append(f"[{ERROR_CODES['TILE_CONSTRAINT']}] 'New' tile is locked. No custom text allowed.")

        elif tile_type == "White Value Tile":
            # Must contain price-like digits
            txt = spec.get("value_tile_text") or ""
            if not any(c.isdigit() for c in txt):
                 errors.append(f"[{ERROR_CODES['TILE_CONSTRAINT']}] White Value Tile must contain a price.")
            
    # 3. LEP Mode Check
    if spec.get("template") == "LEP":
        # BG must be white
        if spec.get("background_color") and spec.get("background_color").upper() != "#FFFFFF":
            errors.append(f"[{ERROR_CODES['LEP_VIOLATION']}] LEP mode requires solid white background.")
        
        # Mandatory Tag
        tag = LEP_TEMPLATE_RULES["required_tag"]

    # 4. Tesco Tag Compliance
    # Check strict requirement based on formats
    from formats import FORMATS
    from compliance_rules import TAG_RULES, TESCO_TAGS
    
    # If any active format requires a tag (e.g. Pinterest)
    chk_platforms = [f for f in FORMATS.keys() if f in TAG_RULES["mandatory_platforms"]]
    
    if chk_platforms:
        if not spec.get("tesco_tag") or spec.get("tesco_tag") == "None":
             errors.append(f"[{ERROR_CODES['TAG_MISSING']}] Tesco Tag is MANDATORY for {', '.join(chk_platforms)}.")

    if spec.get("tesco_tag") and spec.get("tesco_tag") != "None":
        if spec.get("tesco_tag") not in TESCO_TAGS:
             errors.append(f"[{ERROR_CODES['TAG_COLLISION']}] Invalid Tesco Tag text. Must be one of: {', '.join(TESCO_TAGS)}")

    # 5. Clubcard Compliance
    if spec.get("value_tile_type") == "Clubcard Value Tile":
        from compliance_rules import CLUBCARD_CONSTRAINTS
        
        # Rule: No CTA allowed
        if spec.get("cta_text"):
             errors.append(f"[{ERROR_CODES['TILE_CONSTRAINT']}] Clubcard creatives must NOT include a CTA.")
             
        # Rule: Date Format DD/MM
        c_date = spec.get("clubcard_date")
        if not c_date:
             errors.append(f"[{ERROR_CODES['STRUCTURE_MISSING']}] Clubcard 'Ends DD/MM' date is mandatory.")
        elif not re.match(r"^\d{1,2}/\d{1,2}$", c_date):
             errors.append(f"[{ERROR_CODES['STRUCTURE_MISSING']}] Invalid Date format. Must be DD/MM.")
             
        # Rule: Price presence
        if not spec.get("clubcard_price"):
             errors.append(f"[{ERROR_CODES['STRUCTURE_MISSING']}] Clubcard Price is required for this tile.")

    return errors
        # Check if tag is present in inputs? Or assume composer adds it?
        # User says "mandatory tag text". We can auto-add or validate.
        # Let's validate if user supplied text matches? or forbid custom text?
        # Usually LEP has strict copy. 
        
    return errors

def validate_text_content(main_message, sub_message, cta_text):
    errors = []
    warnings = []
    
    # Structure Rule: Headline & Subhead Mandatory
    if not main_message or not main_message.strip():
        errors.append(f"[{ERROR_CODES['STRUCTURE_MISSING']}] Headline is MANDATORY.")
    if not sub_message or not sub_message.strip():
        errors.append(f"[{ERROR_CODES['STRUCTURE_MISSING']}] Subhead is MANDATORY.")
        
    combined_text = f"{main_message} {sub_message} {cta_text}".lower()
    
    # 0. Asterisk Check (Rule 2 & 8)
    if "*" in combined_text:
        errors.append(f"[{ERROR_CODES['FORBIDDEN_TERM']}] Asterisks (*) are strictly forbidden. No fine print allowed.")

    # 1. Dictionary Forbidden Terms Check (Rule 1-8)
    for category, terms in FORBIDDEN_TERMS.items():
        for term in terms:
            if term in combined_text:
                errors.append(f"[{ERROR_CODES['FORBIDDEN_TERM']}] Forbidden term '{term}' detected ({category}).")
            
    # 2. Price/Discount Check (Rule 6)
    for pattern in PRICE_PATTERNS:
        if re.search(pattern, combined_text):
             errors.append(f"[{ERROR_CODES['FORBIDDEN_TERM']}] Price call-outs, discounts, or money-off references are NOT allowed.")
             break

    # 3. Mandatory Tags Check (Rule 9)
    # Check Clubcard Mandatory Text & Date Format
    if "clubcard" in combined_text:
        mandatory = REQUIRED_TEXT_PATTERNS["clubcard_mandatory"]
        norm_combined = " ".join(combined_text.split())
        
        # Check specific phrases
        if "selected stores" not in norm_combined or "clubcard/app required" not in norm_combined:
             errors.append(f"[{ERROR_CODES['STRUCTURE_MISSING']}] Clubcard tile detected but mandatory text is missing/incorrect.")
        
        # Date Check: Ends DD/MM
        date_pattern = r"ends\s+(\d{1,2}/\d{1,2})"
        match = re.search(date_pattern, norm_combined)
        if not match:
             errors.append(f"[{ERROR_CODES['STRUCTURE_MISSING']}] Clubcard text must include 'Ends DD/MM' with valid format.")

    # 4. CTA Validation
    # If explicitly detecting auto-generated 'Shop Now' without user intent - we assume validator receives user intent.
    
    return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

def validate_image_content(image_obj):
    """
    Detects people and alcohol bottles in the image using OpenCV.
    Returns a dict with status and flags.
    """
    try:
        # distinct conversion if it's PIL or bytes
        img = None
        if hasattr(image_obj, 'read'):
             # It's a file-like object, read it. 
             try:
                 image_bytes = image_obj.read()
                 image_obj.seek(0)
                 nparr = np.frombuffer(image_bytes, np.uint8)
                 img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
             except Exception:
                 pass
        elif hasattr(image_obj, 'resize'): 
             # It's a PIL Image
             # Convert to numpy
             img = np.array(image_obj)
             # PIL is RGB, OpenCV is BGR
             if img.shape[2] == 4: # RGBA
                 img = cv2.cvtColor(img, cv2.COLOR_RGBA2BGR)
             else:
                 img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)

        if img is not None:
             # 0. Packshot Quality Check
             quality = check_packshot_quality(img)
             if not quality["pass"]:
                 return {
                     "valid": False,
                     "type": "packshot_too_small",
                     "message": f"[{ERROR_CODES['PACKSHOT_TOO_SMALL']}] {quality['reason']}"
                 }
             
             warning_msg = None
             if "warning" in quality:
                 warning_msg = f"[{ERROR_CODES['PACKSHOT_OFF_CENTER']}] {quality['warning']}"

             # 1. Human Detection.
             # Use the classical CV core detector (frontal + profile cascades,
             # deduplicated) at the strict min_neighbors=10 setting to keep the
             # low false-positive rate while catching side-profile faces too.
             try:
                 from cv_core import detect_faces
                 faces = detect_faces(img, scale_factor=1.2, min_neighbors=10, min_size=40)["boxes"]
             except Exception:
                 gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                 face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
                 faces = face_cascade.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=10, minSize=(40, 40))

             if len(faces) > 0:
                 return {
                     "valid": False, 
                     "requires_confirmation": True, 
                     "type": "people",
                     "message": f"[{ERROR_CODES['PEOPLE_DETECTED']}] Human detected in image. Compliance confirmation required."
                 }
            
             # 2. CNN Product Classification
             from classify_packshot import classify_packshot_image
             class_res = classify_packshot_image(img)
             
             if class_res["requires_drinkaware"]:
                 return {
                     "valid": False,
                     "requires_compliance": True,
                     "type": "alcohol",
                     "message": f"[{ERROR_CODES['ALCOHOL_LOCKUP']}] Alcohol product visual detected ({class_res['category']}, {class_res['confidence']}% confidence). Mandatory Drinkaware compliance required.",
                     "category": class_res["category"],
                     "confidence": class_res["confidence"],
                     "all_scores": class_res["all_scores"]
                 }

             if warning_msg:
                 return {
                     "valid": True,
                     "warning": True,
                     "type": "packshot_off_center",
                     "message": warning_msg,
                     "category": class_res["category"],
                     "confidence": class_res["confidence"],
                     "all_scores": class_res["all_scores"]
                 }

    except Exception as e:
        print(f"Image validation error: {e}")
        pass

    return {
         "valid": True,
         "requires_confirmation": False,
         "requires_compliance": False,
         "category": class_res["category"] if 'class_res' in locals() else "unknown",
         "confidence": class_res["confidence"] if 'class_res' in locals() else 0.0,
         "all_scores": class_res["all_scores"] if 'class_res' in locals() else {}
     }

def detect_bottles(img):
    """
    Heuristic bottle detection using contour analysis.
    Refined for better recall (catching more bottles) while maintaining precision.
    """
    try:
        height, width, _ = img.shape
        img_area = height * width
        
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # 1. Edge Detection (Canny) 
        edges = cv2.Canny(gray, 50, 150)
        
        # Dilation to close gaps
        kernel = np.ones((5,5),np.uint8)
        dilated = cv2.dilate(edges, kernel, iterations=2)
        
        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for cnt in contours:
            area = cv2.contourArea(cnt)
            
            # Filter noise (0.5% area) and full-screen backgrounds (>90% area)
            if area < (img_area * 0.005) or area > (img_area * 0.9): 
                continue
                
            x, y, w, h = cv2.boundingRect(cnt)
            aspect_ratio = float(h) / w
            
            # Bottles are vertically oriented.
            # Range 1.5 (stout) to 6.5 (tall)
            if 1.5 < aspect_ratio < 6.5:
                # Rectangularity check: extent
                rect_area = w * h
                extent = float(area) / rect_area
                
                # Bottles have necks, so they fill less of their bounding rect than a box.
                # 0.4 - 0.85 allows for various bottle shapes.
                if 0.4 < extent < 0.85:
                    return True
                
    except Exception as e:
        print(f"Bottle detection error: {e}")
        
    return False

def check_packshot_quality(img):
    """
    Check if the product packshot has acceptable coverage and is reasonably centered.
    """
    try:
        height, width = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # threshold to separate product from background
        # We assume the background is white/light (>=240). 
        # Using THRESH_BINARY_INV, the light background becomes black (0),
        # and the darker product becomes white (255).
        _, thresh = cv2.threshold(gray, 240, 255, cv2.THRESH_BINARY_INV)
        
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return {"pass": False, "reason": "No product detected in packshot"}
        
        # find the biggest contour — that's the product
        largest = max(contours, key=cv2.contourArea)
        area = cv2.contourArea(largest)
        total_area = height * width
        coverage = area / total_area
        
        if coverage < 0.1:
            return {"pass": False, "reason": "Product too small in packshot — must cover at least 10% of image"}
        
        x, y, w, h = cv2.boundingRect(largest)
        center_x = x + w // 2
        img_cx = width // 2
        
        # check if product center is within middle 60% of image horizontally
        if abs(center_x - img_cx) > width * 0.3:
            return {"pass": True, "warning": "Product is too far off-center horizontally", "coverage": round(coverage * 100, 1)}
        
        return {"pass": True, "coverage": round(coverage * 100, 1)}
        
    except Exception as e:
        print(f"Packshot quality check error: {e}")
        return {"pass": False, "reason": f"Failed to analyze packshot image: {str(e)}"}


def validate_layout(fmt, width, height, elements):
    # Placeholder for geometric validation (e.g. is logo top_right?)
    # elements = [{"type": "logo", "box": (x1, y1, x2, y2)}, ...]
    return True


def check_safe_zones(img_or_path, format_name, tolerance=0.01, diff_threshold=15):
    """
    Scans the actual rendered banner image pixels in the top and bottom safe zones.
    Detects if any non-background content exists in these regions.
    Uses a hybrid approach of color deviation and edge detection to prevent
    false positives on smooth gradients or soft AI-generated backgrounds.
    """
    try:
        from compliance_rules import SAFE_ZONES
        
        # 1. Load image if path is given
        if isinstance(img_or_path, str):
            img = cv2.imread(img_or_path)
            if img is None:
                return {"pass": False, "reason": f"Could not read image from path: {img_or_path}"}
        else:
            img = img_or_path

        h, w = img.shape[:2]

        # 2. Determine safe zone heights using compliance rules
        if format_name == "instagram_story":
            safe_top = 200
            safe_bottom = 250
        else:
            sz = SAFE_ZONES.get(format_name, {"top": 50, "bottom": 50})
            safe_top = sz.get("top", 50)
            safe_bottom = sz.get("bottom", 50)

        # If both safe zones are 0, it automatically passes
        if safe_top == 0 and safe_bottom == 0:
            return {"pass": True}

        # 4. Check zones.
        #
        # Gradient-aware detection:
        # A vertical/radial gradient means the background colour changes smoothly
        # from top to bottom. Sampling a single global corner colour (the old
        # behaviour) made a clean bottom-gradient read as "100% occupied". Instead
        # we use a PER-ROW MEDIAN as the background reference: on a compliant banner
        # every row inside a safe zone is uniform background, so its median IS the
        # background colour for that row. Real content (text/logos) is localised and
        # deviates from its row's median, while a smooth gradient matches it exactly.
        zones = []
        if safe_top > 0:
            zones.append((img[0:safe_top, :], "top"))
        if safe_bottom > 0:
            zones.append((img[h-safe_bottom:h, :], "bottom"))

        for zone, name in zones:
            # Check edge density in the safe zone first — a smooth gradient has
            # almost no Canny edges, so it exits cheaply without false positives.
            zone_gray = cv2.cvtColor(zone, cv2.COLOR_BGR2GRAY)
            blurred = cv2.GaussianBlur(zone_gray, (3, 3), 0)
            edges = cv2.Canny(blurred, 30, 100)
            edge_ratio = np.sum(edges > 0) / edges.size

            # If there are no sharp shapes/edges in the region, it's just a
            # background gradient. 0.0015 safely filters empty gradients while catching thin text.
            if edge_ratio > 0.0015:
                zone_i = zone.astype(np.int32)
                # Per-row background reference: median colour across each row's width.
                row_ref = np.median(zone_i, axis=1, keepdims=True).astype(np.int32)  # (zh,1,3)
                diff = np.abs(zone_i - row_ref)                                       # broadcasts to (zh,W,3)
                diff_sum = np.sum(diff, axis=2)

                non_bg_pixels = np.sum(diff_sum > diff_threshold)
                total_pixels = zone.shape[0] * zone.shape[1]
                content_ratio = non_bg_pixels / total_pixels

                if content_ratio > tolerance:
                    return {
                        "pass": False,
                        "reason": f"Content detected in {name} safe zone ({(content_ratio*100):.1f}% of zone occupied)."
                    }

        return {"pass": True}
        
    except Exception as e:
        print(f"Safe zone check error: {e}")
        return {"pass": False, "reason": f"Failed to check safe zones: {str(e)}"}


def boxes_overlap(box1, box2):
    """
    Returns True if box1 and box2 overlap.
    Each box is a tuple (x1, y1, x2, y2).
    """
    if not box1 or not box2:
        return False
    x_overlap = max(0, min(box1[2], box2[2]) - max(box1[0], box2[0]))
    y_overlap = max(0, min(box1[3], box2[3]) - max(box1[1], box2[1]))
    return x_overlap > 0 and y_overlap > 0


def check_value_tile_overlap(img_cv, template_img, expected_box, product_box, logo_box, tolerance_px=10):
    """
    Performs template matching to find the value tile in the final banner.
    Verifies that the tile is found with a match score >= 0.7.
    Checks if the detected position is close to the expected position.
    Checks if it overlaps with the product or logo bounding boxes.
    """
    try:
        # Convert banner to grayscale
        banner_gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
        
        # Convert template_img (PIL Image) to grayscale numpy array
        template_np = np.array(template_img)
        if len(template_np.shape) == 3:
            if template_np.shape[2] == 4:
                template_cv = cv2.cvtColor(template_np, cv2.COLOR_RGBA2GRAY)
            else:
                template_cv = cv2.cvtColor(template_np, cv2.COLOR_RGB2GRAY)
        else:
            template_cv = template_np
            
        h, w = template_cv.shape
        
        # Match template
        result = cv2.matchTemplate(banner_gray, template_cv, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        
        if max_val < 0.7:
            return {
                "pass": False,
                "reason": f"Value tile not found in banner (match confidence: {max_val:.2f} < 0.70)"
            }
            
        detected_box = (max_loc[0], max_loc[1], max_loc[0] + w, max_loc[1] + h)
        
        # Check expected position
        exp_x, exp_y = expected_box[0], expected_box[1]
        x_diff = abs(max_loc[0] - exp_x)
        y_diff = abs(max_loc[1] - exp_y)
        
        if x_diff > tolerance_px or y_diff > tolerance_px:
            return {
                "pass": False,
                "reason": f"Value tile detected at unexpected position {detected_box} (expected near {expected_box})"
            }
            
        # Check overlap with product
        if boxes_overlap(detected_box, product_box):
            return {
                "pass": False,
                "reason": "Value tile overlaps with the product packshot. Keep them separated."
            }
            
        # Check overlap with logo
        if boxes_overlap(detected_box, logo_box):
            return {
                "pass": False,
                "reason": "Value tile overlaps with the brand logo. Keep them separated."
            }
            
        return {
            "pass": True,
            "tile_location": detected_box,
            "confidence": round(max_val, 2)
        }
    except Exception as e:
        return {"pass": False, "reason": f"Failed to verify value tile: {str(e)}"}


def get_contrast_ratio(color1_bgr, color2_bgr):
    """
    Computes WCAG 2.0 contrast ratio between two BGR colors.
    """
    def luminance(bgr):
        # Convert BGR to RGB relative luminance
        rgb = [x / 255.0 for x in reversed(bgr)]
        rgb = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in rgb]
        return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
    
    l1 = luminance(color1_bgr)
    l2 = luminance(color2_bgr)
    
    lighter = max(l1, l2)
    darker = min(l1, l2)
    
    return (lighter + 0.05) / (darker + 0.05)


def check_text_contrast(img_cv, text_region):
    """
    Calculates the contrast ratio of the text inside the given bounding box region.
    Uses percentile-based relative luminance (98th vs 2nd percentile) to compare
    the brightest and darkest regions. This is statistically robust to thin text,
    gradient backgrounds, and noise.
    """
    try:
        x1, y1, x2, y2 = [int(v) for v in text_region]
        h_img, w_img = img_cv.shape[:2]
        
        # Clamp coordinates to image boundaries
        x1 = max(0, min(x1, w_img - 1))
        y1 = max(0, min(y1, h_img - 1))
        x2 = max(x1 + 1, min(x2, w_img))
        y2 = max(y1 + 1, min(y2, h_img))
        
        region = img_cv[y1:y2, x1:x2]
        if region.size == 0:
            return {"pass": True, "contrast_ratio": 21.0}
        
        rh, rw = region.shape[:2]
        if rh < 2 or rw < 2:
            return {"pass": True, "contrast_ratio": 21.0}
            
        # Convert BGR to Relative Luminance
        b = region[:, :, 0] / 255.0
        g = region[:, :, 1] / 255.0
        r = region[:, :, 2] / 255.0
        
        # Apply sRGB gamma correction
        r_lum = np.where(r <= 0.03928, r / 12.92, ((r + 0.055) / 1.055) ** 2.4)
        g_lum = np.where(g <= 0.03928, g / 12.92, ((g + 0.055) / 1.055) ** 2.4)
        b_lum = np.where(b <= 0.03928, b / 12.92, ((b + 0.055) / 1.055) ** 2.4)
        
        luminance = 0.2126 * r_lum + 0.7152 * g_lum + 0.0722 * b_lum
        
        p_high = np.percentile(luminance, 98)
        p_low = np.percentile(luminance, 2)
        
        # If the range of luminance is extremely narrow, the box is uniform (no text)
        if (p_high - p_low) < 0.04:
            return {"pass": True, "contrast_ratio": 21.0}
            
        ratio = (p_high + 0.05) / (p_low + 0.05)
        
        return {
            "pass": ratio >= 4.5,
            "contrast_ratio": round(ratio, 2)
        }
        
    except Exception as e:
        print(f"Error checking text contrast: {e}")
        return {"pass": True, "contrast_ratio": 21.0}


def check_logo_placement(img_cv, logo_img, expected_box, min_size_ratio=0.01, tolerance_px=15):
    """
    Finds the logo in the final banner using multi-scale template matching.
    Scales are searched relative to the expected size of the logo in the banner.
    """
    try:
        from PIL import Image
        banner_gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
        h_banner, w_banner = banner_gray.shape
        banner_area = h_banner * w_banner
        
        # Calculate expected size from the expected box
        exp_x1, exp_y1, exp_x2, exp_y2 = expected_box
        exp_w = exp_x2 - exp_x1
        exp_h = exp_y2 - exp_y1
        
        # Resize logo to expected size first
        logo_resized_pil = logo_img.resize((exp_w, exp_h), Image.Resampling.LANCZOS)
        logo_np = np.array(logo_resized_pil)
        
        if len(logo_np.shape) == 3:
            # Handle alpha blend transparency on the actual banner background color
            if logo_np.shape[2] == 4:
                alpha = logo_np[:, :, 3:4] / 255.0
                # Sample background color from top-left corner of the banner (BGR to RGB)
                bg_color_rgb = img_cv[0, 0][::-1]
                bg = np.ones_like(logo_np[:, :, :3]) * bg_color_rgb
                logo_rgb = (logo_np[:, :, :3] * alpha + bg * (1.0 - alpha)).astype(np.uint8)
                logo_gray = cv2.cvtColor(logo_rgb, cv2.COLOR_RGB2GRAY)
            else:
                logo_gray = cv2.cvtColor(logo_np, cv2.COLOR_RGB2GRAY)
        else:
            logo_gray = logo_np

        best_val = -1
        best_loc = None
        best_w, best_h = 0, 0
        
        # Search scales around the expected size (0.8x to 1.2x)
        for scale in [0.8, 0.9, 1.0, 1.1, 1.2]:
            lw = int(logo_gray.shape[1] * scale)
            lh = int(logo_gray.shape[0] * scale)
            
            if lw < 10 or lh < 10 or lw >= w_banner or lh >= h_banner:
                continue
                
            resized_logo = cv2.resize(logo_gray, (lw, lh), interpolation=cv2.INTER_AREA)
            
            result = cv2.matchTemplate(banner_gray, resized_logo, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)
            
            if max_val > best_val:
                best_val = max_val
                best_loc = max_loc
                best_w, best_h = lw, lh

        if best_val < 0.7:
            return {
                "pass": False,
                "reason": f"Logo not found in banner (match confidence: {best_val:.2f} < 0.70)"
            }
            
        detected_box = (best_loc[0], best_loc[1], best_loc[0] + best_w, best_loc[1] + best_h)
        logo_area = best_w * best_h
        size_ratio = logo_area / banner_area
        width_ratio = best_w / w_banner   # logo prominence relative to banner width

        # 1. Position Verification
        x_diff = abs(best_loc[0] - exp_x1)
        y_diff = abs(best_loc[1] - exp_y1)

        if x_diff > tolerance_px or y_diff > tolerance_px:
            return {
                "pass": False,
                "reason": f"Logo detected at unexpected position {detected_box} (expected near {expected_box})"
            }

        # 2. Size Verification.
        # Area ratio alone unfairly penalises tall formats (9:16 story): a logo that
        # is prominent by width can still be <1% of the huge canvas area. So a logo
        # is "visible enough" if it meets the area floor OR occupies a meaningful
        # fraction of the banner width (>= 8%).
        if size_ratio < min_size_ratio and width_ratio < 0.08:
            return {
                "pass": False,
                "reason": f"Logo size is too small ({(size_ratio*100):.2f}% of banner area / "
                          f"{(width_ratio*100):.1f}% of width, required >= {(min_size_ratio*100):.2f}% area or 8% width)"
            }

        return {
            "pass": True,
            "logo_location": detected_box,
            "confidence": round(best_val, 2),
            "size_ratio": round(size_ratio * 100, 2)
        }
        
    except Exception as e:
        return {"pass": False, "reason": f"Failed to verify logo placement: {str(e)}"}



