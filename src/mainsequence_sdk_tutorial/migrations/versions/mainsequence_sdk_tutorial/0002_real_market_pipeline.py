"""Add real market bars and derived market metrics.

Revision ID: 0002
Revises: 0001
Create Date: 2026-08-11 00:00:00.000000
"""

from collections.abc import Sequence

from alembic import op

from mainsequence_sdk_tutorial.models import DailyMarketBarStorage, DailyMarketMetricStorage

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    DailyMarketBarStorage.__table__.create(bind)
    DailyMarketMetricStorage.__table__.create(bind)


def downgrade() -> None:
    bind = op.get_bind()
    DailyMarketMetricStorage.__table__.drop(bind)
    DailyMarketBarStorage.__table__.drop(bind)
