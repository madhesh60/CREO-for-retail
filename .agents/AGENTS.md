# CREO — AI Retail Creative Studio

> **Peak Production Agent Guide** — Every rule, architecture detail, and convention an AI agent
> needs to understand and work on this codebase at production quality.

---

## 1. Project Identity

**CREO** is an AI-powered automated design system for generating localized, brand-compliant
retail marketing assets at enterprise scale. It is built for the Tesco Retail Media ecosystem.

- **Domain**: Retail media creative generation (display ads, social assets, POS materials)
- **Primary Client**: Tesco retail media advertisers (brands selling through Tesco)
- **Core Differentiator**: "Compliance-First Architecture" — brand guidelines, legal requirements,
  and layout safety zones are enforced *before* any content is created, not after.
- **Repository**: `https://github.com/madhesh60/CREO-for-retail`

---

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        FRONTEND (React + Vite)                  │
│  App.jsx → Chat.jsx (Workspace) | AIGen.jsx | Docs.jsx | Cloud │
│  AuthContext.jsx  |  api.js  |  styles.js  |  Login/Register    │
└───────────────────────────┬─────────────────────────────────────┘
                            │  REST API (JSON + FormData)
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                     BACKEND (FastAPI + Python)                   │
│                                                                  │
│  main.py  ─────────────────────────────  API Gateway             │
│    ├── /generate-images                  Primary endpoint        │
│    ├── /generate-variations              3-seed variation gen    │
│    ├── /ai-generate                      SD background preview   │
│    ├── /extract                          Spec extraction         │
│    ├── /register, /login, /users/me      Auth (JWT + MongoDB)    │
│    ├── /colors                           User palette storage    │
│    └── /cloud-images                     Cloud gallery retrieval │
│                                                                  │
│  generate_creatives.py ─────────────────  Pipeline Orchestrator  │
│    Step 0: validate_spec()               Structural checks       │
│    Step 1: validate_text_content()       Banned word scanning    │
│    Step 2: validate_image_content()      Face + CNN classifer    │
│    Step 3: analyse_product_mood()        Colour mood extraction  │
│    Step 4: Background generation         SD → gradient fallback  │
│    Step 5: compose_creative()            Physics-based layout    │
│    Step 6: Post-CV checks                Safe zones, contrast    │
│    Step 7: export_image()                PNG + JPEG ≤ 500KB      │
│                                                                  │
│  CORE MODULES                                                    │
│  ├── validator.py            Compliance validation engine        │
│  ├── compliance_rules.py     All Tesco rules as Python dicts     │
│  ├── composer.py             Layout composition + geometry       │
│  ├── mood_engine.py          KMeans colour extraction → mood     │
│  ├── gradient_generator.py   Deterministic gradient backgrounds  │
│  ├── ai_background_generator.py  Stable Diffusion integration   │
│  ├── classify_packshot.py    CNN product classifier (4-class)    │
│  ├── background_removal.py   rembg-based bg removal             │
│  ├── exporter.py             Base64 export with JPEG quality opt │
│  ├── formats.py              Output format dimensions            │
│  ├── auth.py                 JWT token creation + verification   │
│  ├── models.py               Pydantic models for auth           │
│  └── database.py             MongoDB connection                  │
│                                                                  │
│  ASSETS                                                          │
│  ├── packshot_classifier.pth   Trained PyTorch CNN model (44MB) │
│  └── assets/fonts/             Auto-downloaded Montserrat fonts  │
│                                                                  │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────┐
│                     INFRASTRUCTURE                               │
│  docker-compose.yml  →  backend + frontend + mongo containers    │
│  k8s/                →  Kubernetes manifests (backend, frontend, │
│                          mongo, secrets)                          │
│  vercel.json         →  Serverless deployment config             │
│  .github/workflows/  →  CI/CD, docker build, code quality,      │
│                          notifications                           │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. Tech Stack

