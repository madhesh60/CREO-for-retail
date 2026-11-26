<div align="center">

# CREO — AI Retail Creative Studio

**Compliance-first generative creative for retail media.**
Upload a packshot and a logo. Get every Facebook & Instagram placement, laid out from scratch, verified by computer vision against the retailer's guidelines, scored for design quality, and exported under 500 KB.

[![CI](https://img.shields.io/github/actions/workflow/status/madhesh60/CREO-for-retail/ci.yml?branch=main&label=CI&logo=github)](https://github.com/madhesh60/CREO-for-retail/actions)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/UI-React%2019-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![OpenCV](https://img.shields.io/badge/CV-OpenCV-5C3EE8?logo=opencv&logoColor=white)](https://opencv.org/)
[![PyTorch](https://img.shields.io/badge/ML-PyTorch-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/)
[![Docker](https://img.shields.io/badge/Deploy-Docker%20%7C%20K8s-2496ED?logo=docker&logoColor=white)](docker-compose.yml)
[![Tests](https://img.shields.io/badge/tests-105%20passed-brightgreen)](backend/tests)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

<img src="docs/samples/contact_sheet.jpg" alt="Four placements generated autonomously by CREO Autopilot from one packshot and one logo" width="100%" />

<sub>Generated autonomously by <b>Autopilot</b> from one packshot and one logo — no copy supplied. The engine classified the product as alcohol, detected a <i>warm</i> colour mood, wrote compliant copy, chose the tag, added the mandatory Drinkaware lock-up and exported all four placements (design scores 91–93, every file under 500 KB).</sub>

</div>

---

## Table of contents

1. [Background](#1-background)
2. [Objective](#2-objective)
3. [The challenge, requirement by requirement](#3-the-challenge-requirement-by-requirement)
4. [Stretch goals](#4-stretch-goals)
5. [What makes CREO different](#5-what-makes-creo-different)
6. [Architecture](#6-architecture)
7. [How guidelines are handled](#7-how-guidelines-are-handled)
8. [How multi-channel output is handled](#8-how-multi-channel-output-is-handled)
9. [Generative AI in the loop](#9-generative-ai-in-the-loop)
10. [Quick start](#10-quick-start)
11. [API reference](#11-api-reference)
12. [Configuration](#12-configuration)
13. [Project structure](#13-project-structure)
14. [Quality: tests, linting, security, CI/CD](#14-quality-tests-linting-security-cicd)
15. [Deployment](#15-deployment)
16. [Deliverables](#16-deliverables)
17. [Evaluation criteria](#17-evaluation-criteria)
18. [Roadmap](#18-roadmap)
19. [License](#19-license)

---

## 1. Background

As a business selling products through a large retailer, booking retail media campaigns requires creative assets that meet **both retailer and brand guidelines**. Creatives come in multiple formats and sizes tailored for diverse media (in-store point of sale, online display, social). The process is resource-intensive, and smaller advertisers rarely have agency support.

## 2. Objective

Design and prototype a **Retail Media Creative Tool leveraging Generative AI** that lets advertisers autonomously create guideline-compliant, professional-quality creatives, with the freedom to be creative **within safe bounds**.

CREO's answer: *generate freely, but make compliance a property of the pipeline, not a checklist at the end.* Rules gate the brief before a pixel is drawn, shape the layout while it is composed, and are re-verified on the rendered pixels with computer vision. Everything that is "locked" by the retailer (tag wording, CTA wording, value tiles) is served to the UI from one rulebook, so the interface cannot offer a non-compliant option.

## 3. The challenge, requirement by requirement

| Brief requirement | How CREO delivers it | Where |
|---|---|---|
| Import packshots and backgrounds | Drag-and-drop up to 3 packshots + logo; backgrounds removed with **U²-Net** (rembg) or a flood-fill colour key; AI backgrounds via Stable Diffusion or the mood engine | `AssetPanel.jsx`, `background_removal.py` |
| Remove background | Neural + classical fallback; one click in the editor and automatic in the pipeline | `POST /remove-bg` |
| Resize, rotate | Canvas image editor: crop, rotate 90/180/270, flip, resize (exact or scale), colour-key removal | `ImageEditorModal.jsx` |
| Import & store frequently used colour palette | Per-account brand palette (save / apply / remove) and **palette extraction from the logo** with KMeans | `PaletteBar.jsx`, `/colors`, `/extract-palette` |
| Compose a creative from all assets | Layout engine places logo, packshot group, value tile / CTA, headline, subhead, tag, disclaimer and Drinkaware lock-up per format | `composer.py` |
| Professional, visually appealing | Colour-mood engine, text backing for contrast, drop shadows, hierarchy rules, and a **quantified design score** (balance, breathing room, hierarchy, harmony, legibility) | `mood_engine.py`, `layout_scoring.py` |
| Suggest similar visually appealing creatives | **Suggest variations**: three alternative sets with different background treatments (mood gradient, product-tinted radial, analogous diagonal) through the same compliance pipeline; each scored | `POST /generate-variations` |
| Comply with retailer + brand guidelines | 17 rule codes from Appendix B enforced in three layers with measured evidence (see §7) | `compliance_rules.py`, `validator.py` |
| Multiple sizes for Facebook & Instagram | Feed 1:1, landscape 1.91:1, portrait 4:5, story 9:16 — each re-laid-out, not stretched | `formats.py` |
| Download JPEG and PNG < 500 KB | Size-guaranteed exporter: JPEG quality ladder; PNG lossless → palette quantisation → gentle rescale. Sizes shown in the UI | `exporter.py` |
| Minimise manual intervention | **Autopilot**: packshot + logo in → classified, mood-detected, copy written, tag chosen, all placements rendered and verified | `POST /autopilot` |

## 4. Stretch goals

| Stretch goal | Status | Notes |
|---|---|---|
| AI-driven adaptive resizing / reformatting | ✅ | Every placement is composed independently from the same brief: the story gets a vertical stack inside the 200/250 px exclusion zones, the landscape puts copy beside the product. Adding a size in `formats.py` propagates to layout, checks, export and UI. |
| Intelligent guideline validation inside the tool | ✅ | Live 0–100 compliance meter while typing, per-field issues, one-click compliant rewrites, pixel-level CV verification after render, evidence table per placement. |
| Collaborative review & iterative editing | ✅ | Gallery with **draft → in review → approved / rejected**, threaded notes, read-only share links for stakeholders without accounts, stored compliance report per batch. |
| Campaign-ready creative sets per channel | ✅ | **Campaign pack** ZIP with every placement in PNG + JPEG, a `manifest.json` (channels, dimensions, sizes) and `compliance_report.json`; palette sets generate one full set per saved brand colour. |

## 5. What makes CREO different

- **Compliance with evidence, not just verdicts.** Every rendered placement returns an audit table: rule, measured value (e.g. `6.8:1` contrast, `0.0 %` safe-zone occupancy, `match 0.93` for the tile), threshold and pass/fail. The same report ships inside the campaign ZIP and the gallery.
- **Phrase-level copy rules that understand everyday language.** Banned terms are matched on word boundaries with a safe-compound list, so "sugar free", "green tea" and "evergreen" pass while "free gift", "greener planet" and "win a prize" hard-fail — and each hit comes with a suggested rewrite.
- **Design quality you can argue about.** `layout_scoring.py` scores saliency balance, white space, type hierarchy, palette harmony and legibility; the verdict ("Agency-grade", "Professional", …) is shown with its breakdown.
- **Autopilot for the non-expert advertiser.** The hardest part of the brief ("minimal input") is a single button; the output goes through the identical compliance path as a hand-written brief.
- **Degrades gracefully, never crashes.** Stable Diffusion, rembg, PyTorch and MongoDB are all optional at runtime. Without a GPU the mood/palette gradient engine produces the backgrounds you see above.
- **Production hygiene.** Request IDs and timings on every response, gzip, upload guards (type, size, pixel bomb), thread-pool offloading of CPU work, Prometheus-compatible metrics, health with capability report, non-root containers, CI with lint + tests + SAST + image scan.

## 6. Architecture

```mermaid
flowchart LR
    subgraph UI[React 19 + Vite]
        W[Workspace<br/>brief · assets · live meter]
        G[Gallery & review]
        S[Share link]
    end

    subgraph API[FastAPI]
        R["/rules · /formats · /health · /metrics"]
        GEN["/generate-images · /autopilot<br/>/generate-variations · /campaign-pack"]
        GAL["/gallery · /share"]
    end

    subgraph PIPE[Pipeline · generate_creatives.py]
        V0[0 validate_spec] --> V1[1 copy rules] --> V2[2 media rules<br/>faces · CNN alcohol] --> M[3 mood engine<br/>KMeans → 7 moods]
        M --> BG[4 background<br/>user colour › SD › gradient] --> C[5 composer<br/>per-format layout] --> CV[6 CV verification<br/>safe zones · tile · logo<br/>contrast · fonts · Drinkaware]
        CV --> D[7 design score] --> X[8 export<br/>PNG + JPEG ≤ 500 KB]
    end

    DB[(MongoDB<br/>accounts · palettes · batches)]
    FS[(generated/ volume)]

    W --> GEN --> PIPE
    W --> R
    G --> GAL --> DB
    S --> GAL
    PIPE --> FS
    GEN --> DB
```

**Backend** — Python 3.10, FastAPI, Pillow, OpenCV, NumPy, scikit-learn; optional PyTorch (ResNet-18 classifier), diffusers (Stable Diffusion), rembg (U²-Net). CPU-bound work runs in the thread pool; the event loop stays free.
**Frontend** — React 19 + Vite, no CSS framework, no router dependency (hash routes make review links shareable on static hosting). One HTTP client (`api.js`), pure form→spec helpers unit-tested with Vitest.
**Data** — MongoDB (Motor) for accounts, saved palettes and gallery batches. Optional: anonymous generation works without it.

## 7. How guidelines are handled

The brief deliberately leaves the guidelines ambiguous. CREO encodes the retailer's Appendix B ([`docs/compliance-rules-appendix-b.md`](docs/compliance-rules-appendix-b.md)) as **data** in one module and enforces it in **three layers**:

```
Layer 1  Gate (before any rendering)      validate_spec · validate_text_content · validate_image_content
Layer 2  Shape (while composing)          safe zones, 20 px minimum type, WCAG backing strips, flat Clubcard tile,
                                          Drinkaware colour by contrast, tile clamped to the content band
Layer 3  Verify (on the rendered pixels)  check_safe_zones · check_value_tile_overlap · check_text_contrast
                                          check_logo_placement · check_font_sizes · check_drinkaware_lockup
```

| Code | Rule (Appendix B) | Technique |
|---|---|---|
| E002 | Copy: competitions, claims, sustainability, charity, T&Cs, price call-outs, asterisks | Word-boundary & phrase regex over normalised copy; safe-compound stripping; per-field attribution; rewrite suggestions |
| E003 / E004 | Mandatory structure; value tiles are locked (New fixed, White price-only, Clubcard price + DD/MM) | Spec validation; Clubcard disclaimer injected automatically |
| E009 / E010 / E012 | Only approved Tesco tags; only approved CTA wording; no CTA on Clubcard / LEP | Allow-lists served by `GET /rules`; the UI renders dropdowns, never free text |
| E005 | Low Everyday Price template | White background, locked tag, no CTA |
| E006 | 9:16 safe zones (top 200 px / bottom 250 px empty) | Canny pre-check, per-row median background model, connected-component speckle filter, 0.15 % occupancy tolerance (catches a single small word, ignores gradient grain) |
| E014 | Nothing overlaps the value tile; tile at its fixed position | Template matching in a region of interest around the expected box, bounding-box intersection against packshot and logo |
| E008 | WCAG AA 4.5:1 for every text element | 98th vs 2nd percentile relative luminance inside each text box (robust to anti-aliasing and gradients) |
| E007 | Minimum font size (20 px social) | Composer records every font size; validator checks them against the format minimum |
| E001 | Drinkaware lock-up for alcohol: present, black or white, ≥ 20 px, legible | CNN classifier (ResNet-18 fine-tuned on 4 categories) + keyword fallback; colour chosen by measured contrast; height and contrast re-measured after render |
| W001 | Photography of people requires confirmation | Haar cascades (frontal + profile) — a warning the advertiser must acknowledge, never auto-approved |
| E013 / W002 | Packshot quality | Contour coverage ≥ 10 %, centring heuristic, Laplacian focus and exposure read-outs |
| E015 | Exports under 500 KB | Quality / palette / scale ladder with per-file metadata |

Why this answers "adaptability without hard-coded rule sets": the matchers, thresholds and allow-lists are declarative data with a JSON view (`/rules`), each error carries its Appendix B source, and switching retailer only means swapping the rulebook module — the pipeline, UI and reports do not change.

## 8. How multi-channel output is handled

| Key | Size | Channels | Layout strategy |
|---|---|---|---|
| `facebook_feed` | 1080 × 1080 | Facebook feed, Instagram feed | centred stack |
| `instagram_post` | 1200 × 628 | Facebook link post, Instagram landscape | product left, copy right |
| `instagram_portrait` | 1080 × 1350 | Instagram 4:5, Facebook feed | centred stack |
| `instagram_story` | 1080 × 1920 | Instagram / Facebook Stories, Reels cover | vertical stack inside UI safe zones |

The composer receives the *brief*, not a master image, so each placement is **re-laid-out**: type scales with canvas height but never below the format minimum, the product fills the content band, tiles are clamped to that band, and the story reserves the platform's own UI areas. Formats are selectable per run; a failing format is withheld without blocking the others; the campaign ZIP labels each file with its channels.

## 9. Generative AI in the loop

| Component | Model / method | Role | Compliance hook |
|---|---|---|---|
| Background generation | Stable Diffusion v1.5 (configurable: `CREO_SD_MODEL`, e.g. `stabilityai/sdxl-turbo` on GPU) | Mood-prompted abstract backdrops | Universal negative prompt (no text, people, logos, price tags, clutter) → CV validation (faces, edge density, saturation, uniformity, text regions) → retry with new seed → gradient fallback |
| Product understanding | ResNet-18 fine-tuned on the bundled `creo_dataset` (alcohol / beverage / food / personal care) | Triggers the Drinkaware path, informs copy suggestions | ImageNet keyword mapping when the fine-tuned weights are absent |
| Colour mood engine | KMeans on foreground pixels → HSV decision tree → 7 moods | Drives gradients, SD prompts and copy tone | Deterministic, explainable (palette returned to the UI) |
| Copy intelligence | Curated mood/category pools + rule-aware rewriting | Suggest headlines, auto-fix banned terms | Every suggestion is passed back through the validator before it is shown |
| Background removal | U²-Net via rembg (configurable to BiRefNet / IS-Net models) | Clean packshots and logos | Flood-fill colour key fallback keeps white labels inside products |
| Design scoring | Spectral-residual saliency, Canny busyness, HSV harmony, WCAG luminance | "Does this look professional?" | Non-blocking; surfaces a breakdown the advertiser can act on |

## 10. Quick start

### Docker (recommended)

```bash
git clone https://github.com/madhesh60/CREO-for-retail && cd CREO-for-retail
cp .env.example .env            # set SECRET_KEY for anything beyond a demo
docker compose up --build       # UI http://localhost:3000 · API http://localhost:8000/docs
# with the full AI stack (CPU PyTorch, rembg, diffusers):
INSTALL_AI=true docker compose up --build
```

### Local development

```bash
# backend
cd backend
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
pip install -r requirements-ai.txt                   # optional: torch, diffusers, rembg
python -m uvicorn main:app --reload                  # http://localhost:8000/docs

# frontend (new terminal)
cd frontend && npm ci && npm run dev                 # http://localhost:5173
```

Or with `make`: `make install`, `make dev-backend`, `make dev-frontend`, `make test`, `make lint`, `make samples`.

### A 60-second demo

1. Open the Workspace, drop a packshot and a logo.
2. Press **Autopilot** — CREO writes the brief and renders every placement.
3. Expand **Show audit** under a placement to see each rule's measured evidence.
4. Type "Win a free prize" into the headline: the live meter drops, flags the words, and offers a rewrite.
5. Press **Suggest variations**, pick one, then **Download campaign pack**.
6. Sign in to keep the batch, set it to *in review* and copy the share link.

## 11. API reference

Interactive docs at `/docs` (Swagger) and `/redoc`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Status, version, DB reachability, active engines (SD / rembg / classifier) |
| GET | `/rules` | Allow-lists, thresholds, error codes and their Appendix B sources |
| GET | `/formats` | Output placements with dimensions, channels and layout strategy |
| GET | `/metrics` | JSON counters; `?format=prometheus` for scraping |
| POST | `/compliance-check` | Live 0–100 score, per-field issues, suggested rewrites |
| POST | `/suggest-headlines` | Compliant headline + subhead pairs for a category / mood |
| POST | `/suggest-fix` | Nearest compliant rewrite for a piece of copy |
| POST | `/cv-analyze` | Quality, dominant colours, harmony, saliency, text regions, faces |
| POST | `/remove-bg` | Background removal → PNG |
| POST | `/colorblind-preview` | Protanopia / deuteranopia / tritanopia simulation |
| POST | `/extract-palette` | Dominant colours of a logo as hex |
| POST | `/generate-images` | Full pipeline; optional `formats`; stores to gallery when signed in |
| POST | `/generate-variations` | Three alternative compliant sets |
| POST | `/autopilot` | Minimal-input generation (packshot + logo) |
| POST | `/campaign-pack` | ZIP with all placements, manifest and compliance report |
| POST | `/generate-palette-set` | One set per saved brand colour (auth) |
| POST | `/compliance-report` | Standalone audit document from a validation payload |
| POST | `/ai-generate` | Stable Diffusion concept preview (503 when SD is not installed) |
| POST / POST / GET | `/register` · `/login` · `/users/me` | Accounts (JWT bearer) |
| GET / POST / DELETE | `/colors` · `/colors/{hex}` | Saved brand palette |
| GET | `/cloud-images` | Gallery batches for the signed-in user |
| GET / PATCH / DELETE | `/gallery/{batch_id}` | Batch detail, review status, delete |
| POST | `/gallery/{batch_id}/comments` | Review notes |
| GET / POST | `/share/{batch_id}` · `/share/{batch_id}/comments` | Public read-only review page + stakeholder comments |

Every response carries `X-Request-ID` and `X-Response-Time-ms`. Uploads are validated for type, size (`MAX_UPLOAD_MB`) and pixel count before decoding.

<details>
<summary>Example: generate with curl</summary>

```bash
curl -s http://localhost:8000/generate-images \
  -F 'spec={"main_message":"Taste the Season","sub_message":"Crafted with care","tesco_tag":"Only at Tesco","value_tile_type":"New"}' \
  -F product_image=@packshot.png -F logo_image=@logo.png -F formats=facebook_feed,instagram_story \
  | python -c "import sys,json; v=json.load(sys.stdin)['validation']; print(v['valid'], v['exported_formats'], v['design_score'], v['export_sizes_kb'])"
```
</details>

## 12. Configuration

All settings are environment variables with safe defaults (see [`.env.example`](.env.example)).

| Variable | Default | Meaning |
|---|---|---|
| `CREO_ENV` | `development` | `production` refuses to start with the default `SECRET_KEY` |
| `SECRET_KEY` | dev value | JWT signing key |
| `MONGO_URL` / `MONGO_DB_NAME` | `mongodb://localhost:27017` / `creo` | Optional database |
| `CORS_ORIGINS` | localhost dev origins | Comma-separated allow-list |
| `PUBLIC_BASE_URL` | request base URL | Used for gallery image links |
| `GENERATED_DIR` | `assets/generated` | Gallery image storage |
| `MAX_UPLOAD_MB` | `15` | Upload guard |
| `CREO_SD_MODE` | `auto` | `auto` / `on` / `off` for Stable Diffusion |
| `CREO_SD_MODEL` | `stable-diffusion-v1-5/stable-diffusion-v1-5` | Any diffusers text-to-image checkpoint |
| `CREO_DISABLE_REMBG` | `0` | Force the colour-key remover |
| `CREO_WARMUP` | `1` | Pre-load classifier + rembg at startup |
| `VITE_API_URL` | `http://localhost:8000` | Frontend → API base URL |

## 13. Project structure

```
CREO/
├── backend/                 FastAPI service (see .agents/AGENTS.md for the module map)
│   ├── main.py              routes, middleware, upload guards
│   ├── compliance_rules.py  the rulebook (data + matchers)            ← single source of truth
│   ├── validator.py         gate + post-render CV checks
│   ├── composer.py          per-format layout engine
│   ├── generate_creatives.py pipeline orchestrator
│   ├── autopilot.py · layout_scoring.py · exporter.py · campaign_pack.py · gallery.py · metrics.py
│   ├── mood_engine.py · gradient_generator.py · ai_background_generator.py · background_removal.py
│   ├── classify_packshot.py · cv_core.py · auth.py · models.py · database.py · config.py · formats.py
│   ├── tests/               105 pytest tests (unit, CV, pipeline, API contract)
│   └── requirements*.txt    core / ai / dev
├── frontend/                React 19 + Vite client (components, pages, api.js, lib/spec.js + vitest)
├── docs/                    hackathon brief, Appendix B rules, reference creative, samples, plans
├── notebooks/               classifier training, Stable Diffusion experiments
├── creo_dataset/            packshot images used to fine-tune the classifier
├── k8s/                     Kubernetes manifests + guide
├── scripts/generate_samples.py   regenerates docs/samples with the real pipeline
├── .github/workflows/       ci · docker · codeql · cd · notifications
├── docker-compose.yml · Makefile · pyproject.toml · .env.example · LICENSE · CONTRIBUTING.md
```

## 14. Quality: tests, linting, security, CI/CD

| Check | Tooling | Result on this commit |
|---|---|---|
| Backend tests | pytest — rule matchers, validators, CV core, exporter, background removal, gradients, design scoring, end-to-end pipeline, HTTP contract (TestClient) | **105 passed** |
| Frontend tests | Vitest on `lib/spec.js` (form → spec, alcohol detection, error-code parsing) | **8 passed** |
| Lint / format | Ruff (E, W, F, I, B, UP, SIM) · ESLint (react-hooks, react-refresh) | clean |
| Security | Bandit (SAST, medium+ fails CI) · pip-audit · CodeQL (Python + JS) · Trivy image scan | clean at medium+ |
| Build | Vite production bundle | 87 KB gzipped |

Workflows:

- **CI** (`ci.yml`): backend lint + tests + Bandit + pip-audit; frontend lint + tests + build; Docker image build with a live `/health` probe.
- **Docker images** (`docker.yml`): build & push `creo-backend` / `creo-frontend` to GHCR with SHA/semver tags, Trivy SARIF to the Security tab.
- **CodeQL** (`codeql.yml`): security-extended queries, weekly schedule.
- **CD** (`cd.yml`): tag `vX.Y.Z` → production, manual dispatch → staging; rollout wait and in-cluster smoke test.
- **Notifications** (`notifications.yml`): Slack on deploy completion when a webhook secret exists.

```bash
make test     # pytest + vitest
make lint     # ruff + eslint
pytest -m "not slow"   # fast subset (~50 s); slow = full renders
```

## 15. Deployment

- **Docker Compose**: three services (backend, frontend/nginx, MongoDB 7) with health checks, named volumes for generated images and model caches, non-root backend container. `INSTALL_AI=true` adds CPU PyTorch, rembg and diffusers.
- **Kubernetes** ([`k8s/`](k8s/README.md)): backend Deployment with readiness/liveness probes and a PVC, two nginx replicas behind a LoadBalancer, MongoDB StatefulSet, ConfigMap + Secret. Put the backend on a GPU node pool and set `CREO_SD_MODE=auto` for Stable Diffusion backgrounds.
- **Static frontend**: `vercel.json` builds `frontend/` as a static site; point `VITE_API_URL` at the API.

## 16. Deliverables

| Deliverable | Where |
|---|---|
| Functional prototype demonstrating generative AI | This repository — run `docker compose up --build` |
| Conceptual explanation of guideline handling and multi-channel output | §7, §8 and [`.agents/AGENTS.md`](.agents/AGENTS.md) (engineering contract) |
| Creative output examples generated autonomously from minimal input | [`docs/samples/`](docs/samples) — four placements from Autopilot, a Clubcard + Drinkaware example, the brief Autopilot wrote (`autopilot_brief.json`) and the full `compliance_report.json` |

## 17. Evaluation criteria

| Criterion | How CREO addresses it |
|---|---|
| **Innovation in leveraging Generative AI** | Compliance enforced *during* generation (negative prompts + CV validation loop), Autopilot briefs, mood-conditioned backgrounds, validated copy generation, explainable design scoring. |
| **Alignment with the ambiguous guidelines challenge** | Rules as declarative data with evidence-based verification; phrase-level matching that tolerates everyday language; every rejection cites its Appendix B source and offers a fix. |
| **Scalable multi-format, multi-channel approach** | Brief-driven re-layout per placement; adding a format is one dictionary entry; campaign ZIP + manifest per channel; palette sets for multi-variant campaigns; metrics for pass rate and latency. |
| **User experience for non-expert advertisers** | Dropdowns for everything that is locked, live score and rewrites while typing, Autopilot, plain-language rule guide, audit tables instead of cryptic failures, review links for stakeholders. |
| **Technical feasibility and clarity** | Runs on a laptop CPU in seconds (GPU optional), 105 automated tests, typed configuration, containerised, CI/CD with security scanning, documented invariants for maintainers. |

## 18. Roadmap

- Retailer rule packs (Sainsbury's, Asda…) selectable per campaign — the rulebook is already a drop-in module.
- SDXL-Turbo / FLUX presets with ControlNet depth conditioning so AI backgrounds respond to the product silhouette.
- Saliency-guided text placement for busy AI backgrounds (the `find_flattest_region` primitive already exists in `cv_core.py`).
- Visual regression snapshots of rendered placements in CI.
- WebSocket progress streaming for long multi-set runs.
- Performance feedback loop: import channel metrics to rank variations by predicted engagement.

## 19. License

MIT — see [LICENSE](LICENSE). Retailer guideline text in `docs/` is reproduced from the hackathon brief for reference only.
