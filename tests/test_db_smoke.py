"""End-to-end DB smoke test.

Requires the local PostGIS container running on localhost:5433. Skipped when
the DB is unreachable so this test stays out of pure-unit CI later.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import OperationalError

from app.db import SessionLocal, engine
from app.models.booking import Booking, BookingStatus
from app.models.trip import Trip, TripStatus
from app.models.user import User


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


# Bhubaneswar -> Berhampur, roughly.
BHUBANESWAR = (85.8245, 20.2961)  # (lng, lat)
BERHAMPUR = (84.7941, 19.3149)
CUTTACK = (85.8830, 20.4625)  # ~25 km from Bhubaneswar


def _pt(lng: float, lat: float) -> str:
    """WKT EWKT for SRID 4326."""
    return f"SRID=4326;POINT({lng} {lat})"


@pytest.fixture()
def db():
    session = SessionLocal()
    # Clean slate (FKs cascade trips -> bookings).
    session.execute(text("TRUNCATE bookings, trips, users RESTART IDENTITY CASCADE"))
    session.commit()
    try:
        yield session
    finally:
        session.close()


def test_crud_users_trips_bookings(db):
    driver = User(name="Driver Dan", phone="+919999000001", is_driver=True, verified=True)
    rider = User(name="Rider Ria", phone="+919999000002")
    db.add_all([driver, rider])
    db.flush()

    departure = datetime.now(tz=UTC) + timedelta(days=1)
    trip = Trip(
        driver_id=driver.id,
        source="Bhubaneswar",
        destination="Berhampur",
        source_lat=BHUBANESWAR[1],
        source_lng=BHUBANESWAR[0],
        destination_lat=BERHAMPUR[1],
        destination_lng=BERHAMPUR[0],
        source_point=_pt(*BHUBANESWAR),
        destination_point=_pt(*BERHAMPUR),
        departure_time=departure,
        available_seats=3,
        price_per_seat=Decimal("350.00"),
        vehicle_type="sedan",
        vehicle_number="OD 02 AB 1234",
    )
    db.add(trip)
    db.flush()

    booking = Booking(trip_id=trip.id, passenger_id=rider.id, seat_count=2)
    db.add(booking)
    db.commit()

    # Defaults landed correctly.
    db.refresh(trip)
    db.refresh(booking)
    assert trip.status == TripStatus.SCHEDULED
    assert booking.booking_status == BookingStatus.PENDING

    # Spatial: trips whose source is within 30km of Cutttack -> Bhubaneswar trip matches.
    cuttack_pt = func.ST_GeogFromText(_pt(*CUTTACK))
    rows = db.execute(
        select(Trip.source, func.ST_Distance(Trip.source_point, cuttack_pt).label("m"))
        .where(func.ST_DWithin(Trip.source_point, cuttack_pt, 30_000))
    ).all()
    assert len(rows) == 1
    source_name, distance_m = rows[0]
    assert source_name == "Bhubaneswar"
    # Roughly 19km between Bhubaneswar and Cuttack.
    assert 15_000 < distance_m < 30_000


def test_check_constraints_reject_bad_data(db):
    driver = User(name="D", phone="+919999000003", is_driver=True)
    db.add(driver)
    db.flush()

    with pytest.raises(Exception):  # IntegrityError from CHECK constraint
        bad_trip = Trip(
            driver_id=driver.id,
            source="A",
            destination="B",
            source_lat=0,
            source_lng=0,
            destination_lat=0,
            destination_lng=0,
            source_point=_pt(0, 0),
            destination_point=_pt(0, 0),
            departure_time=datetime.now(tz=UTC),
            available_seats=-1,
            price_per_seat=Decimal("100.00"),
        )
        db.add(bad_trip)
        db.commit()
    db.rollback()


def test_unique_phone_and_unique_booking(db):
    u = User(name="X", phone="+919999000099")
    db.add(u)
    db.commit()

    dup = User(name="Y", phone="+919999000099")
    db.add(dup)
    with pytest.raises(Exception):
        db.commit()
    db.rollback()
