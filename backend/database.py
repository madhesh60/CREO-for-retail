"""
database.py - MongoDB access via Motor (async).

The client is created lazily on first use so importing the app never requires a
running database. Only authentication, saved colour palettes and the cloud
gallery touch MongoDB; the creative pipeline is fully database-free.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from config import settings

logger = logging.getLogger(__name__)

_client = None


def get_client():
    """Return the shared Motor client, creating it on first call."""
    global _client
    if _client is None:
        from motor.motor_asyncio import AsyncIOMotorClient

        _client = AsyncIOMotorClient(
            settings.mongo_url,
            serverSelectionTimeoutMS=3000,
            connectTimeoutMS=3000,
            uuidRepresentation="standard",
        )
    return _client


class _LazyDatabase:
    """Proxy so modules can write `db.users` without connecting at import time."""

    def __getattr__(self, name: str) -> Any:
        return getattr(get_client()[settings.mongo_db_name], name)

    def __getitem__(self, name: str) -> Any:
        return get_client()[settings.mongo_db_name][name]


db = _LazyDatabase()


async def ping_database(timeout: float = 2.0) -> dict:
    """Health-check helper: never raises, returns {"ok": bool, "error": str | None}."""
    try:
        await asyncio.wait_for(get_client().admin.command("ping"), timeout=timeout)
        return {"ok": True, "error": None}
    except Exception as exc:  # noqa: BLE001 - health checks must swallow everything
        return {"ok": False, "error": exc.__class__.__name__}


async def ensure_indexes() -> bool:
    """Create the indexes the app relies on. Returns False if the DB is unreachable."""
    try:
        await db.users.create_index("email", unique=True)
        await db.images.create_index([("user_id", 1), ("created_at", -1)])
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "MongoDB not reachable at startup (%s). Auth features disabled until it is.", exc
        )
        return False
