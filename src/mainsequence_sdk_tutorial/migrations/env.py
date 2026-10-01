"""Application-local Alembic environment delegated to the MetaTables helper."""

from __future__ import annotations

from metatables.migrations.env import run_mainsequence_alembic_env

from mainsequence_sdk_tutorial.migrations import migration

run_mainsequence_alembic_env(default_provider=migration)
