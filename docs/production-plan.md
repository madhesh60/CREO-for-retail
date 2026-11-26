Good. You want the full real plan — Stable Diffusion, fine-tuned, generating backgrounds that automatically respect Tesco's rules, validated by your CV layer, regenerating if it fails. Let me give you the complete thing end to end.

---

## The full system in one picture

```
Product image uploaded
        ↓
CV Mood Engine analyses product (your existing code)
        ↓
Mood + Category → builds a Stable Diffusion prompt
        ↓
Fine-tuned Stable Diffusion generates background
        ↓
CV Rule Validator checks the generated background
        ↓
   PASS? ──No──→ Regenerate with adjusted prompt (loop, max 3 tries)
        ↓ Yes
Compose final banner (background + packshot + text + value tile)
        ↓
Final compliance check (your existing 6 CV additions)
        ↓
Export
```

This is the real architecture. Generation and validation are two separate steps, and validation can force regeneration. That is exactly what makes this "rules-aware generative AI" and not just generation.

---

## Part 1 — Why fine-tune at all, and what you're actually fine-tuning

Stable Diffusion already knows how to draw backgrounds, gradients, textures, scenes — it was trained on billions of images. What it does NOT know is your specific constraint: **never draw text, never draw people, never draw logos, always leave the image safe for overlay.**

Fine-tuning here is not about teaching it new objects. It's about teaching it your **house style** — clean, empty, mood-driven backgrounds that are always safe to put a product and text on top of.

You do this using **LoRA** (Low-Rank Adaptation). Instead of touching all 900 million parameters of Stable Diffusion, you train a tiny adapter (a few million parameters) that sits on top. This is realistic to train in a few hours on a free Colab GPU.

---

## Part 2 — Building your fine-tuning dataset

You need 30-50 example background images that represent the style you want. Since you already have a colour mood engine, generate these examples programmatically — you don't need to manually design 50 backgrounds.

```python
# Step 1: Use your existing gradient generator to create training examples
# These become the "ground truth" style Stable Diffusion learns to imitate

import os
from PIL import Image

def create_training_dataset(output_dir='training_backgrounds'):
    os.makedirs(output_dir, exist_ok=True)
    
    moods = ['warm', 'fresh', 'natural', 'cool', 'premium', 'bold', 'minimal']
    
    captions = []
    
    for mood in moods:
        style = MOOD_STYLES[mood]
        
        # generate 5-7 variations per mood using your gradient function
        for i in range(7):
            # vary the bottom colour slightly each time for diversity
            import random
            variation = tuple(
                max(0, min(255, c + random.randint(-20, 20)))
                for c in style['bg_mix']
            )
            
            bg = generate_gradient_background(
                1024, 1024,
                colour_bottom=variation,
                colour_top=style['bg_mix']
            )
            
            filename = f"{output_dir}/{mood}_{i}.png"
            bg.save(filename)
            
            # the caption teaches Stable Diffusion what to call this style
            caption = f"a {mood} abstract gradient background, soft, minimal, professional product advertisement backdrop, empty space, no text, no people, no logos"
            captions.append((filename, caption))
    
    # save captions file — this is what LoRA training reads
    with open(f"{output_dir}/captions.txt", 'w') as f:
        for filename, caption in captions:
            f.write(f"{filename}|{caption}\n")
    
    print(f"Created {len(captions)} training images across {len(moods)} moods")
    return captions
```

Run this once. It builds your entire training set automatically using code you already have. No manual photo collection needed.

---

## Part 3 — Fine-tuning with LoRA in Colab

```python
# Install required libraries
!pip install diffusers transformers accelerate peft bitsandbytes -q

import torch
from diffusers import StableDiffusionPipeline, DDPMScheduler
from peft import LoraConfig, get_peft_model
from PIL import Image
import os

# Load base Stable Diffusion model
model_id = "runwayml/stable-diffusion-v1-5"
pipe = StableDiffusionPipeline.from_pretrained(
    model_id,
    torch_dtype=torch.float16
).to("cuda")

# Configure LoRA — this defines HOW MUCH of the model we adapt
# r=4 means a very small, efficient adapter — enough for style learning
lora_config = LoraConfig(
    r=4,
    lora_alpha=4,
    target_modules=["to_q", "to_k", "to_v"],  # the attention layers we adapt
    lora_dropout=0.1
)

# Apply LoRA to the UNet (the part of Stable Diffusion that does the actual drawing)
pipe.unet = get_peft_model(pipe.unet, lora_config)

print("LoRA adapter attached. Trainable parameters:")
pipe.unet.print_trainable_parameters()
# This will show something like "trainable params: 800,000 || all params: 860,000,000"
# You are only training 0.1% of the model — this is why it's fast
```