| Layer | Technology | Version / Notes |
|---|---|---|
| **Frontend** | React + Vite | JSX components, JS-in-JS styling via `styles.js` |
| **Backend** | Python + FastAPI | Uvicorn server, async endpoints |
| **Image Processing** | Pillow, OpenCV, NumPy | Core rendering + CV validation |
| **ML / AI** | PyTorch, scikit-learn | CNN classifier, KMeans clustering |
| **Generative AI** | Stable Diffusion v1.5 (diffusers) | Optional — graceful fallback if unavailable |
| **Database** | MongoDB (motor async) | User auth, colour palettes, cloud gallery |
| **Auth** | JWT (python-jose) + bcrypt | Bearer token authentication |
| **Deployment** | Docker Compose, Kubernetes, Vercel | Multi-environment support |
| **CI/CD** | GitHub Actions | 5 workflow files in `.github/workflows/` |

---

## 4. Development Setup

### Backend
```bash
cd backend
pip install -r req.txt
python -m uvicorn main:app --reload     # http://localhost:8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev                             # http://localhost:5173
```

### Docker (Full Stack)
```bash
docker-compose up --build               # Frontend :3000, Backend :8000, Mongo :27017
```

### Environment Variables
Copy `.env.example` and configure:
- `MONGODB_URL` — MongoDB connection string (default: `mongodb://mongo:27017/retail_db`)
- `SECRET_KEY` — JWT signing secret

---

## 5. Output Formats

The system generates creatives in these dimensions (defined in `backend/formats.py`):

| Format Key | Dimensions | Use Case |
|---|---|---|
| `facebook_feed` | 1080 × 1080 | Facebook / Instagram square feed |
| `instagram_post` | 1200 × 628 | Instagram landscape post |
| `instagram_story` | 1290 × 1920 | Instagram/Facebook Stories (9:16) |

Each format exports in **both PNG and JPEG** (≤ 500KB), base64-encoded.

---

## 6. Compliance Engine — CRITICAL RULES

> **This is the most important section.** Every change to this codebase must preserve
> compliance integrity. Violating these rules means the banner is rejected.

### 6.1 Hard Fail Rules (Auto-Reject)

All hard fails are defined in `backend/compliance_rules.py` with error codes in `ERROR_CODES`.

#### Copy Rules (Text Validation)
- **Forbidden terms** — No competitions (`win`, `prize`, `enter`), no sustainability claims
  (`green`, `eco`, `sustainable`), no charity mentions, no financial claims (`money back`,
  `guarantee`), no T&Cs (`terms`, `conditions`, `t&cs`), no claims (`voted`, `rated`, `best`),
  no bad Tesco tags (`exclusive at tesco`)
- **Price callouts** — No currency symbols, percentages, `save`, `deal`, `offer`, `sale`,
  `discount`, `free`, `special`, `limited time` in headline/subhead
- **Asterisks** — Absolutely forbidden in any text field
- **Tesco Tags** — Only these exact strings are allowed:
  - `"Only at Tesco"`
  - `"Available at Tesco"`
  - `"Selected stores. While stocks last."`
- **Clubcard mandatory text** — When Clubcard tile is active:
  `"Available in selected stores. Clubcard/app required. Ends DD/MM"`

#### Structure Rules
- **Headline** is mandatory — cannot be empty
- **Subhead** is mandatory — cannot be empty
- **Value Tile types** — Only `New`, `White Value Tile`, `Clubcard Value Tile`
- **New tile** — Locked, no custom text allowed
- **White Value Tile** — Must contain a numeric price
- **Clubcard** — No CTA allowed, date format must be DD/MM, price is required

#### Design Rules (Post-Composition CV Checks)
- **Safe Zones (9:16 only)** — Top 200px and bottom 250px must be completely empty
  (checked via edge detection + colour deviation in `check_safe_zones()`)
- **Value Tile Overlap** — Template matching verifies tile position and checks no overlap
  with packshot or logo (match confidence ≥ 0.70)
- **Text Contrast** — WCAG AA 4.5:1 ratio enforced via percentile-based luminance analysis
- **Logo Placement** — Multi-scale template matching verifies logo found at expected position
  (match confidence ≥ 0.70, position tolerance ±15px)
- **Packshot Quality** — Must cover ≥ 10% of image area, center within middle 60% horizontally

#### Alcohol Rules
- CNN classifier triggers `requires_drinkaware` flag
- Drinkaware lockup is mandatory — black or white only, minimum 20px height (12px for SAYS)
- Must have sufficient contrast against background

