import os
import cv2
import torch
import torch.nn as nn
from torchvision import transforms, models
from torchvision.models import ResNet18_Weights
from PIL import Image
import numpy as np

CATEGORIES = ['alcohol', 'beverage', 'food', 'personal_care']

# Keyword-based mapping for ImageNet categories to broad categories
def map_imagenet_to_creo(label):
    label_lower = label.lower()
    
    # 1. Alcohol
    alcohol_kws = ["beer", "wine", "whiskey", "whisky", "spirit", "champagne", 
                   "prosecco", "ale", "cider", "lager", "gin", "vodka", "liqueur", 
                   "absinthe", "goblet", "wineglass", "decanter"]
    if any(kw in label_lower for kw in alcohol_kws):
        return "alcohol"
        
    # 2. Beverage (non-alcohol)
    beverage_kws = ["pop bottle", "soda bottle", "water bottle", "juice", "milk", 
                    "tea", "coffee", "espresso", "mug", "cup", "teapot", "beaker",
                    "pitcher", "water jug"]
    if any(kw in label_lower for kw in beverage_kws):
        return "beverage"
        
    # 3. Personal Care
    personal_care_kws = ["soap", "shampoo", "lotion", "perfume", "cream", "gel", 
                         "toothpaste", "toothbrush", "makeup", "lipstick", 
                         "deodorant", "hairspray", "razor", "sunscreen"]
    if any(kw in label_lower for kw in personal_care_kws):
        return "personal_care"
        
    # 4. Food
    food_kws = ["banana", "apple", "orange", "cereal", "cookie", "pizza", "pretzel", 
                "hotdog", "bagel", "meat", "fruit", "vegetable", "bread", "chocolate", 
                "candy", "ice cream", "cake", "pie", "doughnut", "bun", "sandwich", 
                "pasta", "noodle", "sauce", "soup", "cheese", "strawberry", "pineapple",
                "lemon", "fig", "grape", "peach", "pomegranate", "guacamole", "plate", "dish"]
    if any(kw in label_lower for kw in food_kws):
        return "food"
        
    # Default fallback
    return "other"

_model = None

def load_model(model_path=None):
    global _model
    if _model is not None:
        return _model
        
    if model_path is None:
        # Default path
        base_dir = os.path.dirname(os.path.abspath(__file__))
        model_path = os.path.join(base_dir, 'packshot_classifier.pth')
        
    if os.path.exists(model_path):
        print(f"Loading custom trained model from {model_path}...")
        try:
            # We initialize ResNet18 without pre-trained weights for loading custom state dict
            _model = models.resnet18(weights=None)
            _model.fc = nn.Linear(512, len(CATEGORIES))
            _model.load_state_dict(torch.load(model_path, map_location=torch.device('cpu')))
            _model.custom_trained = True
            print("Successfully loaded custom state dict!")
        except Exception as e:
            print(f"Failed to load custom model weights: {e}. Falling back to default ImageNet...")
            _model = None
            
    if _model is None:
        print("Using pre-trained ImageNet ResNet18 model...")
        _model = models.resnet18(weights=ResNet18_Weights.DEFAULT)
        _model.custom_trained = False
        
    _model.eval()
    return _model

def classify_packshot_image(image_obj, model_path=None):
    """
    Classifies a packshot image into one of our 5 target classes.
    image_obj can be a filepath, PIL Image, or numpy array.
    """
    model = load_model(model_path)
    
    # Image preprocessing
    prepare = transforms.Compose([
        transforms.Resize((224, 224)),
        transforms.ToTensor(),
        transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
    ])
    
    # Standardize image formats to PIL Image
    if isinstance(image_obj, str):
        img = Image.open(image_obj).convert('RGB')
    elif isinstance(image_obj, np.ndarray):
        img = Image.fromarray(cv2.cvtColor(image_obj, cv2.COLOR_BGR2RGB) if len(image_obj.shape) == 3 and image_obj.shape[2] == 3 else image_obj).convert('RGB')
    elif hasattr(image_obj, 'resize'):
        img = image_obj.convert('RGB')
    else:
        # File-like object (bytes)
        img = Image.open(image_obj).convert('RGB')
        
    tensor = prepare(img).unsqueeze(0)
    
    with torch.no_grad():
        output = model(tensor)
        probabilities = torch.softmax(output, dim=1)[0]
        
        if getattr(model, 'custom_trained', False):
            # Custom 5-class classifier outputs
            predicted_index = torch.argmax(probabilities).item()
            predicted_category = CATEGORIES[predicted_index]
            confidence = probabilities[predicted_index].item() * 100
            
            all_scores = {
                cat: round(probabilities[i].item() * 100, 1)
                for i, cat in enumerate(CATEGORIES)
            }
        else:
            # Pretrained ImageNet outputs: map 1000 classes to 5 target classes
            weights = ResNet18_Weights.DEFAULT
            imagenet_categories = weights.meta["categories"]
            
            category_probs = {cat: 0.0 for cat in CATEGORIES + ['other']}
            for i, prob in enumerate(probabilities):
                label = imagenet_categories[i]
                target_cat = map_imagenet_to_creo(label)
                category_probs[target_cat] += prob.item()
                
            # Normalize the mapped probabilities
            total_prob = sum(category_probs.values())
            if total_prob > 0:
                for k in category_probs:
                    category_probs[k] /= total_prob
                    
            best_cat = max(category_probs, key=category_probs.get)
            confidence = category_probs[best_cat] * 100
            
            # Map 'other' to our display outputs or return it. Let's return only the top 5
            all_scores = {
                cat: round(category_probs[cat] * 100, 1)
                for cat in CATEGORIES
            }
            predicted_category = best_cat
            
    return {
        "category": predicted_category,
        "confidence": round(confidence, 1),
        "requires_drinkaware": predicted_category == "alcohol",
        "all_scores": all_scores
    }
