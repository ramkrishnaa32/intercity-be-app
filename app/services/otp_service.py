"""Dev OTP service.

For local development we don't actually send SMS. The OTP is always
``123456`` and is returned in the login response so the FE / curl flow
works without an SMS provider.

Replace the dev backend with MSG91 / Twilio / Firebase later; the public
API of this module (``send_otp``, ``verify_otp``) is intentionally narrow
so the swap is one file.
"""
from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass
from threading import Lock

from app.config import get_settings

logger = logging.getLogger(__name__)

DEV_OTP = "123456"
OTP_TTL_SECONDS = 5 * 60
_PHONE_RE = re.compile(r"^\+?[1-9]\d{7,14}$")  # E.164-ish; loose for dev.


class OtpError(Exception):
    """Raised when an OTP cannot be verified (expired, wrong, missing)."""


@dataclass(frozen=True)
class OtpChallenge:
    phone: str
    otp: str
    expires_at: float

    def is_expired(self, now: float | None = None) -> bool:
        return (now or time.time()) > self.expires_at


class _InMemoryStore:
    """Process-local OTP store. Fine for dev / single-replica MVP.

    Replace with Redis when you scale out — same interface.
    """

    def __init__(self) -> None:
        self._lock = Lock()
        self._by_phone: dict[str, OtpChallenge] = {}

    def put(self, challenge: OtpChallenge) -> None:
        with self._lock:
            self._by_phone[challenge.phone] = challenge

    def pop(self, phone: str) -> OtpChallenge | None:
        with self._lock:
            return self._by_phone.pop(phone, None)


_store = _InMemoryStore()


def normalize_phone(phone: str) -> str:
    phone = phone.strip().replace(" ", "").replace("-", "")
    if not _PHONE_RE.match(phone):
        raise ValueError(f"invalid phone format: {phone!r}")
    return phone


def send_otp(phone: str) -> OtpChallenge:
    """Issue a fresh OTP challenge for ``phone``.

    In dev mode the OTP is the constant ``DEV_OTP`` and is logged + returned
    by the API. In prod this would call out to an SMS provider and only
    return a challenge handle.
    """
    phone = normalize_phone(phone)
    challenge = OtpChallenge(
        phone=phone,
        otp=DEV_OTP,
        expires_at=time.time() + OTP_TTL_SECONDS,
    )
    _store.put(challenge)
    settings = get_settings()
    if settings.app_env != "production":
        logger.info("dev OTP for %s: %s (valid %ds)", phone, DEV_OTP, OTP_TTL_SECONDS)
    return challenge


def verify_otp(phone: str, otp: str) -> None:
    """Consume the stored OTP for ``phone``. Raises ``OtpError`` on mismatch.

    The challenge is single-use: a successful verification removes it from
    the store. A failed one also removes it to prevent brute force (the
    caller must request a new OTP).
    """
    phone = normalize_phone(phone)
    challenge = _store.pop(phone)
    if challenge is None:
        raise OtpError("no_otp_requested")
    if challenge.is_expired():
        raise OtpError("otp_expired")
    if challenge.otp != otp:
        raise OtpError("otp_mismatch")


def is_dev_mode() -> bool:
    return get_settings().app_env != "production"
