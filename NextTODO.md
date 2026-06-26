## What your project currently does with CV

Just one thing: uses OpenCV to detect if a human face is in the packshot image. That's it. Everything else is text rules and layout logic.

That's a good start. Here is what you can layer on top, in order from easiest to hardest.

---

## The upgrade plan — 6 CV additions

---

### Addition 1 — Better packshot detection with contours (Week 1)

**What the problem is now:** Your system accepts any image as a packshot. It doesn't verify the product is actually visible or centered.

**What you add:** Use contours to find the main object in the packshot. Check that it takes up a reasonable amount of the image (not too tiny, not cut off). If the product is too small or off-center, flag it.

**CV skills you learn:** Thresholding, contours, bounding boxes, area calculation.

```python
import cv2
import numpy as np

def check_packshot_quality(image_path):
    img = cv2.imread(image_path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    
    # threshold to separate product from background
    _, thresh = cv2.threshold(gray, 240, 255, cv2.THRESH_BINARY_INV)
    
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    if not contours:
        return {"pass": False, "reason": "No product detected in packshot"}
    
    # find the biggest contour — that's the product
    largest = max(contours, key=cv2.contourArea)
    area = cv2.contourArea(largest)
    total_area = img.shape[0] * img.shape[1]
    coverage = area / total_area
    
    if coverage < 0.1:
        return {"pass": False, "reason": "Product too small in packshot — must cover at least 10% of image"}
    
    x, y, w, h = cv2.boundingRect(largest)
    center_x = x + w // 2
    center_y = y + h // 2
    img_cx = img.shape[1] // 2
    img_cy = img.shape[0] // 2
    
    # check if product center is within middle 60% of image
    if abs(center_x - img_cx) > img.shape[1] * 0.3:
        return {"pass": False, "reason": "Product is too far off-center horizontally"}
    
    return {"pass": True, "coverage": round(coverage * 100, 1)}
```

---

### Addition 2 — Safe zone checker with actual pixel measurement (Week 1–2)

**What the problem is now:** Your system knows the rule (200px free at top, 250px at bottom for 9:16) but probably enforces it with layout logic, not actual image analysis.

**What you add:** After the banner is generated, scan the actual image pixels. Check if any non-white, non-background content exists in the safe zones. This is a real CV check on the final rendered output.

**CV skills you learn:** Region of interest (ROI) cropping, histogram analysis to detect content in a region.

```python
def check_safe_zones(banner_image_path, format="9x16"):
    img = cv2.imread(banner_image_path)
    h, w = img.shape[:2]
    
    if format == "9x16":
        top_zone = img[0:200, :]        # top 200px
        bottom_zone = img[h-250:h, :]   # bottom 250px
        
        # convert to grayscale and check if it's mostly white/empty
        for zone, name in [(top_zone, "top"), (bottom_zone, "bottom")]:
            gray_zone = cv2.cvtColor(zone, cv2.COLOR_BGR2GRAY)
            # count pixels that are NOT white (below 245 brightness)
            non_white = np.sum(gray_zone < 245)
            total = gray_zone.size
            content_ratio = non_white / total
            
            if content_ratio > 0.02:   # more than 2% non-white = content detected
                return {
                    "pass": False,
                    "reason": f"Content detected in {name} safe zone. Must be clear."
                }
    
    return {"pass": True}
```

---

### Addition 3 — Value tile position and overlap detection (Week 2)

**What the problem is now:** Your rules say value tiles must be in a fixed position and nothing can overlap them. But how do you verify that programmatically on the final image?

**What you add:** Use template matching to find the value tile in the final banner. Then check if any other element overlaps its bounding box.

**CV skills you learn:** Template matching, bounding box overlap (called IoU — Intersection over Union — a core concept in all object detection).

```python
def check_value_tile_overlap(banner_path, tile_template_path):
    banner = cv2.imread(banner_path, 0)      # grayscale
    template = cv2.imread(tile_template_path, 0)
    
    h, w = template.shape
    
    result = cv2.matchTemplate(banner, template, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)
    
    if max_val < 0.7:
        return {"pass": False, "reason": "Value tile not found or not in expected position"}
    
    tile_box = (max_loc[0], max_loc[1], max_loc[0]+w, max_loc[1]+h)
    return {"pass": True, "tile_location": tile_box}

def boxes_overlap(box1, box2):
    # box = (x1, y1, x2, y2)
    x_overlap = max(0, min(box1[2], box2[2]) - max(box1[0], box2[0]))
    y_overlap = max(0, min(box1[3], box2[3]) - max(box1[1], box2[1]))
    return x_overlap > 0 and y_overlap > 0
```

---

### Addition 4 — CNN for packshot classification (Week 3–4)

**What the problem is now:** Your system doesn't know what category of product is in the packshot. A beer bottle and a juice bottle look different — and alcohol needs the Drinkaware lock-up.

**What you add:** A CNN classifier that looks at the packshot and predicts what category it is — alcohol, food, household, personal care, etc. If it detects alcohol, it automatically triggers the Drinkaware rule.

This is the biggest CV upgrade and the most impressive one for your portfolio.

**CV skills you learn:** Transfer learning, fine-tuning a pretrained CNN, building an image classifier.

