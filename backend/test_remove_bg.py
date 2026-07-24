import io
from fastapi.testclient import TestClient
from PIL import Image
from main import app

client = TestClient(app)

def test_remove_bg_endpoint():
    # 1. Create a dummy image with a white background
    img = Image.new("RGBA", (100, 100), (255, 255, 255, 255))
    # Draw a solid red box in the middle
    for x in range(30, 70):
        for y in range(30, 70):
            img.putpixel((x, y), (255, 0, 0, 255))

    img_bytes = io.BytesIO()
    img.save(img_bytes, format="PNG")
    img_bytes.seek(0)

    # 2. Call the /remove-bg endpoint
    response = client.post(
        "/remove-bg",
        files={"image": ("test_image.png", img_bytes, "image/png")}
      )

    # 3. Assertions
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"

    # Load result image and check transparency
    result_img = Image.open(io.BytesIO(response.content)).convert("RGBA")
    assert result_img.size == (100, 100)
    
    # Corner pixel (which was white) should now be transparent
    corner_pixel = result_img.getpixel((0, 0))
    assert corner_pixel[3] == 0, f"Corner pixel alpha should be 0, got {corner_pixel[3]}"
    
    # Center pixel (which was red) should still be red and opaque
    center_pixel = result_img.getpixel((50, 50))
    assert center_pixel[0] == 255
    assert center_pixel[1] == 0
    assert center_pixel[2] == 0
    assert center_pixel[3] == 255, f"Center pixel alpha should be 255, got {center_pixel[3]}"

    print("\n  [PASS] /remove-bg endpoint works and handles background removal correctly!")

if __name__ == "__main__":
    test_remove_bg_endpoint()