```python
# Training loop — simplified but functional
from torch.utils.data import Dataset, DataLoader
import torchvision.transforms as transforms

class BackgroundDataset(Dataset):
    def __init__(self, captions_file):
        self.data = []
        with open(captions_file, 'r') as f:
            for line in f:
                filename, caption = line.strip().split('|')
                self.data.append((filename, caption))
        
        self.transform = transforms.Compose([
            transforms.Resize((512, 512)),
            transforms.ToTensor(),
            transforms.Normalize([0.5], [0.5])
        ])
    
    def __len__(self):
        return len(self.data)
    
    def __getitem__(self, idx):
        filename, caption = self.data[idx]
        img = Image.open(filename).convert('RGB')
        img_tensor = self.transform(img)
        return img_tensor, caption

dataset = BackgroundDataset('training_backgrounds/captions.txt')
dataloader = DataLoader(dataset, batch_size=4, shuffle=True)

optimizer = torch.optim.AdamW(pipe.unet.parameters(), lr=1e-4)

num_epochs = 15

for epoch in range(num_epochs):
    total_loss = 0
    for images, captions in dataloader:
        images = images.to("cuda", dtype=torch.float16)
        
        # encode the text captions
        text_inputs = pipe.tokenizer(
            captions, padding="max_length", truncation=True,
            max_length=77, return_tensors="pt"
        ).to("cuda")
        text_embeddings = pipe.text_encoder(text_inputs.input_ids)[0]
        
        # encode images into latent space
        latents = pipe.vae.encode(images).latent_dist.sample() * 0.18215
        
        # add noise — this is the core diffusion training trick
        noise = torch.randn_like(latents)
        timesteps = torch.randint(0, 1000, (latents.shape[0],), device="cuda")
        noisy_latents = pipe.scheduler.add_noise(latents, noise, timesteps)
        
        # predict the noise that was added
        noise_pred = pipe.unet(noisy_latents, timesteps, text_embeddings).sample
        
        # loss = how wrong the noise prediction was
        loss = torch.nn.functional.mse_loss(noise_pred, noise)
        
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        
        total_loss += loss.item()
    
    print(f"Epoch {epoch+1}/{num_epochs} — Loss: {total_loss/len(dataloader):.4f}")

# Save your trained LoRA adapter
pipe.unet.save_pretrained("/content/drive/MyDrive/tesco_background_lora")
print("LoRA adapter saved")
```

This trains in roughly 30-60 minutes on a free Colab T4 GPU with your small dataset. You now have a Stable Diffusion model that has learned your house style.

---

## Part 4 — Generating backgrounds with rules baked into the prompt

This is where your CV mood engine and your Tesco rules PDF connect directly to generation.

```python
def build_generation_prompt(mood, category, is_alcohol):
    base_prompt = f"a {mood} abstract gradient background, soft, minimal, professional retail advertisement backdrop"
    
    # negative prompt — things we tell the model NEVER to draw
    # this directly encodes your compliance rules into the generation itself
    negative_prompt = (
        "text, words, letters, logos, watermark, people, faces, hands, "
        "price tags, numbers, claims, asterisk, competition graphics, "
        "cluttered, busy, low quality, blurry"
    )
    
    return base_prompt, negative_prompt


def generate_compliant_background(pipe, mood, category, is_alcohol, width=1024, height=1024):
    prompt, negative_prompt = build_generation_prompt(mood, category, is_alcohol)
    
    image = pipe(
        prompt=prompt,
        negative_prompt=negative_prompt,
        height=height,
        width=width,
        num_inference_steps=30,
        guidance_scale=7.5
    ).images[0]
    
    return image
```

The negative prompt is your rules document translated into generation constraints. "No text, no logos, no people, no claims" comes directly from Appendix B of your PDF — Tesco's hard fail rules. You are encoding compliance at the generation level, not just checking it afterward.

---

## Part 5 — The validation and regeneration loop

This is the most important part for your hackathon pitch. Generation alone is not safe. You need a CV layer that checks the output and forces regeneration if it fails.

