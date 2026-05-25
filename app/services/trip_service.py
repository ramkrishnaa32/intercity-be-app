"""Business logic for trips.

Search is intentionally **text-only** at this stage (case-insensitive ILIKE
on source + destination, plus a calendar-date filter). The PostGIS columns
are populated on create so we can swap to ``ST_DWithin``-based search
later without a migration.
"""
from __future__ import annotations

from datetime import UTC, date, datetime, time
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.data import cities
from app.models.booking import Booking, BookingStatus
from app.models.trip import Trip, TripStatus
from app.models.user import User
from app.schemas.trip_schema import TripCreate


class TripServiceError(Exception):
    """Raised for invariant violations that should map to 4xx responses."""

    def __init__(self, code: str, message: str | None = None):
        super().__init__(message or code)
        self.code = code


def _wkt_point(lng: float, lat: float) -> str:
    return f"SRID=4326;POINT({lng} {lat})"


def create_trip(db: Session, *, driver: User, payload: TripCreate) -> Trip:
    src = cities.lookup(payload.source)
    dst = cities.lookup(payload.destination)
    if src is None:
        raise TripServiceError("unknown_source_city")
    if dst is None:
        raise TripServiceError("unknown_destination_city")
    if payload.source.strip().lower() == payload.destination.strip().lower():
        raise TripServiceError("source_equals_destination")

    if payload.departure_time.tzinfo is None:
        # Treat naïve datetimes as UTC. Clients should send aware datetimes.
        departure = payload.departure_time.replace(tzinfo=UTC)
    else:
        departure = payload.departure_time
    if departure <= datetime.now(tz=UTC):
        raise TripServiceError("departure_in_past")

    # Auto-promote: posting a trip implies you're a driver.
    if not driver.is_driver:
        driver.is_driver = True

    trip = Trip(
        driver_id=driver.id,
        source=payload.source.strip(),
        destination=payload.destination.strip(),
        source_lat=src.lat,
        source_lng=src.lng,
        destination_lat=dst.lat,
        destination_lng=dst.lng,
        source_point=_wkt_point(src.lng, src.lat),
        destination_point=_wkt_point(dst.lng, dst.lat),
        departure_time=departure,
        available_seats=payload.available_seats,
        price_per_seat=Decimal(payload.price_per_seat),
        vehicle_type=payload.vehicle_type,
        vehicle_number=payload.vehicle_number,
        status=TripStatus.SCHEDULED,
    )
    db.add(trip)
    db.commit()
    db.refresh(trip)
    return trip


def get_trip(db: Session, trip_id: UUID) -> Trip | None:
    stmt = (
        select(Trip)
        .options(selectinload(Trip.driver))
        .where(Trip.id == trip_id)
    )
    return db.execute(stmt).scalar_one_or_none()


def _seats_booked_subquery(db: Session):
    """Number of seats with non-cancelled bookings per trip."""
    return (
        select(
            Booking.trip_id.label("trip_id"),
            func.coalesce(func.sum(Booking.seat_count), 0).label("booked"),
        )
        .where(Booking.booking_status != BookingStatus.CANCELLED)
        .group_by(Booking.trip_id)
        .subquery()
    )


def search_trips(
    db: Session,
    *,
    source: str | None = None,
    destination: str | None = None,
    on_date: date | None = None,
    only_with_seats: bool = True,
    limit: int = 50,
) -> list[tuple[Trip, int]]:
    """Return ``(trip, seats_booked)`` pairs matching the filters.

    Match rules:
      * ``source`` / ``destination``: case-insensitive substring (ILIKE).
        ``None`` means "any".
      * ``on_date``: keeps trips whose ``departure_time`` falls on that
        calendar day in UTC.
      * Only trips with ``status = SCHEDULED`` are returned.
      * If ``only_with_seats`` is true (default), trips with no remaining
        seats are filtered out.
    """
    booked_sq = _seats_booked_subquery(db)

    stmt = (
        select(Trip, func.coalesce(booked_sq.c.booked, 0).label("booked"))
        .outerjoin(booked_sq, booked_sq.c.trip_id == Trip.id)
        .options(selectinload(Trip.driver))
        .where(Trip.status == TripStatus.SCHEDULED)
        .order_by(Trip.departure_time.asc())
        .limit(limit)
    )

    if source:
        stmt = stmt.where(Trip.source.ilike(f"%{source.strip()}%"))
    if destination:
        stmt = stmt.where(Trip.destination.ilike(f"%{destination.strip()}%"))

    if on_date is not None:
        start = datetime.combine(on_date, time.min, tzinfo=UTC)
        end = datetime.combine(on_date, time.max, tzinfo=UTC)
        stmt = stmt.where(Trip.departure_time >= start, Trip.departure_time <= end)

    if only_with_seats:
        stmt = stmt.where(
            Trip.available_seats - func.coalesce(booked_sq.c.booked, 0) > 0
        )

    rows = db.execute(stmt).all()
    return [(trip, int(booked)) for trip, booked in rows]


def seats_booked_for(db: Session, trip_id: UUID) -> int:
    stmt = (
        select(func.coalesce(func.sum(Booking.seat_count), 0))
        .where(
            Booking.trip_id == trip_id,
            Booking.booking_status != BookingStatus.CANCELLED,
        )
    )
    return int(db.execute(stmt).scalar() or 0)
