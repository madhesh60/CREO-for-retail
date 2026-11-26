"""
cv_core.py — CREO Classical Computer Vision Core
================================================

A dependency-light toolbox of *classical* computer-vision routines (OpenCV +
NumPy + a little scikit-image) that power CREO's compliance, quality and
auto-layout intelligence. Nothing here needs a GPU, a neural net checkpoint, or
an internet connection — every function degrades gracefully and never raises,
so the generation pipeline can call any of them without a try/except of its own.

Design rules for this module:
  * Accept either a PIL.Image or a NumPy array everywhere (see `_to_bgr`).
  * Never raise to the caller — return a safe, neutral result on failure.
  * Pure classical CV: FFT saliency, MSER text detection, Laplacian focus,
    integral-image variance, HSV colour-harmony, LMS colour-blindness models.

Public API (grouped):
  Quality      : image_quality_metrics, is_blurry
  Text/Content : detect_text_regions, busyness_score, saliency_map
  Layout       : find_flattest_region, salient_bbox, auto_trim
  Colour       : dominant_colors, palette_harmony, wcag_contrast_ratio,
                 nearest_compliant_text_color, simulate_colorblindness
  Faces        : detect_faces
"""

from __future__ import annotations

import numpy as np

try:
    import cv2

    _HAS_CV2 = True
except Exception:  # pragma: no cover
    _HAS_CV2 = False

try:
    from PIL import Image

    _HAS_PIL = True
except Exception:  # pragma: no cover
    _HAS_PIL = False


# ---------------------------------------------------------------------------
# Input normalisation helpers
# ---------------------------------------------------------------------------
def _to_bgr(img):
    """
    Normalise any input (PIL RGB/RGBA or NumPy RGB/RGBA/BGR/gray) to a 3-channel
    uint8 BGR array — the format OpenCV expects. Returns None on failure.
    """
    try:
        if _HAS_PIL and isinstance(img, Image.Image):
            arr = np.array(img.convert("RGB"))  # RGB
            return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR) if _HAS_CV2 else arr[:, :, ::-1].copy()
        arr = np.asarray(img)
        if arr.ndim == 2:  # grayscale
            return (
                cv2.cvtColor(arr.astype(np.uint8), cv2.COLOR_GRAY2BGR)
                if _HAS_CV2
                else np.stack([arr] * 3, -1)
            )
        if arr.shape[2] == 4:  # assume RGBA -> composite on white
            rgb = arr[:, :, :3].astype(np.float32)
            a = arr[:, :, 3:4].astype(np.float32) / 255.0
            rgb = (rgb * a + 255.0 * (1 - a)).astype(np.uint8)
            return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR) if _HAS_CV2 else rgb[:, :, ::-1].copy()
        # 3-channel: caller-provided arrays from the pipeline are already BGR;
        # PIL-derived arrays are handled above. Assume BGR here.
        return arr.astype(np.uint8)
    except Exception:
        return None


def _to_gray(img):
    bgr = _to_bgr(img)
    if bgr is None:
        return None
    if _HAS_CV2:
        return cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    return (0.114 * bgr[:, :, 0] + 0.587 * bgr[:, :, 1] + 0.299 * bgr[:, :, 2]).astype(np.uint8)


