"""
classify_packshot.py - CNN product classifier (alcohol / beverage / food / personal_care).

A ResNet-18 fine-tuned on the creo_dataset (see notebooks/creo_classifier_training.ipynb).
If the trained weights are missing we fall back to ImageNet ResNet-18 and map its
1000 classes onto our four categories with keyword rules. PyTorch is imported
lazily so the rest of the backend never depends on it.
"""

from __future__ import annotations

import logging
import os
from importlib.util import find_spec

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

CATEGORIES = ["alcohol", "beverage", "food", "personal_care"]
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MODEL_PATH = os.path.join(BASE_DIR, "packshot_classifier.pth")

_ALCOHOL_KWS = [
    "beer",
    "wine",
    "whiskey",
    "whisky",
    "spirit",
    "champagne",
    "prosecco",
    "ale",
    "cider",
    "lager",
    "gin",
    "vodka",
    "liqueur",
    "absinthe",
    "goblet",
    "wineglass",
    "decanter",
]
_BEVERAGE_KWS = [
    "pop bottle",
    "soda bottle",
    "water bottle",
    "juice",
    "milk",
    "tea",
    "coffee",
    "espresso",
    "mug",
    "cup",
    "teapot",
    "beaker",
    "pitcher",
    "water jug",
]
_PERSONAL_CARE_KWS = [
    "soap",
    "shampoo",
    "lotion",
    "perfume",
    "cream",
    "gel",
    "toothpaste",
    "toothbrush",
    "makeup",
    "lipstick",
    "deodorant",
    "hairspray",
    "razor",
    "sunscreen",
]
_FOOD_KWS = [
    "banana",
    "apple",
    "orange",
    "cereal",
    "cookie",
    "pizza",
    "pretzel",
    "hotdog",
    "bagel",
    "meat",
    "fruit",
    "vegetable",
    "bread",
    "chocolate",
    "candy",
    "ice cream",
    "cake",
    "pie",
    "doughnut",
    "bun",
    "sandwich",
    "pasta",
    "noodle",
    "sauce",
    "soup",
    "cheese",
    "strawberry",
    "pineapple",
    "lemon",
    "fig",
    "grape",
    "peach",
    "pomegranate",
    "guacamole",
    "plate",
    "dish",
]


def classifier_available() -> bool:
    return find_spec("torch") is not None and find_spec("torchvision") is not None


def map_imagenet_to_creo(label: str) -> str:
    """Map an ImageNet class label onto a CREO category (or 'other')."""
    label_lower = label.lower()
    if any(kw in label_lower for kw in _ALCOHOL_KWS):
        return "alcohol"
    if any(kw in label_lower for kw in _BEVERAGE_KWS):
        return "beverage"
    if any(kw in label_lower for kw in _PERSONAL_CARE_KWS):
        return "personal_care"
    if any(kw in label_lower for kw in _FOOD_KWS):
        return "food"
    return "other"


_model = None


def load_model(model_path: str | None = None):
    """Load (and cache) the classifier. Custom weights first, ImageNet fallback second."""
    global _model
    if _model is not None:
        return _model

    import torch
    import torch.nn as nn
    from torchvision import models
    from torchvision.models import ResNet18_Weights

    model_path = model_path or DEFAULT_MODEL_PATH
    if os.path.exists(model_path):
        try:
            model = models.resnet18(weights=None)
            model.fc = nn.Linear(512, len(CATEGORIES))
            # weights_only=True refuses pickled code: only tensors are deserialised.
            state = torch.load(model_path, map_location="cpu", weights_only=True)
            model.load_state_dict(state)
            model.custom_trained = True
            logger.info("Loaded fine-tuned packshot classifier from %s", model_path)
            _model = model
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Could not load custom classifier weights (%s); using ImageNet fallback.", exc
            )

    if _model is None:
        model = models.resnet18(weights=ResNet18_Weights.DEFAULT)
        model.custom_trained = False
        _model = model
        logger.info("Using ImageNet ResNet-18 with keyword mapping as classifier fallback.")

    _model.eval()
    return _model


def _to_pil(image_obj) -> Image.Image:
    if isinstance(image_obj, str):
        return Image.open(image_obj).convert("RGB")
    if isinstance(image_obj, np.ndarray):
        import cv2

        if image_obj.ndim == 3 and image_obj.shape[2] == 3:
            return Image.fromarray(cv2.cvtColor(image_obj, cv2.COLOR_BGR2RGB)).convert("RGB")
        return Image.fromarray(image_obj).convert("RGB")
    if hasattr(image_obj, "convert"):
        return image_obj.convert("RGB")
    return Image.open(image_obj).convert("RGB")


def classify_packshot_image(image_obj, model_path: str | None = None) -> dict:
    """
    Classify a packshot (path, PIL image, numpy BGR array or file-like).
    Returns {"category", "confidence", "requires_drinkaware", "all_scores"}.
    """
    import torch
    from torchvision import transforms
    from torchvision.models import ResNet18_Weights

    model = load_model(model_path)
    prepare = transforms.Compose(
        [
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ]
    )
    tensor = prepare(_to_pil(image_obj)).unsqueeze(0)

    with torch.no_grad():
        probabilities = torch.softmax(model(tensor), dim=1)[0]

        if getattr(model, "custom_trained", False):
            idx = int(torch.argmax(probabilities).item())
            category = CATEGORIES[idx]
            confidence = probabilities[idx].item() * 100
            all_scores = {
                cat: round(probabilities[i].item() * 100, 1) for i, cat in enumerate(CATEGORIES)
            }
        else:
            labels = ResNet18_Weights.DEFAULT.meta["categories"]
            bucket = {cat: 0.0 for cat in CATEGORIES + ["other"]}
            for i, prob in enumerate(probabilities):
                bucket[map_imagenet_to_creo(labels[i])] += prob.item()
            total = sum(bucket.values()) or 1.0
            bucket = {k: v / total for k, v in bucket.items()}
            category = max(bucket, key=bucket.get)
            confidence = bucket[category] * 100
            all_scores = {cat: round(bucket[cat] * 100, 1) for cat in CATEGORIES}

    return {
        "category": category,
        "confidence": round(confidence, 1),
        "requires_drinkaware": category == "alcohol",
        "all_scores": all_scores,
    }
