"""enable postgis extension

Revision ID: 0001_enable_postgis
Revises:
Create Date: 2026-05-25 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0001_enable_postgis"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")


def downgrade() -> None:
    # Intentionally a no-op: dropping PostGIS would nuke spatial_ref_sys and
    # any geography columns. Operators should drop the DB if they truly want
    # to remove the extension.
    pass