#### Media Rules
- Face detection via OpenCV Haar cascade (`scaleFactor=1.2`, `minNeighbors=10`, `minSize=40×40`)
- People detection is a **warning** (requires user confirmation), not a hard fail

### 6.2 Error Codes

| Code | Meaning |
|---|---|
| `E001` | Alcohol — Missing/invalid Drinkaware lockup |
| `E002` | Forbidden term detected in copy |
| `E003` | Mandatory structure missing (headline, subhead, date, price) |
| `E004` | Value tile constraint violation |
| `E005` | LEP template rules violated |
| `E006` | Safe zone violation (content in exclusion zone) |
| `E007` | Accessibility — Font size too small |
| `E008` | Accessibility — Contrast ratio < 4.5:1 |
| `E009` | Invalid Tesco tag text |
| `E010` | Missing mandatory Tesco tag |
| `E011` | Packshot too far from CTA |
| `E012` | CTA not allowed for this template |
| `E013` | Packshot too small (< 10% coverage) |
| `E014` | Value tile overlaps other elements |
| `W001` | People detected (warning, needs confirmation) |
| `W002` | Packshot off-center (warning) |

### 6.3 LEP (Low Everyday Price) Mode
When `spec.template == "LEP"`:
- Background MUST be white (`#FFFFFF`)
- Font colour: `#00539F` (Tesco blue)
- Required tag: `"Selected stores. While stocks last."`
- Left-aligned layout
- No branded content

---

## 7. Pipeline Flow — The Generation Path

```
User uploads packshot + logo + fills spec form
        ↓
[Step 0] validate_spec()
        ↓ fail → return errors immediately
[Step 1] validate_text_content()
        ↓ forbidden term → Hard Fail, block generation
[Step 2] validate_image_content() for each product
        ↓ face detected → requires_confirmation (W001)
        ↓ alcohol detected → requires_compliance (E001)
        ↓ packshot too small → Hard Fail (E013)
[Step 3] analyse_product_mood()
        ↓ returns mood (warm|fresh|cool|premium|natural|bold|minimal)
        ↓ stores palette + mood in validation response
[Step 4] Per-format loop: generate background
        ↓ Priority: user hex colour > SD AI background > gradient fallback
[Step 5] compose_creative() — physics-based layout solver
        ↓ returns (canvas, layout_meta with bounding boxes)
[Step 6] Post-composition CV checks:
        ├── check_safe_zones()
        ├── check_value_tile_overlap()
        ├── check_text_contrast()
        └── check_logo_placement()
[Step 7] export_image() in PNG + JPEG (≤ 500KB)
        ↓
Return outputs + validation dict to frontend
```

---

## 8. Colour Mood Engine

The mood engine (`backend/mood_engine.py`) is the bridge between product identity and
background generation. It answers: "What colour mood does this product communicate?"

### Seven Moods
| Mood | Colour Space | Typical Products |
|---|---|---|
| `warm` | Oranges, reds, ambers, golds | Spices, coffee, beer, chocolate |
| `fresh` | Greens, lime, mint, spring tones | Produce, health drinks, salads |
| `cool` | Blues, aquas, silvers, icy | Water, skincare, dairy, spirits |
| `premium` | Deep navy, charcoal, dark purple | Wine, cosmetics, luxury goods |
| `natural` | Earthy browns, beige, terracotta | Organic, whole foods, grains |
| `bold` | Vivid reds, electric yellows | Energy drinks, snacks, sports |
| `minimal` | Near-white, very pale grey | Lifestyle brands, simple packs |

### How It Works
1. Product image → remove background pixels (transparency/near-white)
2. Remaining pixels → KMeans clustering (k=5) to find dominant colours
3. Dominant colour → map to nearest mood via HSV space analysis
4. Mood → drives gradient colours or SD prompt for background generation

---

## 9. AI Background Generation (Stable Diffusion)

`backend/ai_background_generator.py` wraps Stable Diffusion v1.5 with:

