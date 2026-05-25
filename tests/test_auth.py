"""Auth flow + protected-route tests.

Requires the local PostGIS container; skipped otherwise so the suite can
run in environments without a DB.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.db import SessionLocal, engine
from app.services import otp_service


def _db_reachable() -> bool:
    try:
        with engine.connect() as c:
            c.execute(text("SELECT 1"))
        return True
    except OperationalError:
        return False


pytestmark = pytest.mark.skipif(
    not _db_reachable(),
    reason="Local PostGIS not reachable on configured DATABASE_URL",
)


@pytest.fixture(autouse=True)
def _clean_db():
    session = SessionLocal()
    session.execute(text("TRUNCATE bookings, trips, users RESTART IDENTITY CASCADE"))
    session.commit()
    session.close()
    yield


def _login_and_verify(client: TestClient, phone: str) -> dict:
    r = client.post("/auth/login", json={"phone": phone})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["otp_sent"] is True
    assert body["dev_otp"] == otp_service.DEV_OTP  # exposed in dev only

    r = client.post("/auth/verify", json={"phone": phone, "otp": body["dev_otp"]})
    assert r.status_code == 200, r.text
    return r.json()


def test_login_validates_phone(client: TestClient):
    r = client.post("/auth/login", json={"phone": "not-a-phone"})
    assert r.status_code == 400
    assert "invalid phone" in r.json()["detail"]


def test_full_login_verify_flow_creates_user(client: TestClient):
    body = _login_and_verify(client, "+919999000001")
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["phone"] == "+919999000001"
    assert body["user"]["verified"] is True
    assert body["user"]["is_driver"] is False


def test_verify_wrong_otp_rejected(client: TestClient):
    phone = "+919999000002"
    client.post("/auth/login", json={"phone": phone})
    r = client.post("/auth/verify", json={"phone": phone, "otp": "000000"})
    assert r.status_code == 401
    assert r.json()["detail"] == "otp_mismatch"


def test_verify_without_login_rejected(client: TestClient):
    r = client.post(
        "/auth/verify", json={"phone": "+919999000003", "otp": "123456"}
    )
    assert r.status_code == 401
    assert r.json()["detail"] == "no_otp_requested"


def test_otp_is_single_use(client: TestClient):
    phone = "+919999000004"
    _login_and_verify(client, phone)
    # Second verify should fail — OTP was consumed.
    r = client.post("/auth/verify", json={"phone": phone, "otp": otp_service.DEV_OTP})
    assert r.status_code == 401
    assert r.json()["detail"] == "no_otp_requested"


def test_users_me_requires_token(client: TestClient):
    r = client.get("/users/me")
    assert r.status_code == 401
    assert r.json()["detail"] == "missing_token"


def test_users_me_rejects_bad_token(client: TestClient):
    r = client.get("/users/me", headers={"Authorization": "Bearer not.a.real.jwt"})
    assert r.status_code == 401
    assert r.json()["detail"].startswith("invalid_token")


def test_users_me_returns_current_user(client: TestClient):
    body = _login_and_verify(client, "+919999000005")
    token = body["access_token"]
    r = client.get("/users/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200, r.text
    me = r.json()
    assert me["id"] == body["user"]["id"]
    assert me["phone"] == "+919999000005"


def test_users_me_update_persists(client: TestClient):
    body = _login_and_verify(client, "+919999000006")
    token = body["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    r = client.put("/users/me", json={"name": "Alice", "is_driver": True}, headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "Alice"
    assert r.json()["is_driver"] is True

    r = client.get("/users/me", headers=headers)
    assert r.json()["name"] == "Alice"
    assert r.json()["is_driver"] is True


def test_repeat_login_for_existing_user_keeps_id(client: TestClient):
    body1 = _login_and_verify(client, "+919999000007")
    body2 = _login_and_verify(client, "+919999000007")
    assert body1["user"]["id"] == body2["user"]["id"]
