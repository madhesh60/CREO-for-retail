"""
models.py - Pydantic schemas for accounts, tokens and API payloads.
"""

from __future__ import annotations

import re
from typing import Annotated, List, Optional

from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field, field_validator

# MongoDB ObjectId -> str so documents serialise cleanly.
PyObjectId = Annotated[str, BeforeValidator(str)]

HEX_COLOUR = re.compile(r"^#[0-9a-fA-F]{6}$")


class UserModel(BaseModel):
    """Internal representation (includes the password hash). Never return directly."""

    model_config = ConfigDict(populate_by_name=True, arbitrary_types_allowed=True)

    id: Optional[PyObjectId] = Field(alias="_id", default=None)
    email: EmailStr
    hashed_password: str
    colors: List[str] = Field(default_factory=list)


class UserPublic(BaseModel):
    """What the API exposes about an account."""

    id: Optional[str] = None
    email: EmailStr
    colors: List[str] = Field(default_factory=list)

    @classmethod
    def from_user(cls, user: UserModel) -> UserPublic:
        return cls(id=user.id, email=user.email, colors=list(user.colors))


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=72)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    email: Optional[str] = None


class ColourPayload(BaseModel):
    color: str

    @field_validator("color")
    @classmethod
    def _hex(cls, value: str) -> str:
        value = value.strip()
        if not HEX_COLOUR.match(value):
            raise ValueError("Colour must be a 6-digit hex value like #00539F")
        return value.lower()


class ColoursResponse(BaseModel):
    colors: List[str]