### Compliance at Inference Time
- **Positive prompts**: Abstract colour-field painting language per mood (NOT literal descriptions)
- **Universal negative prompt**: Encodes ALL Tesco compliance rules:
  `"text, words, letters, logos, people, faces, price tags, cluttered, busy..."`
- This means compliance is enforced **during generation**, not just checked after.

### Generate → Validate → Retry → Fallback Loop
```
generate_with_retry(pipe, mood, category, is_alcohol, W, H, max_attempts=3)
    ↓
    Generate SD image with mood-specific prompt
    ↓
    validate_background_cv(image):
        - Edge density < 0.08 (no text-like regions)
        - No faces (Haar cascade)
        - Avg saturation < 180 (not too busy)
        - Centre region std < 45 (flat enough for text overlay)
    ↓
    Pass? → use it
    Fail? → retry with new random seed (up to 3 attempts)
    All fail? → gradient_generator.py fallback (instant, guaranteed safe)
```

### Critical Invariant
**The pipeline NEVER crashes.** If SD is not installed, not available, or fails 3 times,
it falls back to the deterministic gradient generator. The demo must always work.

---

## 10. Layout Composer

`backend/composer.py` (670 lines) is the physics-based layout engine:

### What It Does
- Places packshot, logo, headline, subhead, value tiles, Tesco tags, Drinkaware lockup
- Enforces collision avoidance (no element overlaps)
- Enforces visual hierarchy (packshot closest to CTA)
- Handles multi-product layouts (1–3 products)
- Auto-downloads Montserrat + Playfair Display fonts
- Applies drop shadows, background removal, text fitting

### Key Functions
- `compose_creative(bg, products, logo, spec, format_name)` → `(PIL.Image, layout_meta)`
- `add_shadow()` — Aesthetic floating shadows
- `load_font()` — Auto-downloading font loader with system fallback

### Layout Metadata (`layout_meta`)
The composer returns bounding boxes for every placed element, used by post-CV checks:
- `tile_box`, `tile_template` — For value tile overlap verification
- `product_box` — Packshot bounding box
- `logo_box` — Logo bounding box
- `text_boxes` — Dict of `{name: (x1, y1, x2, y2)}` for contrast checking

---

## 11. CNN Product Classifier

`backend/classify_packshot.py` — A 4-class CNN trained to classify product packshots:

| Class | Triggers |
|---|---|
| `alcohol` | Drinkaware compliance flow |
| `food` | Standard flow |
| `beverage` | Standard flow |
| `personal_care` | Standard flow |

- Model weights: `backend/packshot_classifier.pth` (44MB, PyTorch)
- Training notebook: `creo_classifier_training.ipynb`
- If alcohol is detected with high confidence → `requires_drinkaware = True`

---

## 12. Frontend Architecture

### Pages / Routes
| Route | Component | Purpose |
|---|---|---|
| `/` | `Chat.jsx` | Main creative workspace — upload, configure, generate |
| `/AIgen` | `AIGen.jsx` | AI Concept Generator (SD background preview) |
| `/docs` | `Docs.jsx` | Documentation portal |
| `/cloud` | `Cloud.jsx` | Cloud gallery of previously generated creatives |
| `/login` | `Login.jsx` | JWT login form |
| `/register` | `Register.jsx` | Registration form |

### Styling System
- **No CSS framework** — All styles defined in `frontend/src/styles.js` as JS objects
- CSS custom properties defined in `frontend/src/index.css`
- Dark theme with CSS variables: `--bg-primary`, `--text-primary`, `--border`, etc.

### State Management
- `AuthContext.jsx` — React Context for JWT auth state
- Component-level `useState` for form state and API responses
- `api.js` — Centralised API client with base URL configuration

### API Communication
- `api.js` exports functions that hit `http://localhost:8000`
- File uploads via `FormData` (multipart/form-data)
- Spec passed as JSON string in form field
- Responses are JSON with base64-encoded images

---

## 13. Authentication System

### Flow
1. Register: `POST /register` → creates user in MongoDB with hashed password
2. Login: `POST /login` → returns JWT bearer token
3. Authenticated requests: `Authorization: Bearer <token>` header
4. `get_current_user()` dependency extracts and verifies JWT

