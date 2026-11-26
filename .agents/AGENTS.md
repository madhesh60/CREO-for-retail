# CREO — Agent Guide

Everything an AI agent (or a new engineer) needs to work on this codebase
safely. The README is the product story; this file is the engineering contract.

## 1. What CREO is

A compliance-first generative creative tool for retail media. Input: packshot(s)
+ logo + a short brief (or nothing, with Autopilot). Output: Facebook/Instagram
creatives in four placements, each re-laid-out per format, verified by computer
vision against the Tesco Appendix B rules, scored for design quality and
exported as PNG + JPEG under 500 KB.

Repository: `https://github.com/madhesh60/CREO-for-retail`

## 2. Layout

```
backend/                      FastAPI + Python 3.10 (flat modules, no package)
  main.py                     API (37 routes), middleware, upload guards
  config.py                   env-driven Settings (single source of config)
  compliance_rules.py         ALL rules as data + matchers       <- rulebook
  validator.py                pre-gen gate + post-render CV checks
  composer.py                 layout engine per format
  generate_creatives.py       pipeline orchestrator (generate_all / variations)
  autopilot.py                minimal-input brief builder
  layout_scoring.py           design-quality score (balance, space, hierarchy…)
  exporter.py                 size-guaranteed PNG/JPEG
  campaign_pack.py            ZIP + compliance report
  gallery.py                  MongoDB persistence + review workflow
  metrics.py                  in-process counters, Prometheus text
  mood_engine.py              KMeans colours -> 7 moods
  gradient_generator.py       mood / palette gradients + variation styles
  ai_background_generator.py  Stable Diffusion with CV validation + fallback
  background_removal.py       rembg (U^2-Net) or flood-fill colour key
  classify_packshot.py        ResNet-18 (fine-tuned) product classifier
  cv_core.py                  classical CV toolbox (saliency, MSER, WCAG…)
  auth.py / models.py / database.py
  formats.py                  output formats (add one here, all layers follow)
  tests/                      pytest suite (105 tests, `pytest -m "not slow"` is fast)
frontend/                     React 19 + Vite, hash router, no CSS framework
  src/api.js                  the only place that calls the backend
  src/lib/spec.js             form -> spec (unit-tested with vitest)
  src/components, src/pages
docs/                         hackathon brief, Appendix B rules, samples, plans
k8s/, docker-compose.yml, .github/workflows/
```

## 3. Commands

```bash
make install        # backend core + dev deps, frontend npm ci
make install-ai     # torch / diffusers / rembg (optional)
make dev-backend    # uvicorn :8000  (docs at /docs)
make dev-frontend   # vite :5173
make test           # pytest + vitest
make lint           # ruff + eslint
make format         # ruff format + fix
make samples        # regenerate docs/samples
```

Pytest config is in `pyproject.toml` (`testpaths = backend/tests`). Tests pin
`CREO_SD_MODE=off` and `CREO_DISABLE_REMBG=1` in `tests/conftest.py`.

## 4. Invariants — never break these

1. **Gate before pixels.** `validate_spec` → `validate_text_content` →
   `validate_image_content` must all pass before any background or layout work.
2. **The pipeline never raises.** Missing torch / diffusers / rembg / MongoDB
   degrade gracefully. Every failure is reported in `outputs["validation"]`.
3. **One rulebook.** Allowed tags, CTA wording, tiles, templates, thresholds
   live in `compliance_rules.py` and reach the UI through `GET /rules`. Never
   hard-code them in the frontend.
4. **Word-boundary matching.** Copy rules use `find_forbidden_terms` /
   `find_price_callouts` (phrase-level, with SAFE_COMPOUNDS such as "sugar
   free"). Do not reintroduce substring checks.
5. **Per-format isolation.** A format that fails post-render CV is withheld;
   the others still export.
6. **Evidence, not verdicts.** Every CV check appends a `{rule, code, measured,
   threshold, pass}` entry (`_post_composition_checks`). Keep that contract; the
   UI audit table and the ZIP report depend on it.
7. **Exports ≤ 500 KB** for both PNG and JPEG (`exporter.export_both`).
8. **User colour wins.** `spec.background_color` disables SD/mood backgrounds.
9. **Safe zones are sacred** on 9:16 (top 200 / bottom 250 px).
10. **Drinkaware is non-negotiable** for alcohol: black or white, ≥ 20 px,
    ≥ 4.5:1 contrast, verified by `check_drinkaware_lockup`.

## 5. Error codes

| Code | Meaning | Where enforced |
|---|---|---|
| E001 | Drinkaware lock-up missing / illegible | validator, composer |
| E002 | Forbidden term / price call-out / asterisk | validator |
| E003 | Mandatory structure missing | validator |
| E004 | Value tile constraint | validator |
| E005 | LEP template violated | validator |
| E006 | Social safe zone occupied | post-render CV |
| E007 | Font below minimum (20 px social) | post-render CV |
| E008 | Contrast below 4.5:1 | post-render CV |
| E009 / E010 | Tesco tag invalid / missing | validator |
| E012 | CTA not allowed / not from allow-list | validator |
| E013 | Packshot too small (< 10 %) | validator |
| E014 | Value tile overlaps | post-render CV |
| E015 | Export over 500 KB | exporter |
| W001 | Person detected (confirm rights) | validator |
| W002 | Packshot off-centre | validator |

## 6. Adding things

* **New format** → `formats.FORMATS` + `FORMAT_META`, optional `SAFE_ZONES`
  entry. Composer picks the landscape vs stacked branch by aspect.
* **New copy rule** → `FORBIDDEN_TERMS` (+ suggestion in
  `FORBIDDEN_TERM_SUGGESTIONS`) and a parametrised case in
  `tests/test_compliance_rules.py`.
* **New CV check** → implement in `validator.py`, call it from
  `_post_composition_checks` with a `_check(...)` evidence row, add a test.
* **New endpoint** → `main.py`; CPU work goes through `run_in_threadpool`;
  uploads through `_read_image`; add a contract test in `tests/test_api.py`.

## 7. Known constraints

* Stable Diffusion needs the AI requirements and ideally a GPU; on CPU the
  mood/palette gradient engine is used (identical compliance path).
* `backend/packshot_classifier.pth` (44 MB) ships in git; without torch the
  pipeline falls back to keyword alcohol detection and reports `unknown`.
* The frontend image editor (`ImageEditorModal.jsx`) is canvas-based and
  intentionally dependency-free; it is the largest component and is left as is.
* MongoDB is optional. Without it: anonymous generation works; accounts,
  palettes and the gallery return 503 with a clear message.
