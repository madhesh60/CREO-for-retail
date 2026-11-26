"""
gallery.py - Cloud gallery persistence and the collaborative review workflow.

A *batch* is one generation run (all formats) for a signed-in user. Files are
written to `settings.generated_dir` and served from /static; metadata lives in
MongoDB (`batches` collection). Reviewers move a batch through

    draft -> in_review -> approved | rejected

and leave threaded comments, which is the "collaborative creative review and
iterative editing" stretch goal from the brief.
"""

from __future__ import annotations

import base64
import logging
import uuid
from datetime import datetime, timezone
from typing import Callable, Optional

from campaign_pack import build_compliance_report
from config import settings
from database import db
from formats import FORMATS

logger = logging.getLogger(__name__)

REVIEW_STATUSES = ["draft", "in_review", "approved", "rejected"]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _serialise(doc: dict) -> dict:
    doc = dict(doc)
    if "_id" in doc:
        doc["_id"] = str(doc["_id"])
    return doc


def _public_spec(spec: dict) -> dict:
    hidden = {"sd_seed", "detected_mood", "is_alcohol"}
    return {k: v for k, v in (spec or {}).items() if k not in hidden}


async def save_batch(
    user, outputs: dict, spec: dict, url_for: Callable[[str], str], source: str = "manual"
) -> Optional[dict]:
    """Persist a generation run for the signed-in user. Returns the stored document or None."""
    validation = outputs.get("validation") or {}
    exported = [f for f in FORMATS if "png" in (outputs.get(f) or {})]
    if not exported:
        return None

    batch_id = uuid.uuid4().hex[:12]
    settings.generated_dir.mkdir(parents=True, exist_ok=True)

    items = []
    for fmt in exported:
        urls = {}
        for ext in ("png", "jpg"):
            filename = f"{user.id}_{batch_id}_{fmt}.{ext}"
            (settings.generated_dir / filename).write_bytes(base64.b64decode(outputs[fmt][ext]))
            urls[ext] = url_for(filename)
        items.append(
            {
                "format": fmt,
                "width": outputs[fmt].get("width"),
                "height": outputs[fmt].get("height"),
                "urls": urls,
                "sizes_kb": outputs[fmt].get("sizes_kb"),
                "design_score": (outputs[fmt].get("design") or {}).get("design_score"),
            }
        )

    doc = {
        "batch_id": batch_id,
        "user_id": str(user.id),
        "owner_email": user.email,
        "created_at": _now(),
        "updated_at": _now(),
        "source": source,
        "status": "draft",
        "spec": _public_spec(spec),
        "color": spec.get("background_color"),
        "mood": validation.get("mood"),
        "category": validation.get("category"),
        "design_score": validation.get("design_score"),
        "background_source": validation.get("background_source"),
        "items": items,
        "compliance_report": build_compliance_report(validation),
        "comments": [],
    }
    try:
        await db.batches.insert_one(doc)
    except Exception as exc:  # noqa: BLE001 - gallery persistence must never fail a generation
        logger.warning("Could not persist batch to MongoDB: %s", exc)
        return None
    return _serialise(doc)


async def list_batches(user_id: str, limit: int = 100) -> list[dict]:
    cursor = db.batches.find({"user_id": str(user_id)}, {"compliance_report": 0}).sort(
        "created_at", -1
    )
    return [_serialise(d) for d in await cursor.to_list(length=limit)]


async def get_batch(batch_id: str, user_id: Optional[str] = None) -> Optional[dict]:
    query: dict = {"batch_id": batch_id}
    if user_id is not None:
        query["user_id"] = str(user_id)
    doc = await db.batches.find_one(query)
    return _serialise(doc) if doc else None


async def set_status(batch_id: str, user_id: str, status: str, note: str = "") -> Optional[dict]:
    if status not in REVIEW_STATUSES:
        raise ValueError(f"status must be one of {REVIEW_STATUSES}")
    update = {"$set": {"status": status, "updated_at": _now()}}
    if note:
        update["$push"] = {
            "comments": {
                "id": uuid.uuid4().hex[:8],
                "author": "reviewer",
                "text": note,
                "kind": "status",
                "status": status,
                "created_at": _now(),
            }
        }
    result = await db.batches.find_one_and_update(
        {"batch_id": batch_id, "user_id": str(user_id)}, update, return_document=True
    )
    return _serialise(result) if result else None


async def add_comment(
    batch_id: str, author: str, text: str, user_id: Optional[str] = None
) -> Optional[dict]:
    comment = {
        "id": uuid.uuid4().hex[:8],
        "author": author,
        "text": text.strip(),
        "kind": "comment",
        "created_at": _now(),
    }
    query: dict = {"batch_id": batch_id}
    if user_id is not None:
        query["user_id"] = str(user_id)
    result = await db.batches.find_one_and_update(
        query,
        {"$push": {"comments": comment}, "$set": {"updated_at": _now()}},
        return_document=True,
    )
    return _serialise(result) if result else None


async def delete_batch(batch_id: str, user_id: str) -> bool:
    doc = await db.batches.find_one_and_delete({"batch_id": batch_id, "user_id": str(user_id)})
    if not doc:
        return False
    for item in doc.get("items", []):
        for ext in ("png", "jpg"):
            path = settings.generated_dir / f"{user_id}_{batch_id}_{item['format']}.{ext}"
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
    return True


def public_view(doc: dict) -> dict:
    """Read-only projection for share links (no owner identifiers)."""
    return {
        "batch_id": doc["batch_id"],
        "created_at": doc.get("created_at"),
        "status": doc.get("status"),
        "spec": doc.get("spec"),
        "mood": doc.get("mood"),
        "category": doc.get("category"),
        "design_score": doc.get("design_score"),
        "items": doc.get("items", []),
        "comments": doc.get("comments", []),
        "compliance_report": doc.get("compliance_report"),
    }
