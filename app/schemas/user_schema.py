from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str | None
    phone: str
    rating: float
    verified: bool
    is_driver: bool
    created_at: datetime


class UserUpdate(BaseModel):
    """Self-service profile update. Phone is intentionally not editable here
    (re-verification via OTP would be required)."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    is_driver: bool | None = None
