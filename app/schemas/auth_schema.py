from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.user_schema import UserOut


class LoginRequest(BaseModel):
    phone: str = Field(..., description="E.164 phone number, e.g. +919999000001")


class LoginResponse(BaseModel):
    otp_sent: bool = True
    # Returned in dev only. Field is omitted in production responses so
    # clients never depend on it.
    dev_otp: str | None = None
    expires_in_seconds: int


class VerifyRequest(BaseModel):
    phone: str
    otp: str = Field(..., min_length=4, max_length=8)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserOut
