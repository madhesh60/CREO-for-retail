"""
auth.py - Password hashing and JWT bearer authentication.

`get_current_user` is the strict dependency (401 when missing/invalid);
`get_optional_user` lets mixed endpoints such as /generate-images work for
anonymous visitors while unlocking the cloud gallery for signed-in users.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext

from config import settings
from database import db
from models import UserModel

logger = logging.getLogger(__name__)

ALGORITHM = "HS256"

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login", auto_error=False)

_CREDENTIALS_EXCEPTION = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except ValueError:
        return False


def get_password_hash(password: str) -> str:
    # bcrypt silently ignores bytes beyond 72; reject early so users are not surprised.
    if len(password.encode("utf-8")) > 72:
        raise ValueError("Password must be at most 72 bytes.")
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    )
    to_encode.update({"exp": expire, "iat": datetime.now(timezone.utc)})
    return jwt.encode(to_encode, settings.secret_key, algorithm=ALGORITHM)


def decode_token(token: str) -> Optional[str]:
    """Return the subject (email) of a valid token, or None."""
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    except JWTError:
        return None
    subject = payload.get("sub")
    return subject if isinstance(subject, str) and subject else None


async def _load_user(email: str) -> Optional[UserModel]:
    user = await db.users.find_one({"email": email})
    return UserModel(**user) if user else None


async def get_current_user(token: Optional[str] = Depends(oauth2_scheme)) -> UserModel:
    if not token:
        raise _CREDENTIALS_EXCEPTION
    email = decode_token(token)
    if email is None:
        raise _CREDENTIALS_EXCEPTION
    try:
        user = await _load_user(email)
    except Exception as exc:  # noqa: BLE001 - database outage must not look like a bad token
        logger.error("User lookup failed: %s", exc)
        raise HTTPException(status_code=503, detail="Account service temporarily unavailable.")
    if user is None:
        raise _CREDENTIALS_EXCEPTION
    return user


async def get_optional_user(token: Optional[str] = Depends(oauth2_scheme)) -> Optional[UserModel]:
    """Like get_current_user but returns None instead of raising."""
    if not token:
        return None
    email = decode_token(token)
    if email is None:
        return None
    try:
        return await _load_user(email)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Optional auth skipped, database unavailable: %s", exc)
        return None