# ---------------------------------------------------------------------------
# 1. IMAGE QUALITY METRICS  (Laplacian focus, exposure, contrast)
# ---------------------------------------------------------------------------
def image_quality_metrics(img):
    """
    Classical no-reference quality metrics for an uploaded packshot.

    Returns dict:
        focus       : variance of the Laplacian (higher = sharper). <100 ~ blurry.
        brightness  : mean luma 0-255.
        contrast    : std of luma (spread of tones).
        exposure    : 'ok' | 'underexposed' | 'overexposed'
        sharp       : bool (focus above blur threshold)
        score       : 0-100 overall heuristic quality score
    """
    gray = _to_gray(img)
    if gray is None:
        return {
            "focus": 0.0,
            "brightness": 0.0,
            "contrast": 0.0,
            "exposure": "unknown",
            "sharp": False,
            "score": 0,
        }

    if _HAS_CV2:
        focus = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    else:  # simple gradient energy fallback
        gx = np.diff(gray.astype(np.float64), axis=1)
        gy = np.diff(gray.astype(np.float64), axis=0)
        focus = float(gx.var() + gy.var())

    brightness = float(gray.mean())
    contrast = float(gray.std())

    if brightness < 45:
        exposure = "underexposed"
    elif brightness > 215:
        exposure = "overexposed"
    else:
        exposure = "ok"

    sharp = focus >= 100.0

    # Heuristic 0-100 score: reward focus & contrast, penalise bad exposure.
    focus_score = min(1.0, focus / 300.0)
    contrast_score = min(1.0, contrast / 70.0)
    exposure_score = 1.0 if exposure == "ok" else 0.5
    score = int(round(100 * (0.5 * focus_score + 0.3 * contrast_score + 0.2 * exposure_score)))

    return {
        "focus": round(focus, 1),
        "brightness": round(brightness, 1),
        "contrast": round(contrast, 1),
        "exposure": exposure,
        "sharp": bool(sharp),
        "score": score,
    }


def is_blurry(img, threshold=100.0):
    """True if the image's variance-of-Laplacian focus is below `threshold`."""
    return image_quality_metrics(img)["focus"] < threshold


# ---------------------------------------------------------------------------
# 2. TEXT REGION DETECTION  (MSER — for "no text in background" compliance)
# ---------------------------------------------------------------------------
def detect_text_regions(img, min_area=40, max_area_ratio=0.05):
    """
    Detect text-like regions. Primary detector is MSER (Maximally Stable Extremal
    Regions); when MSER yields nothing (some OpenCV builds return no regions) we
    fall back to connected components on an adaptive-threshold binarisation and
    keep compact, letter-sized blobs.

    Returns dict:
        boxes        : list of (x, y, w, h)
        count        : number of text-like regions
        text_ratio   : fraction of image area covered by them
        has_text     : bool (heuristic - several letter-sized blobs present)
        method       : 'mser' | 'components' | 'none'
    """
    empty = {"boxes": [], "count": 0, "text_ratio": 0.0, "has_text": False, "method": "none"}
    gray = _to_gray(img)
    if gray is None or not _HAS_CV2:
        return empty

    h, w = gray.shape
    area = float(h * w)
    max_area = area * max_area_ratio

    def _filter(raw_boxes):
        boxes, covered = [], 0
        for x, y, bw, bh in raw_boxes:
            if bh == 0:
                continue
            aspect = bw / float(bh)
            if 0.1 < aspect < 10 and min_area <= bw * bh <= max_area:
                boxes.append((int(x), int(y), int(bw), int(bh)))
                covered += bw * bh
        ratio = covered / area if area else 0.0
        return boxes, ratio

    boxes, text_ratio, method = [], 0.0, "none"
    try:
        mser = cv2.MSER_create()
        try:
            mser.setMinArea(int(min_area))
            mser.setMaxArea(int(max_area))
        except Exception:
            pass
        regions, _ = mser.detectRegions(gray)
        boxes, text_ratio = _filter(cv2.boundingRect(pts.reshape(-1, 1, 2)) for pts in regions)
        if boxes:
            method = "mser"
    except Exception:
        boxes = []

    if not boxes:
        try:
            # Dark-on-light and light-on-dark glyphs: binarise both polarities.
            blur = cv2.GaussianBlur(gray, (3, 3), 0)
            raw = []
            for invert in (False, True):
                thresh_type = cv2.THRESH_BINARY_INV if not invert else cv2.THRESH_BINARY
                binary = cv2.adaptiveThreshold(
                    blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, thresh_type, 15, 8
                )
                n, _labels, stats, _cent = cv2.connectedComponentsWithStats(binary, connectivity=8)
                for i in range(1, n):
                    x, y, bw, bh, a = stats[i]
                    # Require the component to actually fill a letter-like share of its box.
                    if a >= 0.15 * bw * bh:
                        raw.append((x, y, bw, bh))
            boxes, text_ratio = _filter(raw)
            if boxes:
                method = "components"
        except Exception:
            boxes, text_ratio = [], 0.0

    has_text = len(boxes) >= 8 and text_ratio > 0.004
    return {
        "boxes": boxes,
        "count": len(boxes),
        "text_ratio": round(text_ratio, 4),
        "has_text": bool(has_text),
        "method": method,
    }


