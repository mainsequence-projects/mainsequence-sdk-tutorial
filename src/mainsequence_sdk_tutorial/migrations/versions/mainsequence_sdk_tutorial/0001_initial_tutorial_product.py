"""Create the tutorial Asset and DailyPrice tables.

Revision ID: 0001
Revises:
Create Date: 2026-08-10 00:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

from mainsequence_sdk_tutorial.models import Asset, DailyPriceStorage

revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    Asset.__table__.create(bind)
    DailyPriceStorage.__table__.create(bind)


def downgrade() -> None:
    bind = op.get_bind()
    DailyPriceStorage.__table__.drop(bind)
    Asset.__table__.drop(bind)
