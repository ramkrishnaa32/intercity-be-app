from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models.user import User
from app.schemas.auth_schema import (
    LoginRequest,
    LoginResponse,
    TokenResponse,
    VerifyRequest,
)
from app.schemas.user_schema import UserOut
from app.services import otp_service
from app.utils.security import create_access_token

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/login", response_model=LoginResponse, status_code=status.HTTP_200_OK)
def login(payload: LoginRequest) -> LoginResponse:
    """Request an OTP for ``phone``.

    In dev mode the OTP is the constant ``123456`` and is also echoed back
    in ``dev_otp`` to make local testing painless.
    """
    try:
        challenge = otp_service.send_otp(payload.phone)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return LoginResponse(
        otp_sent=True,
        dev_otp=challenge.otp if otp_service.is_dev_mode() else None,
        expires_in_seconds=otp_service.OTP_TTL_SECONDS,
    )


@router.post("/verify", response_model=TokenResponse, status_code=status.HTTP_200_OK)
def verify(payload: VerifyRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Verify an OTP and return a JWT.

    First successful verify for a phone implicitly creates the user.
    """
    try:
        phone = otp_service.normalize_phone(payload.phone)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        otp_service.verify_otp(phone, payload.otp)
    except otp_service.OtpError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    user = db.query(User).filter(User.phone == phone).one_or_none()
    if user is None:
        user = User(phone=phone, verified=True)
        db.add(user)
        db.commit()
        db.refresh(user)
    elif not user.verified:
        user.verified = True
        db.commit()
        db.refresh(user)

    settings = get_settings()
    token = create_access_token(user.id)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.jwt_expire_minutes,
        user=UserOut.model_validate(user),
    )