# ---------------------------------------------------------------------------
# 3. SALIENCY  (spectral-residual, pure NumPy FFT — no opencv-contrib needed)
# ---------------------------------------------------------------------------
def saliency_map(img, resize=64):
    """
    Spectral-residual saliency (Hou & Zhang, 2007) implemented with NumPy FFT so
    it works without opencv-contrib. Returns a float32 saliency map in [0, 1] at
    the ORIGINAL image resolution (bright = salient / attention-grabbing).
    """
    gray = _to_gray(img)
    if gray is None:
        return None
    try:
        h0, w0 = gray.shape
        small = gray.astype(np.float32)
        if _HAS_CV2:
            small = cv2.resize(small, (resize, resize), interpolation=cv2.INTER_AREA)
        else:
            small = np.array(Image.fromarray(gray).resize((resize, resize))) if _HAS_PIL else small

        f = np.fft.fft2(small)
        log_amp = np.log(np.abs(f) + 1e-8)
        phase = np.angle(f)
        # Spectral residual = log-amplitude minus its local average.
        if _HAS_CV2:
            avg = cv2.blur(log_amp, (3, 3))
        else:
            avg = _box_blur(log_amp, 3)
        residual = log_amp - avg
        sal = np.abs(np.fft.ifft2(np.exp(residual + 1j * phase))) ** 2
        if _HAS_CV2:
            sal = cv2.GaussianBlur(sal, (0, 0), sigmaX=2.5)
            sal = cv2.resize(sal, (w0, h0), interpolation=cv2.INTER_LINEAR)
        else:
            sal = np.array(
                Image.fromarray((sal / (sal.max() + 1e-8) * 255).astype(np.uint8)).resize((w0, h0))
            ).astype(np.float32)
        sal = sal - sal.min()
        sal = sal / (sal.max() + 1e-8)
        return sal.astype(np.float32)
    except Exception:
        return None


def _box_blur(a, k):
    """Tiny separable box blur fallback (used only when cv2 is unavailable)."""
    pad = k // 2
    ap = np.pad(a, pad, mode="edge")
    out = np.zeros_like(a, dtype=np.float64)
    for i in range(k):
        for j in range(k):
            out += ap[i : i + a.shape[0], j : j + a.shape[1]]
    return out / (k * k)


def salient_bbox(img, thresh=0.35):
    """
    Bounding box (x1, y1, x2, y2) around the most salient region — useful for
    knowing where the product's visual mass sits so we can avoid covering it.
    Returns None if nothing stands out.
    """
    sal = saliency_map(img)
    if sal is None:
        return None
    mask = sal > thresh
    if mask.sum() < 20:
        mask = sal > (sal.mean() + sal.std())
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return None
    return (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))


# ---------------------------------------------------------------------------
# 4. BUSYNESS  (edge density + colour entropy — background suitability)
# ---------------------------------------------------------------------------
def busyness_score(img):
    """
    How 'busy'/cluttered an image is (0 = flat, 1 = chaotic). Combines Canny edge
    density with colour-histogram entropy. A good text-overlay background scores low.
    """
    gray = _to_gray(img)
    bgr = _to_bgr(img)
    if gray is None or bgr is None:
        return {"busyness": 1.0, "edge_density": 1.0, "color_entropy": 1.0, "flat_enough": False}
    try:
        if _HAS_CV2:
            edges = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), 50, 150)
            edge_density = float(np.count_nonzero(edges)) / edges.size
        else:
            gx = np.abs(np.diff(gray.astype(float), axis=1)).mean()
            edge_density = min(1.0, gx / 40.0)

        # Colour entropy over a coarse hue histogram.
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV) if _HAS_CV2 else None
        if hsv is not None:
            hist = cv2.calcHist([hsv], [0], None, [32], [0, 180]).flatten()
            p = hist / (hist.sum() + 1e-8)
            p = p[p > 0]
            entropy = float(-(p * np.log2(p)).sum()) / 5.0  # /log2(32)=5 → 0..1
        else:
            entropy = 0.5

        busyness = float(np.clip(0.6 * min(1.0, edge_density / 0.08) + 0.4 * entropy, 0, 1))
        return {
            "busyness": round(busyness, 3),
            "edge_density": round(edge_density, 4),
            "color_entropy": round(entropy, 3),
            "flat_enough": busyness < 0.45,
        }
    except Exception:
        return {"busyness": 1.0, "edge_density": 1.0, "color_entropy": 1.0, "flat_enough": False}


