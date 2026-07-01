import sys
import os

# Add project root and backend directory to path to ensure backend imports work
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backend')))

from backend.classify_packshot import classify_packshot_image

def main():
    if len(sys.argv) < 2:
        print("Usage: python test/test_manual.py <path_to_image>")
        print("Example: python test/test_manual.py creo_dataset/alcohol/some_image.png")
        sys.exit(1)
        
    image_path = sys.argv[1]
    if not os.path.exists(image_path):
        print(f"Error: Image not found at {image_path}")
        sys.exit(1)
        
    print(f"Classifying packshot image: {image_path}...")
    result = classify_packshot_image(image_path)
    
    print("\n" + "=" * 40)
    print(f"PREDICTION RESULT: {result['category'].upper()}")
    print(f"CONFIDENCE: {result['confidence']:.1f}%")
    print(f"REQUIRES DRINKAWARE: {result['requires_drinkaware']}")
    print("=" * 40)
    print("\nAll Probability Scores:")
    for cat, score in result["all_scores"].items():
        marker = " <-- (Selected)" if cat == result['category'] else ""
        print(f" - {cat:<15}: {score:>6.1f}%{marker}")

if __name__ == "__main__":
    main()
