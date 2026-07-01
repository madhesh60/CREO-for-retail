import sys
import os
import numpy as np
from PIL import Image

# Add project root and backend directory to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend')))

from backend.classify_packshot import classify_packshot_image, map_imagenet_to_creo
from backend.validator import validate_image_content

def test_map_imagenet_to_creo():
    print("Testing map_imagenet_to_creo category mapper...")
    assert map_imagenet_to_creo("beer bottle") == "alcohol"
    assert map_imagenet_to_creo("red wine") == "alcohol"
    assert map_imagenet_to_creo("soda bottle") == "beverage"
    assert map_imagenet_to_creo("pop bottle") == "beverage"
    assert map_imagenet_to_creo("shampoo bottle") == "personal_care"
    assert map_imagenet_to_creo("soap dispenser") == "personal_care"
    assert map_imagenet_to_creo("detergent bottle") == "other"
    assert map_imagenet_to_creo("spray cleanser") == "other"
    assert map_imagenet_to_creo("banana") == "food"
    assert map_imagenet_to_creo("cereal box") == "food"
    assert map_imagenet_to_creo("golden retriever") == "other"
    print("map_imagenet_to_creo tests passed!")

def test_inference_fallback():
    print("Testing classify_packshot_image inference fallback (ImageNet ResNet18)...")
    # Create a simple 224x224 RGB image
    dummy_img = Image.new("RGB", (224, 224), (255, 255, 255))
    
    # Run classification
    res = classify_packshot_image(dummy_img)
    
    print(f"Classification results on dummy image: {res}")
    
    # Assert result structure
    assert "category" in res
    assert "confidence" in res
    assert "requires_drinkaware" in res
    assert "all_scores" in res
    
    # All scores should sum close to 100% or be mapped properly
    assert len(res["all_scores"]) == 4
    for cat, score in res["all_scores"].items():
        assert isinstance(score, float)
        assert 0.0 <= score <= 100.0
        
    print("classify_packshot_image fallback tests passed!")

def test_validator_integration():
    print("Testing validator.py integrate with CNN classifier...")
    # Create a dummy image with a white background
    dummy_img = Image.new("RGB", (224, 224), (255, 255, 255))
    # Draw a dark product in the center so it passes packshot quality checks
    from PIL import ImageDraw
    draw = ImageDraw.Draw(dummy_img)
    draw.rectangle([50, 50, 174, 174], fill=(50, 50, 50))
    
    # Run validator
    val_res = validate_image_content(dummy_img)
    
    print(f"Validator integration results: {val_res}")
    assert "category" in val_res
    assert "confidence" in val_res
    assert "all_scores" in val_res
    print("Validator integration tests passed!")

if __name__ == "__main__":
    try:
        test_map_imagenet_to_creo()
        test_inference_fallback()
        test_validator_integration()
        print("\nALL CLASSIFIER TESTS PASSED SUCCESSFULLY!")
    except Exception as e:
        print(f"\nTEST RUN FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
