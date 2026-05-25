from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.user_schema import UserOut


class TripDriver(BaseModel):
    """Lean driver projection embedded in trip responses."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str | None
    phone: str
    rating: float


class TripCreate(BaseModel):
    source: str = Field(..., min_length=1, max_length=255)
    destination: str = Field(..., min_length=1, max_length=255)
    departure_time: datetime
    available_seats: int = Field(..., ge=1, le=8)
    price_per_seat: Decimal = Field(..., ge=0, decimal_places=2)
    vehicle_type: str | None = Field(default=None, max_length=50)
    vehicle_number: str | None = Field(default=None, max_length=50)

    @field_validator("source", "destination")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()


class TripOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    driver: TripDriver
    source: str
    destination: str
    source_lat: float
    source_lng: float
    destination_lat: float
    destination_lng: float
    departure_time: datetime
    available_seats: int
    seats_booked: int
    price_per_seat: Decimal
    vehicle_type: str | None
    vehicle_number: str | None
    status: str
    created_at: datetime


class TripSearchResults(BaseModel):
    results: list[TripOut]
    total: int


class CitiesResponse(BaseModel):
    cities: list[str]


__all__ = [
    "TripDriver",
    "TripCreate",
    "TripOut",
    "TripSearchResults",
    "CitiesResponse",
    "UserOut",  # re-exported for convenience
]
