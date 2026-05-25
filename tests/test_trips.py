"""Trips endpoints — create, search, detail."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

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
    not _db_reachable(), reason="Local PostGIS not reachable on DATABASE_URL"
)


@pytest.fixture(autouse=True)
def _clean_db():
    s = SessionLocal()
    s.execute(text("TRUNCATE bookings, trips, users RESTART IDENTITY CASCADE"))
    s.commit()
    s.close()
    yield


def _auth_headers(client: TestClient, phone: str) -> dict:
    client.post("/auth/login", json={"phone": phone})
    r = client.post("/auth/verify", json={"phone": phone, "otp": otp_service.DEV_OTP})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _create_trip_payload(**overrides) -> dict:
    base = {
        "source": "Bhubaneswar",
        "destination": "Berhampur",
        "departure_time": (datetime.now(tz=UTC) + timedelta(days=1)).isoformat(),
        "available_seats": 3,
        "price_per_seat": "350.00",
        "vehicle_type": "sedan",
        "vehicle_number": "OD 02 AB 1234",
    }
    base.update(overrides)
    return base


def test_list_cities(client: TestClient):
    r = client.get("/trips/cities")
    assert r.status_code == 200
    cities = r.json()["cities"]
    assert "Bhubaneswar" in cities
    assert "Berhampur" in cities
    assert len(cities) >= 5


def test_create_trip_requires_auth(client: TestClient):
    r = client.post("/trips", json=_create_trip_payload())
    assert r.status_code == 401


def test_create_trip_happy_path(client: TestClient):
    headers = _auth_headers(client, "+919999100001")
    r = client.post("/trips", json=_create_trip_payload(), headers=headers)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["source"] == "Bhubaneswar"
    assert body["destination"] == "Berhampur"
    assert body["available_seats"] == 3
    assert body["seats_booked"] == 0
    assert body["status"] == "scheduled"
    # Server-side filled lat/lng from the seed dict.
    assert 20.0 < body["source_lat"] < 20.6
    assert 84.5 < body["destination_lng"] < 85.0

    # Driver flag should have flipped to True.
    me = client.get("/users/me", headers=headers).json()
    assert me["is_driver"] is True


def test_create_rejects_unknown_city(client: TestClient):
    headers = _auth_headers(client, "+919999100002")
    payload = _create_trip_payload(source="Atlantis")
    r = client.post("/trips", json=payload, headers=headers)
    assert r.status_code == 400
    assert r.json()["detail"] == "unknown_source_city"


def test_create_rejects_same_source_destination(client: TestClient):
    headers = _auth_headers(client, "+919999100003")
    payload = _create_trip_payload(destination="Bhubaneswar")
    r = client.post("/trips", json=payload, headers=headers)
    assert r.status_code == 400
    assert r.json()["detail"] == "source_equals_destination"


def test_create_rejects_past_departure(client: TestClient):
    headers = _auth_headers(client, "+919999100004")
    past = (datetime.now(tz=UTC) - timedelta(hours=1)).isoformat()
    r = client.post(
        "/trips", json=_create_trip_payload(departure_time=past), headers=headers
    )
    assert r.status_code == 400
    assert r.json()["detail"] == "departure_in_past"


def test_create_rejects_zero_seats(client: TestClient):
    headers = _auth_headers(client, "+919999100005")
    r = client.post(
        "/trips", json=_create_trip_payload(available_seats=0), headers=headers
    )
    # Pydantic validation = 422
    assert r.status_code == 422


def test_search_filters_by_source_destination_and_date(client: TestClient):
    headers = _auth_headers(client, "+919999100010")
    # Two trips tomorrow, one trip the day after.
    tomorrow = datetime.now(tz=UTC) + timedelta(days=1)
    overmorrow = datetime.now(tz=UTC) + timedelta(days=2)

    client.post("/trips", json=_create_trip_payload(
        source="Bhubaneswar", destination="Berhampur",
        departure_time=tomorrow.isoformat()), headers=headers)
    client.post("/trips", json=_create_trip_payload(
        source="Cuttack", destination="Puri",
        departure_time=tomorrow.isoformat()), headers=headers)
    client.post("/trips", json=_create_trip_payload(
        source="Bhubaneswar", destination="Berhampur",
        departure_time=overmorrow.isoformat()), headers=headers)

    # All tomorrow trips
    r = client.get("/trips/search", params={"date": tomorrow.date().isoformat()})
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2

    # Bhubaneswar -> Berhampur only tomorrow
    r = client.get("/trips/search", params={
        "source": "Bhubaneswar",
        "destination": "Berhampur",
        "date": tomorrow.date().isoformat(),
    })
    body = r.json()
    assert body["total"] == 1
    assert body["results"][0]["source"] == "Bhubaneswar"
    assert body["results"][0]["destination"] == "Berhampur"

    # Search is case-insensitive substring
    r = client.get("/trips/search", params={"source": "bhuban"})
    body = r.json()
    assert body["total"] == 2


def test_search_is_public(client: TestClient):
    """No auth header should still work for search."""
    r = client.get("/trips/search")
    assert r.status_code == 200


def test_get_trip_detail(client: TestClient):
    headers = _auth_headers(client, "+919999100020")
    created = client.post("/trips", json=_create_trip_payload(), headers=headers).json()

    r = client.get(f"/trips/{created['id']}")
    assert r.status_code == 200
    detail = r.json()
    assert detail["id"] == created["id"]
    assert detail["driver"]["phone"] == "+919999100020"


def test_get_trip_404(client: TestClient):
    r = client.get("/trips/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404
    assert r.json()["detail"] == "trip_not_found"
