# CV Upgrades Strategy Guide: Local vs. Colab Workflow

This document provides a breakdown of the 6 CV additions described in [NextTODO.md](file:///C:/Users/RAJ/Desktop/PROJs/CREO/NextTODO.md), clarifying which components run locally, which require Google Colab, and identifying high-impact "resume-builder" tasks.

---

## 1. Local vs. Colab Split for the 6 CV Additions

Here is where each task is executed and why.

| Task | Environment | Execution Details & Strategy |
| :--- | :--- | :--- |
| **Addition 1: Packshot Quality Check** (Contours) | **100% Local** | Lightweight OpenCV image processing (`cv2.findContours`). Runs fast on CPU inside FastAPI. |
| **Addition 2: Safe Zone Checker** (Pixel Histograms) | **100% Local** | Basic pixel-counting logic in grayscale regions. Extremely fast and low overhead. |
| **Addition 3: Overlap Detection** (Template Matching) | **100% Local** | OpenCV template matching (`cv2.matchTemplate`). Very fast on standard image sizes. |
| **Addition 4: CNN Product Classifier** (ResNet18) | **Colab (Train)**<br>**Local (Inference)** | **Training:** Needs GPU + labeled dataset. We will train it in Google Colab.<br>**Inference:** We will export the trained model to **ONNX format** in Colab, and load it locally via OpenCV's DNN module (`cv2.dnn.readNetFromONNX`). No PyTorch dependencies needed in production! |
| **Addition 5: Contrast Checker** (WCAG AA Formula) | **100% Local** | Math-based color space sampling (BGR to Relative Luminance). 100% local. |
| **Addition 6: Logo Detection & Size** (Multi-Scale Template) | **100% Local** | OpenCV template matching at multiple scales. Fast and runs locally. |

---

## 2. Deep Dive: The CNN (Addition 4) Colab-to-Local Workflow

To keep your FastAPI backend fast, containerized, and clean, we will avoid installing heavy machine learning frameworks like `torch` and `torchvision` locally. Instead, we will use an industry-standard production deployment workflow:

```mermaid
graph TD
    A[Collect Dataset: 50-100 images/class] --> B[Upload to Google Colab]
    B --> C[Fine-tune ResNet18 using PyTorch + GPU]
    C --> D[Export model to ONNX format: 'model.onnx']
    D --> E[Download 'model.onnx' to local assets]
    E --> F[Load locally in FastAPI using cv2.dnn.readNetFromONNX]
    F --> G[Run inference locally on uploaded packshots]
```

### Resume Impact of this Workflow:
- **No ML bloat in production:** Proves you know how to build lean production APIs by keeping `torch` off the server.
- **ONNX Runtime/OpenCV DNN:** Demonstrates advanced knowledge of model serialization, interoperability, and optimized CPU deployment.

---

## 3. High-Value "Big Tasks" to Maximize Resume Appeal

To take this from a standard project to an outstanding resume-grade portfolio piece, we should implement these architectural enhancements alongside the CV rules:

### A. Interactive Compliance Overlay (Frontend)
*   **What it is:** Instead of just returning text errors (e.g., `"Content detected in bottom safe zone"`), the backend returns coordinate regions of violations.
*   **How it works:** The frontend renders a canvas/image element highlighting violations (e.g., drawing red bounding boxes over overlapping text or safe zone intrusions).
*   **Why it's cool:** It mimics real production tools like Figma or Canva and showcases full-stack visual engineering.

### B. Dynamic Model Quantization (Colab/Local)
*   **What it is:** Quantizing the ONNX model from Float32 to Int8.
*   **Why it's cool:** Reduces the final model size from ~45MB to ~11MB and speeds up CPU inference times by 2-3x. A stellar talking point for any ML engineering resume.

### C. Compliance Audit Trail (Database & Devops)
*   **What it is:** Storing validation and compliance reports in MongoDB.
*   **How it works:** Save each check (pass/fail status, contrast ratios, category predictions) to Mongo, creating a dashboard where admins can see "Ad-campaign compliance rate over time."
*   **Why it's cool:** Demonstrates enterprise-grade auditing architecture.

---

## 4. Proposed Phase Plan

Here is the proposed sequence of action:

```mermaid
gantt
    title CREO CV Upgrades Plan
    dateFormat  YYYY-MM-DD
    section Phase 1: Local CV
    Contours & Safe Zones (Additions 1, 2, 5)   :active, des1, 2026-06-26, 3d
    Template Matching & Overlaps (Additions 3, 6) : des2, after des1, 2d
    section Phase 2: CNN & Colab
    Colab Training Script & Dataset Guide   : des3, after des2, 2d
    ONNX Conversion & OpenCV DNN Inference  : des4, after des3, 2d
    section Phase 3: Frontend Integration
    Interactive Compliance Visualizer UI    : des5, after des4, 3d
```
