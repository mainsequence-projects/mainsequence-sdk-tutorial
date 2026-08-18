"""Add the tutorial's application-owned user profile.

Revision ID: 0003
Revises: 0002
Create Date: 2026-08-17 19:02:03.832357

"""

from collections.abc import Sequence

from alembic import op

from mainsequence_sdk_tutorial.models import TutorialUserProfile

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    TutorialUserProfile.__table__.create(bind)


def downgrade() -> None:
    bind = op.get_bind()
    TutorialUserProfile.__table__.drop(bind)
