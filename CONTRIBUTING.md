# Contributing to CREO

Thanks for helping make guideline-compliant retail creatives easier to build.

## Ground rules

1. **Compliance first.** Anything that touches `backend/compliance_rules.py`,
   `backend/validator.py` or `backend/composer.py` must keep every Appendix B
   rule enforced. Add a test in `backend/tests/` for each rule you change.
2. **The pipeline never crashes.** Optional dependencies (Stable Diffusion,
   rembg, PyTorch) must degrade gracefully. Guard imports, fall back, log.
3. **One source of truth.** Allowed Tesco tags, CTA texts and value-tile types
   live in `compliance_rules.py` and are served to the UI by `GET /rules`.
   Never hard-code them in the frontend.

## Development setup

```bash
make install          # backend core deps + frontend deps
make install-ai       # optional: torch, diffusers, rembg
make dev-backend      # http://localhost:8000/docs
make dev-frontend     # http://localhost:5173
```

## Before you open a pull request

```bash
make lint             # ruff + eslint
make test             # pytest + vitest
```

CI runs the same commands plus a Docker build and a security scan.

## Commit style

Conventional commits: `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`.
Keep the subject under 72 characters and explain *why* in the body when the
change is not obvious.
