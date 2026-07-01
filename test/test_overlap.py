import sys
import os
import numpy as np
import cv2
from PIL import Image

# Add project root and backend directory to path so we can import modules
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend')))

from backend.generate_creatives import generate_all
from backend.validator import (
    check_value_tile_overlap, 
    boxes_overlap, 
    get_contrast_ratio, 
    check_text_contrast, 
    check_logo_placement
)
from backend.compliance_rules import ERROR_CODES

def create_dummy_images():
    # Create product image (transparent background with a solid object)
    prod = Image.new("RGBA", (200, 300), (0, 0, 0, 0))
    # Draw a simple product shape (e.g. a bottle) in the center
    from PIL import ImageDraw
    draw = ImageDraw.Draw(prod)
    draw.rectangle([50, 50, 150, 250], fill=(50, 150, 50, 255))
    
    # Create logo image
    logo = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    draw_l = ImageDraw.Draw(logo)
    draw_l.ellipse([10, 10, 90, 90], fill=(200, 50, 50, 255))
    
    return prod, logo

def test_boxes_overlap():
    print("Running test_boxes_overlap...")
    # Overlapping boxes
    assert boxes_overlap((0, 0, 10, 10), (5, 5, 15, 15)) == True
    # Non-overlapping boxes
    assert boxes_overlap((0, 0, 10, 10), (11, 11, 20, 20)) == False
    # Border touching (not overlapping)
    assert boxes_overlap((0, 0, 10, 10), (10, 0, 20, 10)) == False
    print("test_boxes_overlap passed!")

def test_check_value_tile_overlap_cv():
    print("Running test_check_value_tile_overlap_cv...")
    
    # Create a dummy banner image (grayscale, white background)
    banner_np = np.ones((500, 500), dtype=np.uint8) * 255
    
    # Draw a dummy tile (a solid dark rectangle at x=300, y=200, w=100, h=50)
    # Inside grayscale banner, draw dark rectangle (value 100)
    banner_np[200:250, 300:400] = 100
    # Add stripes/texture to avoid zero variance in template matching
    banner_np[220:230, 320:380] = 200
    banner_np[240:245, 340:360] = 50
    
    # Create a template (same size and color as the drawn tile, with matching texture)
    template_np = np.ones((50, 100), dtype=np.uint8) * 100
    template_np[20:30, 20:80] = 200
    template_np[40:45, 40:60] = 50
    template_img = Image.fromarray(template_np)
    
    # Convert banner_np to BGR format matching img_cv parameter
    img_cv = cv2.cvtColor(banner_np, cv2.COLOR_GRAY2BGR)
    
    expected_box = (300, 200, 400, 250)
    product_box = (100, 100, 250, 400) # does not overlap
    logo_box = (200, 50, 300, 100) # does not overlap
    
    # Test 1: Successful match, no overlap
    res = check_value_tile_overlap(img_cv, template_img, expected_box, product_box, logo_box)
    assert res["pass"] == True, f"Failed: {res.get('reason')}"
    print("Test 1 (Normal match) passed!")
 
    # Test 2: Misplacement (expected position shifted)
    res_shifted = check_value_tile_overlap(img_cv, template_img, (200, 200, 300, 250), product_box, logo_box)
    assert res_shifted["pass"] == False
    assert "unexpected position" in res_shifted["reason"]
    print("Test 2 (Misplacement detection) passed!")
 
    # Test 3: Overlap with product
    product_box_overlap = (280, 220, 350, 300) # overlaps tile
    res_overlap_prod = check_value_tile_overlap(img_cv, template_img, expected_box, product_box_overlap, logo_box)
    assert res_overlap_prod["pass"] == False
    assert "overlaps with the product" in res_overlap_prod["reason"]
    print("Test 3 (Product overlap detection) passed!")
 
    # Test 4: Overlap with logo
    logo_box_overlap = (350, 220, 450, 300) # overlaps tile
    res_overlap_logo = check_value_tile_overlap(img_cv, template_img, expected_box, product_box, logo_box_overlap)
    assert res_overlap_logo["pass"] == False
    assert "overlaps with the brand logo" in res_overlap_logo["reason"]
    print("Test 4 (Logo overlap detection) passed!")

