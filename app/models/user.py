from sqlalchemy import Boolean, Float, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models._mixins import TimestampMixin, UUIDPrimaryKeyMixin


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"

    name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    phone: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    rating: Mapped[float] = mapped_column(Float, nullable=False, default=5.0)
    verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Role flag — keeps MVP single-table; split into driver_profiles later
    # if driver-specific fields grow (license, vehicle docs, KYC, ...).
    is_driver: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    def __repr__(self) -> str:
        return f"<User id={self.id} phone={self.phone}>"