```python
import cv2
import numpy as np

def validate_generated_background(pil_image):
    """
    Runs your existing CV checks on the generated background
    before it's allowed into the final banner
    """
    img = np.array(pil_image.convert('RGB'))
    img_bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    
    issues = []
    
    # Check 1 — detect if any text-like regions exist
    # text usually creates strong horizontal edge clusters
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 50, 150)
    
    # text regions have unusually high edge density in small areas
    edge_density = np.sum(edges > 0) / edges.size
    if edge_density > 0.08:
        issues.append("Possible text or complex graphics detected in background")
    
    # Check 2 — detect faces (reuse your existing face detector from Addition logic)
    face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    faces = face_cascade.detectMultiScale(gray, 1.1, 4)
    if len(faces) > 0:
        issues.append("Person/face detected in generated background — not allowed")
    
    # Check 3 — check colour isn't too saturated/busy (should be clean and soft)
    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    avg_saturation = hsv[:, :, 1].mean()
    if avg_saturation > 180:
        issues.append("Background too visually busy/saturated for safe text overlay")
    
    # Check 4 — verify centre area has enough flat space for text/packshot
    h, w = gray.shape
    centre_region = gray[int(h*0.1):int(h*0.4), int(w*0.05):int(w*0.95)]
    centre_std = centre_region.std()
    if centre_std > 45:
        issues.append("Too much visual noise in headline area — text won't be readable")
    
    is_valid = len(issues) == 0
    return is_valid, issues


def generate_with_validation(pipe, mood, category, is_alcohol, max_attempts=3):
    for attempt in range(max_attempts):
        print(f"Generation attempt {attempt + 1}/{max_attempts}")
        
        background = generate_compliant_background(pipe, mood, category, is_alcohol)
        is_valid, issues = validate_generated_background(background)
        
        if is_valid:
            print("Background passed validation")
            return background, attempt + 1
        else:
            print(f"Failed validation: {issues}")
            print("Regenerating with adjusted seed...")
    
    print("Max attempts reached — falling back to safe CV-generated gradient")
    # fallback to your deterministic gradient generator (Unique Thing 2 from before)
    # this guarantees the demo never breaks even if diffusion keeps failing
    return generate_gradient_background(1024, 1024, (200,200,200), (240,240,240)), max_attempts
```

This regeneration loop is the heart of what you described. If the generated image fails your CV rule checks, it tries again. If it fails three times, it falls back to your guaranteed-safe deterministic gradient — so your demo never crashes or produces a broken banner live in front of judges.

---

## Part 6 — Full pipeline connecting everything

```python
def full_creative_pipeline(packshot_path, format_name, headline, subhead, tile_type=None):
    # Step 1 — CV analysis of the product (your existing code)
    palette = extract_colour_palette(packshot_path)
    mood = map_colour_to_mood(palette[0])
    shape, _ = analyse_product_shape(packshot_path)
    category, is_alcohol = classify_packshot_category(packshot_path)  # your CNN classifier
    
    print(f"Mood: {mood} | Shape: {shape} | Category: {category}")
    
    # Step 2 — Generative AI background, validated and regenerated if needed
    background, attempts_used = generate_with_validation(
        pipe, mood, category, is_alcohol
    )
    print(f"Background finalised after {attempts_used} attempt(s)")
    
    # Step 3 — Pick text colour for contrast (your existing CV function)
    bg_array = np.array(background)
    avg_bg_colour = tuple(bg_array.reshape(-1, 3).mean(axis=0).astype(int))
    text_colour, contrast = pick_best_text_colour(avg_bg_colour, mood)
    
    # Step 4 — Compose the full banner (your existing layout composer)
    banner = compose_final_banner(
        background=background,
        packshot_path=packshot_path,
        headline=headline,
        subhead=subhead,
        text_colour=text_colour,
        shape=shape,
        format_name=format_name,
        tile_type=tile_type,
        is_alcohol=is_alcohol
    )
    
    # Step 5 — Final full compliance check (your 6 existing CV additions)
    final_check = run_full_compliance_check(banner, format_name)
    
    return banner, final_check
```

---

## How this maps directly to the hackathon brief

Going back to the brief you uploaded, here is exactly which requirement each part satisfies:

"**Leveraging Generative AI**" → Your fine-tuned Stable Diffusion model, genuinely generating new images, not templating.

"**Creatives must comply with detailed retailer guidelines**" → Your negative prompting plus validation/regeneration loop. Compliance is built into generation, not just checked after.

"**Suggest similar visually appealing creatives**" → Run the pipeline 3 times with different seeds, present 3 generated options.

"**Include intelligent guideline validation checks**" (stretch goal) → Your `validate_generated_background` function is exactly this, done with real CV, not just a rule list.

"**Scalable approach for multi-format, multi-channel creative generation**" → Same pipeline, different `format_name`, generates Facebook, Instagram post, Instagram story automatically.

---

## Your honest pitch line for judges

"We fine-tuned Stable Diffusion using LoRA to generate retail-safe backgrounds. Computer vision extracts the product's colour mood and shape directly from pixels to drive the generation prompt. Every generated image passes through a CV-based compliance validator before being used — if it fails Tesco's hard rules, the system automatically regenerates, with a guaranteed-safe fallback so the pipeline never breaks."

That sentence is technically accurate, defensible if a judge asks you to explain any part of it, and directly answers what the hackathon explicitly wants.

---

## What to actually do this week, in order

**Day 1-2:** Run Part 2, build your training dataset using your existing gradient code.

**Day 3:** Run Part 3 in Colab, fine-tune the LoRA adapter. Save it to Drive.

**Day 4:** Build Part 4 and Part 5 — generation with negative prompts, then the validation loop.

**Day 5:** Connect everything in Part 6, test the full pipeline on your Heineken bottle and 2-3 other products.

Start with Day 1 today. Come back once your training dataset is generated and I'll walk you through running the Colab fine-tuning step by step.