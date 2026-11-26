# syntax=docker/dockerfile:1.6
# ---------------------------------------------------------------------------
# CREO backend image
#   default target  -> core (classical CV + gradient engine, ~600 MB)
#   --build-arg INSTALL_AI=true -> adds CPU PyTorch, rembg, diffusers (~3 GB)
# ---------------------------------------------------------------------------
FROM python:3.10-slim-bookworm AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    CREO_ENV=production \
    GENERATED_DIR=/data/generated

# libgomp: scikit-learn / onnxruntime; curl: container healthcheck
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgomp1 curl \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt requirements-ai.txt ./
ARG INSTALL_AI=false
RUN pip install -r requirements.txt \
 && if [ "$INSTALL_AI" = "true" ]; then \
      pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu \
      && pip install -r requirements-ai.txt ; \
    fi

COPY . .

# Run as an unprivileged user; generated images live on a writable volume.
RUN useradd --create-home --uid 10001 creo \
 && mkdir -p /data/generated \
 && chown -R creo:creo /app /data
USER creo

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
  CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--timeout-keep-alive", "75"]
