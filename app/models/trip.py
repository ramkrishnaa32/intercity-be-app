import enum
import uuid
from datetime import datetime

from geoalchemy2 import Geography
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models._mixins import TimestampMixin, UUIDPrimaryKeyMixin


class TripStatus(enum.StrEnum):
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Trip(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "trips"

    driver_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )

    # Human-readable place names (autocomplete results from Google Places).
    source: Mapped[str] = mapped_column(String(255), nullable=False)
    destination: Mapped[str] = mapped_column(String(255), nullable=False)

    # Denormalised lat/lng for cheap reads + simple clients.
    source_lat: Mapped[float] = mapped_column(Float, nullable=False)
    source_lng: Mapped[float] = mapped_column(Float, nullable=False)
    destination_lat: Mapped[float] = mapped_column(Float, nullable=False)
    destination_lng: Mapped[float] = mapped_column(Float, nullable=False)

    # PostGIS geography columns power proximity search (ST_DWithin, etc.).
    # SRID 4326 = WGS84 (standard lat/lng).
    source_point: Mapped[object] = mapped_column(
        Geography(geometry_type="POINT", srid=4326, spatial_index=True),
        nullable=False,
    )
    destination_point: Mapped[object] = mapped_column(
        Geography(geometry_type="POINT", srid=4326, spatial_index=True),
        nullable=False,
    )

    departure_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )
    available_seats: Mapped[int] = mapped_column(Integer, nullable=False)
    price_per_seat: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)

    vehicle_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    vehicle_number: Mapped[str | None] = mapped_column(String(50), nullable=True)

    status: Mapped[TripStatus] = mapped_column(
        Enum(TripStatus, name="trip_status"),
        nullable=False,
        default=TripStatus.SCHEDULED,
        index=True,
    )

    driver = relationship("User", lazy="joined")
    bookings = relationship(
        "Booking",
        back_populates="trip",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        CheckConstraint("available_seats >= 0", name="ck_trips_available_seats_nonneg"),
        CheckConstraint("price_per_seat >= 0", name="ck_trips_price_nonneg"),
    )

    def __repr__(self) -> str:
        return f"<Trip id={self.id} {self.source}->{self.destination} @ {self.departure_time}>"
