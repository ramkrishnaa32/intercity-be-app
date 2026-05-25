from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Declarative base shared by all ORM models.

    Import models here (or via ``app.db.base_models``) so Alembic's
    autogenerate can discover their metadata.
    """


# Imported for Alembic metadata side-effects. Keep at bottom to avoid
# circular imports when models reference Base above.
from app.models import booking, trip, user  # noqa: E402,F401
