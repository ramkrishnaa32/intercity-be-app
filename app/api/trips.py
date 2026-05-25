from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.data import cities
from app.db import get_db
from app.models.user import User
from app.schemas.trip_schema import (
    CitiesResponse,
    TripCreate,
    TripDriver,
    TripOut,
    TripSearchResults,
)
from app.services import trip_service

router = APIRouter()


def _serialize(trip, seats_booked: int) -> TripOut:
    return TripOut(
        id=trip.id,
        driver=TripDriver.model_validate(trip.driver),
        source=trip.source,
        destination=trip.destination,
        source_lat=trip.source_lat,
        source_lng=trip.source_lng,
        destination_lat=trip.destination_lat,
        destination_lng=trip.destination_lng,
        departure_time=trip.departure_time,
        available_seats=trip.available_seats,
        seats_booked=seats_booked,
        price_per_seat=trip.price_per_seat,
        vehicle_type=trip.vehicle_type,
        vehicle_number=trip.vehicle_number,
        status=trip.status.value if hasattr(trip.status, "value") else str(trip.status),
        created_at=trip.created_at,
    )


@router.get("/cities", response_model=CitiesResponse)
def list_cities() -> CitiesResponse:
    """Cities the FE may offer in source/destination pickers."""
    return CitiesResponse(cities=cities.names())


@router.post("", response_model=TripOut, status_code=status.HTTP_201_CREATED)
def create_trip(
    payload: TripCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TripOut:
    try:
        trip = trip_service.create_trip(db, driver=current_user, payload=payload)
    except trip_service.TripServiceError as exc:
        raise HTTPException(status_code=400, detail=exc.code) from exc
    # A brand-new trip has no bookings yet.
    return _serialize(trip, seats_booked=0)


@router.get("/search", response_model=TripSearchResults)
def search_trips(
    source: str | None = Query(default=None, max_length=255),
    destination: str | None = Query(default=None, max_length=255),
    on_date: date | None = Query(default=None, alias="date"),
    only_with_seats: bool = Query(default=True),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> TripSearchResults:
    pairs = trip_service.search_trips(
        db,
        source=source,
        destination=destination,
        on_date=on_date,
        only_with_seats=only_with_seats,
        limit=limit,
    )
    return TripSearchResults(
        results=[_serialize(t, b) for t, b in pairs],
        total=len(pairs),
    )


@router.get("/{trip_id}", response_model=TripOut)
def get_trip(trip_id: UUID, db: Session = Depends(get_db)) -> TripOut:
    trip = trip_service.get_trip(db, trip_id)
    if trip is None:
        raise HTTPException(status_code=404, detail="trip_not_found")
    booked = trip_service.seats_booked_for(db, trip.id)
    return _serialize(trip, booked)