def test_generate_all_tiles():
    print("Running test_generate_all_tiles...")
    prod, logo = create_dummy_images()
    
    # 1. Test Clubcard Tile
    spec_clubcard = {
        "main_message": "Fresh Oranges",
        "sub_message": "Sweet and juicy",
        "value_tile_type": "Clubcard Value Tile",
        "clubcard_price": "£1.50",
        "regular_price": "£2.50",
        "clubcard_date": "30/06"
    }
    
    res = generate_all(spec_clubcard, [prod], logo)
    assert "validation" in res
    assert res["validation"]["valid"] == True, f"Clubcard validation failed: {res['validation'].get('errors')}"
    assert "instagram_story" in res
    print("Clubcard tile generation and CV validation passed!")

    # 2. Test New Tile
    spec_new = {
        "main_message": "Fresh Oranges",
        "sub_message": "Sweet and juicy",
        "value_tile_type": "New"
    }
    res_new = generate_all(spec_new, [prod], logo)
    assert res_new["validation"]["valid"] == True, f"New validation failed: {res_new['validation'].get('errors')}"
    print("New tile generation and CV validation passed!")

    # 3. Test White Value Tile
    spec_white = {
        "main_message": "Fresh Oranges",
        "sub_message": "Sweet and juicy",
        "value_tile_type": "White Value Tile",
        "value_tile_text": "£1.50"
    }
    res_white = generate_all(spec_white, [prod], logo)
    assert res_white["validation"]["valid"] == True, f"White tile validation failed: {res_white['validation'].get('errors')}"
    print("White tile generation and CV validation passed!")


def test_contrast_calculation():
    print("Running test_contrast_calculation...")
    # Black and White
    ratio_bw = get_contrast_ratio((0, 0, 0), (255, 255, 255))
    assert ratio_bw >= 21.0
    
    # Low contrast (e.g. gray #CCCCCC and white #FFFFFF)
    ratio_low = get_contrast_ratio((204, 204, 204), (255, 255, 255))
    assert ratio_low < 4.5
    
    print("test_contrast_calculation passed!")


def test_check_text_contrast_cv():
    print("Running test_check_text_contrast_cv...")
    # Create a dummy image
    img = np.ones((100, 200, 3), dtype=np.uint8) * 255 # White background
    
    # Draw dark rectangle (black, BGR=[0,0,0]) representing text nested inside
    cv2.rectangle(img, (70, 40), (130, 60), (0, 0, 0), -1)
    
    res = check_text_contrast(img, (50, 30, 150, 70))
    assert res["pass"] == True, f"Failed high contrast: {res}"
    assert res["contrast_ratio"] >= 4.5
    
    # Draw light gray rectangle (BGR=[240,240,240]) representing text nested inside
    img_low = np.ones((100, 200, 3), dtype=np.uint8) * 255
    cv2.rectangle(img_low, (70, 40), (130, 60), (240, 240, 240), -1)
    res_low = check_text_contrast(img_low, (50, 30, 150, 70))
    assert res_low["pass"] == False, f"Failed low contrast detection: {res_low}"
    assert res_low["contrast_ratio"] < 4.5
    print("test_check_text_contrast_cv passed!")


def test_check_logo_placement_cv():
    print("Running test_check_logo_placement_cv...")
    banner_np = np.ones((500, 500, 3), dtype=np.uint8) * 255
    
    # Create a logo (PIL Image, transparent, drawing a solid blue circle)
    logo_img = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    from PIL import ImageDraw
    draw_l = ImageDraw.Draw(logo_img)
    draw_l.ellipse([10, 10, 90, 90], fill=(0, 83, 159, 255))
    
    # Paste logo in banner at expected position (x=200, y=50, w=100, h=100)
    # Blend alpha channel manually onto the banner
    logo_np = np.array(logo_img)
    alpha = logo_np[:, :, 3:4] / 255.0
    logo_rgb = logo_np[:, :, :3]
    banner_np[50:150, 200:300] = (logo_rgb * alpha + banner_np[50:150, 200:300] * (1.0 - alpha)).astype(np.uint8)
    
    expected_box = (200, 50, 300, 150)
    
    # Test 1: Successful match
    res = check_logo_placement(banner_np, logo_img, expected_box, min_size_ratio=0.01)
    assert res["pass"] == True, f"Failed: {res.get('reason')}"
    assert res["confidence"] >= 0.7
    print("Test 1 (Normal logo placement) passed!")
    
    # Test 2: Misplacement
    res_misplaced = check_logo_placement(banner_np, logo_img, (100, 50, 200, 150), min_size_ratio=0.01)
    assert res_misplaced["pass"] == False
    assert "unexpected position" in res_misplaced["reason"]
    print("Test 2 (Logo misplacement) passed!")
    
    # Test 3: Too small (ratio set higher than actual logo size)
    res_small = check_logo_placement(banner_np, logo_img, expected_box, min_size_ratio=0.1)
    assert res_small["pass"] == False
    assert "too small" in res_small["reason"]
    print("Test 3 (Logo size too small) passed!")
    
    print("test_check_logo_placement_cv passed!")


if __name__ == "__main__":
    try:
        test_boxes_overlap()
        test_check_value_tile_overlap_cv()
        test_generate_all_tiles()
        test_contrast_calculation()
        test_check_text_contrast_cv()
        test_check_logo_placement_cv()
        print("\nALL TESTS PASSED SUCCESSFULLY!")
    except Exception as e:
        print(f"\nTEST RUN FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