```python
import torch
import torchvision.transforms as transforms
from torchvision import models
from PIL import Image

# Load a pretrained ResNet and fine-tune the last layer for your categories
def load_product_classifier(model_path):
    model = models.resnet18(pretrained=False)
    # replace last layer with your number of categories
    model.fc = torch.nn.Linear(512, 5)  # 5 categories: alcohol, food, household, personal_care, other
    model.load_state_dict(torch.load(model_path))
    model.eval()
    return model

def classify_packshot(image_path, model):
    transform = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
    ])
    
    img = Image.open(image_path)
    tensor = transform(img).unsqueeze(0)   # add batch dimension
    
    categories = ['alcohol', 'food', 'household', 'personal_care', 'other']
    
    with torch.no_grad():
        output = model(tensor)
        predicted = torch.argmax(output, dim=1).item()
    
    return {
        "category": categories[predicted],
        "requires_drinkaware": categories[predicted] == "alcohol"
    }
```

**How to train this:** Go to Kaggle and search for "product image classification dataset." Alternatively, collect 50–100 images per category from Google Images, label them yourself, and fine-tune ResNet18 using transfer learning. 50 images per class is genuinely enough with transfer learning.

---

### Addition 5 — Contrast checker using actual pixel values (Week 2)

**What the problem is now:** Your compliance rules require WCAG AA contrast. Right now this is probably checked as a rule, not actually measured on the rendered image.

**What you add:** Sample the text color and background color from the actual rendered banner image using OpenCV. Calculate the real contrast ratio.

**CV skills you learn:** Color sampling, HSV/LAB color space, real-world accessibility checking.

```python
def get_contrast_ratio(color1_bgr, color2_bgr):
    # convert BGR to relative luminance
    def luminance(bgr):
        rgb = [x/255.0 for x in reversed(bgr)]
        rgb = [x/12.92 if x <= 0.03928 else ((x+0.055)/1.055)**2.4 for x in rgb]
        return 0.2126*rgb[0] + 0.7152*rgb[1] + 0.0722*rgb[2]
    
    l1 = luminance(color1_bgr)
    l2 = luminance(color2_bgr)
    
    lighter = max(l1, l2)
    darker = min(l1, l2)
    
    ratio = (lighter + 0.05) / (darker + 0.05)
    return ratio

def check_text_contrast(banner_path, text_region):
    img = cv2.imread(banner_path)
    # text_region = (x, y, w, h)
    x, y, w, h = text_region
    region = img[y:y+h, x:x+w]
    
    # sample the most common color (background) and darkest color (text)
    avg_color = region.mean(axis=(0,1)).astype(int)
    dark_pixels = region[region.mean(axis=2) < 100]
    
    if len(dark_pixels) == 0:
        return {"pass": False, "reason": "No text detected in region"}
    
    text_color = dark_pixels.mean(axis=0).astype(int)
    ratio = get_contrast_ratio(text_color, avg_color)
    
    # WCAG AA requires 4.5:1 for normal text
    return {
        "pass": ratio >= 4.5,
        "contrast_ratio": round(ratio, 2),
        "reason": None if ratio >= 4.5 else f"Contrast ratio {ratio:.1f}:1 fails WCAG AA (needs 4.5:1)"
    }
```

---

### Addition 6 — Logo detection and size check (Week 3)

**What the problem is now:** Your system accepts a logo upload but doesn't verify the logo is actually visible and large enough on the final banner.

**What you add:** Use template matching to find the uploaded logo in the final banner. Verify it's present and measure its size relative to the banner.

**CV skills you learn:** Template matching at scale, multi-scale detection.

```python
def verify_logo_placement(banner_path, logo_path, min_size_ratio=0.05):
    banner = cv2.imread(banner_path)
    logo = cv2.imread(logo_path)
    
    banner_gray = cv2.cvtColor(banner, cv2.COLOR_BGR2GRAY)
    logo_gray = cv2.cvtColor(logo, cv2.COLOR_BGR2GRAY)
    
    # try matching at multiple scales (logo might be resized in banner)
    found = None
    for scale in [0.5, 0.75, 1.0, 1.25]:
        resized_logo = cv2.resize(logo_gray, (0,0), fx=scale, fy=scale)
        if resized_logo.shape[0] > banner_gray.shape[0] or resized_logo.shape[1] > banner_gray.shape[1]:
            continue
        result = cv2.matchTemplate(banner_gray, resized_logo, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        if max_val > 0.75:
            h, w = resized_logo.shape
            found = (max_loc, w, h, max_val)
            break
    
    if not found:
        return {"pass": False, "reason": "Logo not found in banner"}
    
    logo_area = found[1] * found[2]
    banner_area = banner.shape[0] * banner.shape[1]
    size_ratio = logo_area / banner_area
    
    if size_ratio < min_size_ratio:
        return {"pass": False, "reason": f"Logo too small — {size_ratio*100:.1f}% of banner area"}
    
    return {"pass": True, "location": found[0], "size_ratio": round(size_ratio*100, 1)}
```

---

## The complete upgrade order

| Week | What you add | CV skill learned |
|---|---|---|
| Week 1 | Packshot quality check | Contours, bounding boxes |
| Week 1 | Safe zone pixel checker | ROI cropping, histograms |
| Week 2 | Value tile overlap detection | Template matching, IoU |
| Week 2 | Contrast ratio checker | Color spaces, pixel sampling |
| Week 3 | Logo detection and size check | Multi-scale template matching |
| Week 3–4 | CNN product classifier | Transfer learning, ResNet |

---

## Why this is brilliant for your learning

Every single addition here solves a real problem in your actual project. You're not doing exercises. You're doing real work that teaches you contours, template matching, color spaces, and CNNs — all the Classical CV core topics — through something you already built and care about.

By the end you'll have a proper CV pipeline running inside a real product. That is exactly the kind of project that gets you hired or wins a hackathon.