# ---------------------------------------------------------------------------
# 5. FLATTEST REGION  (integral-image variance — where to place text)
# ---------------------------------------------------------------------------
def find_flattest_region(img, region_h, region_w, step=None):
    """
    Slide a (region_h x region_w) window and find the position with the LOWEST
    local variance — i.e. the calmest, most uniform patch, ideal for overlaying
    text with guaranteed readability. Uses integral images of I and I^2 so the
    variance of every window is O(1). Returns (x1, y1, x2, y2) or None.
    """
    gray = _to_gray(img)
    if gray is None:
        return None
    try:
        g = gray.astype(np.float64)
        H, W = g.shape
        rh, rw = int(min(region_h, H)), int(min(region_w, W))
        if rh < 2 or rw < 2:
            return None
        step = step or max(8, min(rh, rw) // 4)

        # Integral images (sum and squared-sum) with a zero border row/col.
        S = np.zeros((H + 1, W + 1), np.float64)
        S2 = np.zeros((H + 1, W + 1), np.float64)
        S[1:, 1:] = np.cumsum(np.cumsum(g, 0), 1)
        S2[1:, 1:] = np.cumsum(np.cumsum(g * g, 0), 1)
        n = rh * rw

        best_var, best = None, None
        for y in range(0, H - rh + 1, step):
            for x in range(0, W - rw + 1, step):
                y2, x2 = y + rh, x + rw
                s = S[y2, x2] - S[y, x2] - S[y2, x] + S[y, x]
                sq = S2[y2, x2] - S2[y, x2] - S2[y2, x] + S2[y, x]
                var = sq / n - (s / n) ** 2
                if best_var is None or var < best_var:
                    best_var, best = var, (x, y, x2, y2)
        return best
    except Exception:
        return None


# ---------------------------------------------------------------------------
# 6. AUTO-TRIM  (crop empty/transparent borders around a packshot)
# ---------------------------------------------------------------------------
def auto_trim(img, bg_tol=12, pad=4):
    """
    Trim uniform/transparent borders around a product so it fills its slot.
    Works on the alpha channel when present, else on near-background colour.
    Returns a PIL.Image (RGBA) cropped to the content bbox, or the input unchanged.
    """
    if not _HAS_PIL:
        return img
    try:
        pil = img if isinstance(img, Image.Image) else Image.fromarray(np.asarray(img))
        rgba = pil.convert("RGBA")
        arr = np.array(rgba)
        alpha = arr[:, :, 3]

        if alpha.min() < 250:  # real transparency present
            mask = alpha > 10
        else:  # opaque — detect near-bg-colour border
            rgb = arr[:, :, :3].astype(np.int32)
            corners = np.concatenate([rgb[0, :2].reshape(-1, 3), rgb[-1, -2:].reshape(-1, 3)])
            bg = np.median(corners, axis=0)
            mask = np.abs(rgb - bg).sum(2) > bg_tol

        ys, xs = np.where(mask)
        if len(xs) == 0:
            return rgba
        x1, y1 = max(0, xs.min() - pad), max(0, ys.min() - pad)
        x2, y2 = min(arr.shape[1], xs.max() + pad), min(arr.shape[0], ys.max() + pad)
        return rgba.crop((x1, y1, x2, y2))
    except Exception:
        return img


# ---------------------------------------------------------------------------
# 7. DOMINANT COLOURS  (KMeans — palette extraction)
# ---------------------------------------------------------------------------
def dominant_colors(img, k=5, sample=6000):
    """
    Extract the k dominant colours via KMeans, ignoring near-transparent and
    near-white background pixels. Returns list of (r, g, b) ordered by frequency,
    each paired with its proportion: [{'rgb': (r,g,b), 'ratio': 0.4}, ...].
    """
    try:
        from sklearn.cluster import KMeans
    except Exception:
        return []
    if not _HAS_PIL:
        return []
    try:
        pil = img if isinstance(img, Image.Image) else Image.fromarray(np.asarray(img))
        rgba = np.array(pil.convert("RGBA")).reshape(-1, 4)
        # Drop transparent + near-white (background) pixels.
        opaque = rgba[rgba[:, 3] > 128][:, :3]
        if len(opaque) == 0:
            opaque = rgba[:, :3]
        keep = opaque[np.abs(opaque.astype(int) - 255).sum(1) > 40]
        pts = keep if len(keep) > 50 else opaque
        if len(pts) > sample:
            idx = np.linspace(0, len(pts) - 1, sample).astype(int)
            pts = pts[idx]
        kk = int(min(k, max(1, len(np.unique(pts, axis=0)))))
        km = KMeans(n_clusters=kk, n_init=4, random_state=42).fit(pts)
        labels = km.labels_
        out = []
        for i, c in enumerate(km.cluster_centers_):
            ratio = float(np.count_nonzero(labels == i)) / len(labels)
            out.append({"rgb": tuple(int(v) for v in c), "ratio": round(ratio, 3)})
        return sorted(out, key=lambda d: -d["ratio"])
    except Exception:
        return []


# ---------------------------------------------------------------------------
# 8. PALETTE HARMONY  (HSV hue-relationship colour theory)
# ---------------------------------------------------------------------------
def _rgb_to_hue(rgb):
    r, g, b = [v / 255.0 for v in rgb[:3]]
    mx, mn = max(r, g, b), min(r, g, b)
    d = mx - mn
    if d == 0:
        return 0.0
    if mx == r:
        h = (60 * ((g - b) / d) + 360) % 360
    elif mx == g:
        h = (60 * ((b - r) / d) + 120) % 360
    else:
        h = (60 * ((r - g) / d) + 240) % 360
    return h


def palette_harmony(colors):
    """
    Classify the colour-theory relationship between the two most dominant hues and
    score harmony 0-100. `colors` is a list of (r,g,b) or dicts from dominant_colors.

    scheme ∈ {monochromatic, analogous, complementary, triadic, split, eclectic}
    """
    try:
        rgbs = [c["rgb"] if isinstance(c, dict) else c for c in colors][:4]
        if len(rgbs) < 2:
            return {"scheme": "monochromatic", "score": 70, "hue_delta": 0.0}
        hues = [_rgb_to_hue(c) for c in rgbs]
        delta = abs(hues[0] - hues[1])
        delta = min(delta, 360 - delta)  # circular distance

        if delta <= 15:
            scheme, score = "monochromatic", 78
        elif delta <= 45:
            scheme, score = "analogous", 92
        elif 150 <= delta <= 210:
            scheme, score = "complementary", 88
        elif 100 <= delta < 150:
            scheme, score = "triadic", 84
        elif 210 < delta <= 260:
            scheme, score = "split", 80
        else:
            scheme, score = "eclectic", 62
        return {"scheme": scheme, "score": score, "hue_delta": round(delta, 1)}
    except Exception:
        return {"scheme": "unknown", "score": 60, "hue_delta": 0.0}


# ---------------------------------------------------------------------------
# 9. WCAG CONTRAST  (accessibility — reused across pipeline)
# ---------------------------------------------------------------------------
def _srgb_lum(rgb):
    def lin(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = rgb[:3]
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def wcag_contrast_ratio(rgb1, rgb2):
    """WCAG 2.1 contrast ratio between two RGB colours (1.0 .. 21.0)."""
    l1, l2 = _srgb_lum(rgb1), _srgb_lum(rgb2)
    hi, lo = max(l1, l2), min(l1, l2)
    return round((hi + 0.05) / (lo + 0.05), 2)


def nearest_compliant_text_color(bg_rgb, candidates=None, target=4.5):
    """
    Pick the text colour with the best WCAG contrast against `bg_rgb`. Prefers
    Tesco blue, then black/white. Returns (rgb, contrast_ratio, meets_target).
    """
    if candidates is None:
        candidates = [(0, 83, 159), (0, 0, 0), (255, 255, 255), (245, 245, 250)]
    best = max(candidates, key=lambda c: wcag_contrast_ratio(bg_rgb, c))
    cr = wcag_contrast_ratio(bg_rgb, best)
    return best, cr, cr >= target


# ---------------------------------------------------------------------------
# 10. COLOUR-BLINDNESS SIMULATION  (LMS-space transforms)
# ---------------------------------------------------------------------------
# Machado et al. (2009) severity-1.0 sRGB simulation matrices.
_CB_MATRICES = {
    "protanopia": np.array(
        [
            [0.152286, 1.052583, -0.204868],
            [0.114503, 0.786281, 0.099216],
            [-0.003882, -0.048116, 1.051998],
        ]
    ),
    "deuteranopia": np.array(
        [
            [0.367322, 0.860646, -0.227968],
            [0.280085, 0.672501, 0.047413],
            [-0.011820, 0.042940, 0.968881],
        ]
    ),
    "tritanopia": np.array(
        [
            [1.255528, -0.076749, -0.178779],
            [-0.078411, 0.930809, 0.147602],
            [0.004733, 0.691367, 0.303900],
        ]
    ),
}


def simulate_colorblindness(img, mode="deuteranopia"):
    """
    Simulate how the creative looks to someone with the given colour-vision
    deficiency. Returns a PIL.Image (RGB). `mode` ∈ protanopia|deuteranopia|tritanopia.
    """
    if not _HAS_PIL:
        return img
    M = _CB_MATRICES.get(mode)
    if M is None:
        return img
    try:
        pil = img if isinstance(img, Image.Image) else Image.fromarray(np.asarray(img))
        arr = np.array(pil.convert("RGB")).astype(np.float32)
        out = arr @ M.T
        return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    except Exception:
        return img


# ---------------------------------------------------------------------------
# 11. FACE DETECTION  (Haar cascade — media-rights warning)
# ---------------------------------------------------------------------------
def detect_faces(img, scale_factor=1.2, min_neighbors=6, min_size=40):
    """
    Detect faces with the classical Haar cascade (frontal + profile). Returns
    dict {count, boxes:[(x,y,w,h)]}. Used to raise the media-rights warning.
    """
    gray = _to_gray(img)
    if gray is None or not _HAS_CV2:
        return {"count": 0, "boxes": []}
    try:
        import cv2.data

        boxes = []
        for name in ("haarcascade_frontalface_default.xml", "haarcascade_profileface.xml"):
            path = cv2.data.haarcascades + name
            cascade = cv2.CascadeClassifier(path)
            if cascade.empty():
                continue
            found = cascade.detectMultiScale(
                gray,
                scaleFactor=scale_factor,
                minNeighbors=min_neighbors,
                minSize=(int(min_size), int(min_size)),
            )
            for x, y, w, h in found:
                boxes.append((int(x), int(y), int(w), int(h)))
        # Simple de-dup of overlapping detections between cascades.
        deduped = []
        for b in boxes:
            if not any(_iou(b, d) > 0.5 for d in deduped):
                deduped.append(b)
        return {"count": len(deduped), "boxes": deduped}
    except Exception:
        return {"count": 0, "boxes": []}


def _iou(a, b):
    ax1, ay1, aw, ah = a
    bx1, by1, bw, bh = b
    ax2, ay2, bx2, by2 = ax1 + aw, ay1 + ah, bx1 + bw, by1 + bh
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0, ix2 - ix1), max(0, iy2 - iy1)
    inter = iw * ih
    union = aw * ah + bw * bh - inter
    return inter / union if union else 0.0