### User Model
```python
{
    "email": str,
    "hashed_password": str,
    "colors": [str]          # Stored hex colour palette
}
```

### Cloud Gallery Feature
When an authenticated user generates creatives:
1. System iterates all stored user colours + current colour
2. Generates creatives for EACH colour
3. Saves images to `assets/generated/` on disk
4. Stores metadata in MongoDB `images` collection
5. Retrievable via `GET /cloud-images`

---

## 14. Testing

### Backend Tests
- `backend/test_phase1.py` — Mood engine + gradient generator tests
- `backend/test_phase2.py` — AI background generator + pipeline integration tests
- Test outputs saved to `backend/test_outputs/`

### Running Tests
```bash
cd backend
python -m pytest test_phase1.py -v
python -m pytest test_phase2.py -v
```

---

## 15. Deployment

### Docker Compose
Three services: `backend` (Python), `frontend` (Node), `mongo` (MongoDB)
- Network: `retail-network` (bridge)
- Volume: `mongo-data` for persistent MongoDB storage

### Kubernetes
Manifests in `k8s/`:
- `backend.yaml` — Backend Deployment + Service
- `frontend.yaml` — Frontend Deployment + Service
- `mongo.yaml` — MongoDB StatefulSet
- `secrets-template.yaml` — Secret template

### Vercel (Serverless)
- `vercel.json` routes `/api/*` to FastAPI backend, everything else to frontend SPA

### CI/CD (GitHub Actions)
- `ci-pipeline.yml` — Continuous integration (lint, test)
- `cd-pipeline.yml` — Continuous deployment
- `docker-build.yml` — Docker image build + push
- `code-quality.yml` — Code quality checks
- `notifications.yml` — Deployment notifications

---

## 16. File Map — What Each File Does

### Backend (`backend/`)
| File | Lines | Purpose | Safe to Modify? |
|---|---|---|---|
| `main.py` | 315 | FastAPI app, all endpoints, CORS, static files | ⚠️ Carefully |
| `generate_creatives.py` | 275 | Pipeline orchestrator — the brain of the system | ⚠️ Carefully |
| `validator.py` | 659 | All validation logic (text, image, layout, contrast) | ⚠️ Carefully |
| `compliance_rules.py` | 281 | Tesco rules as Python data structures | ⚠️ Add only |
| `composer.py` | 670 | Layout composition, font loading, element placement | ⚠️ Carefully |
| `mood_engine.py` | 376 | Colour extraction + mood mapping via KMeans | ✅ Safe |
| `gradient_generator.py` | ~200 | Deterministic gradient backgrounds (fallback) | ✅ Safe |
| `ai_background_generator.py` | 271 | Stable Diffusion wrapper + CV validation loop | ✅ Safe |
| `classify_packshot.py` | ~200 | CNN product classifier (4-class) | ⚠️ Carefully |
| `background_removal.py` | ~50 | rembg-based background removal | ✅ Safe |
| `exporter.py` | 37 | Base64 image export with JPEG quality optimization | ✅ Safe |
| `formats.py` | 5 | Output format dimensions dictionary | ✅ Safe |
| `auth.py` | ~60 | JWT token creation + password hashing | ⚠️ Carefully |
| `models.py` | ~30 | Pydantic models for User, Token | ✅ Safe |
| `database.py` | ~10 | MongoDB connection setup | ⚠️ Carefully |

### Frontend (`frontend/src/`)
| File | Lines | Purpose |
|---|---|---|
| `App.jsx` | 86 | Root component, routing, navigation bar |
| `Chat.jsx` | ~800 | Main workspace — form, upload, generate, display results |
| `AIGen.jsx` | ~100 | AI Concept Generator page |
| `Docs.jsx` | ~400 | Documentation portal |
| `Cloud.jsx` | ~200 | Cloud gallery viewer |
| `Login.jsx` | ~90 | Login form |
| `Register.jsx` | ~100 | Registration form |
| `AuthContext.jsx` | ~100 | React Context for auth state |
| `api.js` | ~80 | API client functions |
| `styles.js` | ~400 | Centralised JS-in-JS styles |
| `index.css` | ~60 | CSS custom properties (theme variables) |
| `main.jsx` | ~10 | React DOM entry point |

