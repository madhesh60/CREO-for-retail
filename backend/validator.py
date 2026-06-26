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
            txt = spec.get("value_tile_text", "").strip()
            if txt and txt.lower() != "new":
                errors.append(f"[{ERROR_CODES['TILE_CONSTRAINT']}] 'New' tile is locked. No custom text allowed.")

        elif tile_type == "White Value Tile":
            # Must contain price-like digits
            txt = spec.get("value_tile_text", "")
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

             # 1. Human Detection
             gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
             # Load face cascade
             face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
             
             # Higher threshold to reduce false positives (Set to 10 for strictness as requested)
             faces = face_cascade.detectMultiScale(gray, scaleFactor=1.2, minNeighbors=10, minSize=(40, 40))
             
             if len(faces) > 0:
                 return {
                     "valid": False, 
                     "requires_confirmation": True, 
                     "type": "people",
                     "message": f"[{ERROR_CODES['PEOPLE_DETECTED']}] Human detected in image. Compliance confirmation required."
                 }
            
             # 2. Alcohol/Bottle Detection
             if detect_bottles(img):
                 return {
                     "valid": False,
                     "requires_compliance": True,
                     "type": "alcohol",
                     "message": f"[{ERROR_CODES['ALCOHOL_LOCKUP']}] Alcohol product visual detected. Mandatory Drinkaware compliance required."
                 }

             if warning_msg:
                 return {
                     "valid": True,
                     "warning": True,
                     "type": "packshot_off_center",
                     "message": warning_msg
                 }

    except Exception as e:
        print(f"Image validation error: {e}")
        pass

    return {"valid": True, "requires_confirmation": False, "requires_compliance": False}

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

        # 3. Sample the background color from the top-left corner (0, 0)
        # We use a 5x5 region to average/median out any border noise
        corner_region = img[0:5, 0:5]
        bg_color = np.median(corner_region, axis=(0, 1)).astype(np.int32)

        # 4. Check zones
        zones = []
        if safe_top > 0:
            zones.append((img[0:safe_top, :], "top"))
        if safe_bottom > 0:
            zones.append((img[h-safe_bottom:h, :], "bottom"))

        for zone, name in zones:
            # Calculate color difference for each pixel
            diff = np.abs(zone.astype(np.int32) - bg_color)
            diff_sum = np.sum(diff, axis=2)

            # Count pixels that deviate from background color by more than the threshold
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

