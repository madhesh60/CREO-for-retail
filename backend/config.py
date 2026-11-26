"""
config.py - Central runtime configuration for the CREO backend.

Twelve-factor style: every tunable comes from the environment (optionally via a
`.env` file in `backend/` or the repository root). Each setting has a safe
development default so `uvicorn main:app` works with zero configuration; only
`SECRET_KEY` must be set explicitly when `CREO_ENV=production`.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - python-dotenv is in requirements.txt

    def load_dotenv(*_args, **_kwargs):
        return False


BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent

# joblib/loky (used by scikit-learn's KMeans) probes physical cores with a
# subprocess that is missing on some Windows images; pin the count to avoid noise.
os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 1))

# backend/.env takes precedence over the repo-root .env used by docker-compose.
load_dotenv(BASE_DIR / ".env")
load_dotenv(REPO_ROOT / ".env")

DEFAULT_SECRET_KEY = "change-me-in-production"


def _env(name: str, default: str | None = None, *aliases: str) -> str | None:
    """Read an environment variable, honouring legacy alias names."""
    for key in (name, *aliases):
        value = os.getenv(key)
        if value is not None and value.strip() != "":
            return value.strip()
    return default


def _env_bool(name: str, default: bool = False) -> bool:
    value = _env(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    value = _env(name)
    try:
        return int(value) if value is not None else default
    except ValueError:
        return default


def _env_list(name: str, default: list[str]) -> list[str]:
    value = _env(name)
    if value is None:
        return default
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    """Immutable snapshot of the process configuration."""

    env: str = "development"
    app_name: str = "CREO - AI Retail Creative Studio"
    version: str = "1.0.0"

    secret_key: str = DEFAULT_SECRET_KEY
    access_token_expire_minutes: int = 300

    mongo_url: str = "mongodb://localhost:27017"
    mongo_db_name: str = "creo"

    cors_origins: list[str] = field(
        default_factory=lambda: ["http://localhost:5173", "http://localhost:3000"]
    )
    public_base_url: str | None = None
    generated_dir: Path = BASE_DIR / "assets" / "generated"
    max_upload_mb: int = 15

    sd_mode: str = "auto"  # auto | on | off
    disable_rembg: bool = False
    warmup: bool = True
    log_level: str = "INFO"

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def sd_enabled(self) -> bool:
        return self.sd_mode in {"auto", "on"}

    def runtime_warnings(self) -> list[str]:
        """Non-fatal configuration smells, logged at startup."""
        warnings = []
        if self.secret_key == DEFAULT_SECRET_KEY:
            warnings.append("SECRET_KEY is the development default; set a strong value.")
        if "*" in self.cors_origins:
            warnings.append("CORS_ORIGINS allows every origin; restrict it outside demos.")
        return warnings

    def validate_for_runtime(self) -> None:
        """Refuse to start in production with insecure defaults."""
        if self.is_production and self.secret_key == DEFAULT_SECRET_KEY:
            raise RuntimeError(
                "Refusing to start: SECRET_KEY must be set when CREO_ENV=production."
            )


def load_settings() -> Settings:
    generated = Path(_env("GENERATED_DIR", "assets/generated"))
    if not generated.is_absolute():
        generated = BASE_DIR / generated

    return Settings(
        env=_env("CREO_ENV", "development").lower(),
        secret_key=_env("SECRET_KEY", DEFAULT_SECRET_KEY),
        access_token_expire_minutes=_env_int("ACCESS_TOKEN_EXPIRE_MINUTES", 300),
        # MONGODB_URL kept as an alias for older compose files / docs.
        mongo_url=_env("MONGO_URL", "mongodb://localhost:27017", "MONGODB_URL"),
        mongo_db_name=_env("MONGO_DB_NAME", "creo"),
        cors_origins=_env_list("CORS_ORIGINS", ["http://localhost:5173", "http://localhost:3000"]),
        public_base_url=_env("PUBLIC_BASE_URL"),
        generated_dir=generated,
        max_upload_mb=_env_int("MAX_UPLOAD_MB", 15),
        sd_mode=_env("CREO_SD_MODE", "auto").lower(),
        disable_rembg=_env_bool("CREO_DISABLE_REMBG", False),
        warmup=_env_bool("CREO_WARMUP", True),
        log_level=_env("LOG_LEVEL", "INFO").upper(),
    )


settings = load_settings()


def configure_logging(level: str | None = None) -> None:
    """Uniform, timestamped log format for every module (`logging.getLogger(__name__)`)."""
    logging.basicConfig(
        level=getattr(logging, (level or settings.log_level), logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )
    # Third-party chatter we never need at INFO.
    for noisy in ("PIL", "urllib3", "httpx", "pymongo", "motor"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