---

## 17. Development Conventions

### Code Style
- **Python**: No type hints required (but welcome). Use docstrings for public functions.
- **JavaScript**: JSX components, functional components with hooks only. No class components.
- **Naming**: snake_case for Python, camelCase for JavaScript.
- **Imports**: Group stdlib → third-party → local. No wildcard imports.

### Error Handling
- Backend validators return structured error dicts with error codes (`E001`–`E014`, `W001`–`W002`)
- Frontend displays errors from `validation.errors[]` array
- Pipeline uses fail-fast pattern: first hard fail blocks all generation
- CV checks that fail post-composition block export of ALL formats (not just the failing one)

### Image Handling
- All images passed as PIL `Image` objects internally (RGBA mode)
- OpenCV used only for CV checks (convert PIL → numpy → BGR for OpenCV)
- Base64 encoding for API responses (no file URLs in primary endpoint)
- JPEG quality iteratively reduced (95 → 10, step 5) to meet ≤ 500KB constraint

### Background Generation Priority
```
1. User manually set hex colour → flat background (always respected)
2. No user colour + SD available → AI background with mood prompt + retry loop
3. No user colour + SD unavailable → gradient background from mood engine
```

### Font Loading
- Montserrat (Bold, Regular, SemiBold) + Playfair Display downloaded on first use
- Cached in `backend/assets/fonts/`
- Falls back to system Arial → Liberation Sans → PIL default bitmap

---

## 18. Critical Invariants — NEVER BREAK THESE

1. **Compliance gate runs BEFORE composition.** Text and image validation must complete
   and pass before ANY background/layout work begins.

2. **The pipeline never crashes.** SD failure → gradient fallback. Font download failure →
   system font. Image processing error → graceful error response.

3. **No element may overlap a value tile.** This is a Tesco Hard Fail enforced both
   during composition (geometry solver) and post-composition (template matching CV).

4. **Safe zones on 9:16 are sacred.** Top 200px and bottom 250px must have zero content.
   Instagram/Facebook overlay their own UI in those regions.

5. **Every text element must pass WCAG AA contrast.** 4.5:1 ratio minimum. Checked
   post-composition using percentile-based luminance analysis.

6. **Drinkaware is non-negotiable for alcohol products.** CNN classifier triggers it.
   Black or white only. Minimum 20px height. Must contrast against background.

7. **User's manual colour choice always wins.** If `spec.background_color` is set,
   no mood engine or SD generation overrides it.

8. **Export both PNG and JPEG.** Every format gets both. JPEG must be ≤ 500KB.

---

## 19. Current Status & Roadmap

### Completed (✅)
- Compliance validator (text + image)
- CNN product classifier (alcohol/food/beverage/personal_care)
- Face detection (OpenCV Haar cascade)
- Layout composer (physics-based collision avoidance)
- Multi-format export (3 formats × 2 file types)
- Background removal (rembg)
- Colour mood engine (KMeans → 7 moods)
- Gradient generator (deterministic fallback)
- AI background generator (SD v1.5 with retry/fallback)
- Mood wired into full pipeline
- Variation generation (3 seeds)
- User auth (JWT + MongoDB)
- Cloud gallery
- Docker + K8s + Vercel deployment configs
- CI/CD pipelines (GitHub Actions)

### Phase 4 — Suggest Variations (🔴 In Progress)
- Frontend carousel for 3 AI-generated variations
- "Generate Variations" button in Chat.jsx
- Endpoint `/generate-variations` exists but frontend not wired

### Phase 5 — Frontend Polish (🔴 Pending)
- Mood badge display ("Detected mood: warm 🟠")
- Colour palette swatches from validation response
- AI Background / Manual Colour toggle
- Generation attempt counter
- Wire AIGen.jsx to real `/ai-generate` endpoint

---

## 20. Peak Production Features — New Additions

The following features elevate CREO from a hackathon prototype to a peak production product.
Agents working on this codebase should implement these to maximize quality.

### 20.1 🧠 Smart Template Intelligence
- **Auto-Template Selection**: Analyse product category + mood to automatically suggest
  the best template (Standard, LEP, Brand Awareness) before the user chooses.
- **Template Preview Thumbnails**: Generate low-res previews of each template option
  so users can visually compare before committing.

### 20.2 📊 Real-Time Compliance Score
- **Compliance Meter**: A 0–100% score shown live as the user fills in the form.
  Each field change recalculates: green (safe), yellow (warning), red (blocked).
- **Inline Field Validation**: Highlight forbidden terms in real-time as the user types
  (don't wait for submit). Show which rule category triggered the warning.

### 20.3 🎨 Advanced Colour Intelligence
- **Brand Colour Extraction**: Upload a brand guidelines PDF or logo and auto-extract
  the brand's colour palette using colour clustering.
- **Palette Harmony Scoring**: Rate how well the chosen background harmonises with the
  product's detected palette (complementary, analogous, triadic analysis).
- **Colour Accessibility Preview**: Show a simulation of how the creative looks under
  different colour blindness types (protanopia, deuteranopia, tritanopia).

### 20.4 🔄 Batch Generation Engine
- **Multi-Product Batch**: Upload a CSV/JSON of products + specs, generate creatives
  for all of them in a single API call with progress tracking.
- **Format Matrix**: Generate all format × variation × colour combinations in one pass.
- **Background Queue**: Use async workers (Celery/Redis or asyncio tasks) for batch jobs
  so the API doesn't block.

### 20.5 📱 Responsive Preview System
- **Device Frame Previews**: Show how the creative looks inside an iPhone, Android,
  Desktop browser, and in-store POS display frame.
- **Platform-Specific Overlays**: Simulate Instagram Story UI overlay (profile pic, swipe up)
  and Facebook feed UI to validate safe zones visually.
- **Zoom & Pan Inspector**: Allow users to zoom into specific regions of the creative
  to verify text readability and element spacing.

### 20.6 🤖 AI Copy Suggestions
- **Headline Generator**: Given the product category and mood, suggest 3–5 compliant
  headline options that pass all forbidden term checks.
- **Subhead Auto-Complete**: Context-aware subhead suggestions that complement the headline
  while respecting all copy rules.
- **Compliance Auto-Fix**: When a forbidden term is detected, suggest the nearest
  compliant alternative (e.g., "best" → "great", "sustainable" → remove).

### 20.7 📈 Analytics Dashboard
- **Generation Metrics**: Track number of creatives generated, compliance pass rate,
  most common validation errors, average generation time.
- **User Activity**: Per-user generation history, favourite colours, most-used templates.
- **Error Heatmap**: Visualise which compliance rules are triggered most often to identify
  user education opportunities.

### 20.8 🔒 Advanced Compliance Features
- **Audit Trail**: Log every generation attempt with full spec, validation results,
  and generated images. Immutable audit log for regulatory compliance.
- **Rule Versioning**: Support multiple retailer rule sets (not just Tesco). Switch rules
  per campaign via config without code changes.
- **Approval Workflow**: Multi-stage approval (designer → brand manager → compliance officer)
  with status tracking and comment threads.

### 20.9 🖼️ Asset Library
- **Reusable Asset Manager**: Save and organise frequently used packshots, logos, and
  backgrounds in a searchable library with tags and categories.
- **Version History**: Track changes to creatives over time. Diff between versions.
- **Template Favourites**: Save custom spec configurations as reusable templates.

### 20.10 ⚡ Performance Optimizations
- **Image Caching**: Cache generated backgrounds by mood + dimensions to avoid
  regenerating identical backgrounds.
- **Lazy SD Loading**: Don't load the SD model into GPU memory until first AI generation
  request. Free memory after idle timeout.
- **WebSocket Progress**: Stream generation progress to frontend via WebSocket instead
  of polling. Show "Validating...", "Generating background...", "Composing layout..." steps.
- **CDN Integration**: Serve generated images from a CDN instead of local filesystem
  for production cloud gallery.

### 20.11 🌐 Internationalisation (i18n)
- **Multi-Language Copy**: Support headline/subhead in multiple languages with
  locale-specific forbidden term dictionaries.
- **RTL Layout Support**: Handle right-to-left text (Arabic, Hebrew) in the layout composer.
- **Locale-Aware Formatting**: Date formats (DD/MM vs MM/DD), currency symbols per market.

### 20.12 🧪 Enhanced Testing
- **Visual Regression Tests**: Snapshot-based testing of generated creatives to catch
  unintended layout changes.
- **Compliance Fuzz Testing**: Generate random text inputs and verify the validator
  catches all forbidden terms.
- **Performance Benchmarks**: Track generation time per format, memory usage, and
  throughput under load.
- **E2E Browser Tests**: Playwright/Cypress tests for the full user workflow
  (upload → configure → generate → download).

---

## 21. Gotchas & Known Issues

1. **Windows asyncio**: `main.py` sets `WindowsSelectorEventLoopPolicy` for Windows
   compatibility. Don't remove this.

2. **Double `return errors`**: `validator.py` has two `return errors` statements at
   the end of `validate_spec()` (lines 82 and 88). The second is dead code after an
   early-return pattern. Don't be confused by this.

3. **Font download on first run**: The composer downloads fonts from GitHub on first use.
   This requires internet access. If it fails, it falls back to system fonts.

4. **CNN model file**: `packshot_classifier.pth` is 44MB. It's loaded on every image
   validation call. Consider caching the loaded model in memory.

5. **MongoDB dependency**: Auth and cloud features require MongoDB. The core generation
   pipeline works without it (just skip auth-dependent features).

6. **SD model download**: First SD use downloads ~4GB to `~/.cache/huggingface/hub/`.
   The pipeline gracefully falls back if SD is unavailable.

7. **CORS is wide open**: `allow_origins=["*"]` in production should be restricted
   to specific frontend domains.

8. **No rate limiting**: API endpoints have no rate limiting. Add middleware for production.

---

## 22. Naming Conventions for New Files

| Type | Convention | Example |
|---|---|---|
| Backend module | `snake_case.py` | `batch_generator.py` |
| Frontend component | `PascalCase.jsx` | `ComplianceMeter.jsx` |
| Test file | `test_<module>.py` | `test_batch_generator.py` |
| Config file | `kebab-case.yml` | `redis-config.yml` |
| K8s manifest | `<service>.yaml` | `redis.yaml` |
| GitHub Action | `kebab-case.yml` | `batch-tests.yml` |

---

## 23. Pull Request Checklist

Before merging ANY change, verify:

- [ ] All existing tests pass (`test_phase1.py`, `test_phase2.py`)
- [ ] No compliance rules were weakened or removed
- [ ] No Hard Fail rules were downgraded to warnings
- [ ] New features degrade gracefully (fallback paths exist)
- [ ] Error codes follow the `E0XX` / `W0XX` convention
- [ ] Frontend changes don't break existing routing in `App.jsx`
- [ ] Docker build succeeds (`docker-compose up --build`)
- [ ] No secrets or API keys committed to code
- [ ] Comments and docstrings preserved on unmodified code
- [ ] Image handling uses PIL Image objects (RGBA mode) internally

---

## 24. Quick Reference — Key Imports

```python
# Pipeline orchestration
from generate_creatives import generate_all, generate_variations

# Validation
from validator import (
    validate_text_content, validate_image_content, validate_spec,
    check_safe_zones, check_value_tile_overlap, check_text_contrast,
    check_logo_placement
)

# Rules data
from compliance_rules import (
    FORBIDDEN_TERMS, PRICE_PATTERNS, ERROR_CODES, TESCO_TAGS,
    SAFE_ZONES, FONT_CONSTRAINTS, ALCOHOL_RULES, ALCOHOL_KEYWORDS,
    LEP_TEMPLATE_RULES, CLUBCARD_CONSTRAINTS
)

# Mood + Background
from mood_engine import analyse_product_mood, MOOD_STYLES
from gradient_generator import generate_mood_background, generate_gradient_background
from ai_background_generator import sd_pipeline_available, load_sd_pipeline, generate_with_retry

# Composition
from composer import compose_creative
from exporter import export_image
from formats import FORMATS

# Classification
from classify_packshot import classify_packshot_image

# Background removal
from background_removal import remove_bg
```

---

*Last updated: 2026-07-11 — CREO v1.0 Production*
