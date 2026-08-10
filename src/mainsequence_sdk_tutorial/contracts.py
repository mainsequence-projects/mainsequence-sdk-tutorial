"""Canonical identities and deterministic sample data for the whole tutorial."""

from __future__ import annotations

import datetime
import uuid
from dataclasses import dataclass

from mainsequence.meta_tables import schema_table_name

PROJECT_NAME = "mainsequence-sdk-tutorial"
EXPECTED_PROJECT_UID = "6ef49578-7630-45a9-b968-5f00fb8f1ff9"
PROJECT_TABLE_APP = "mainsequence_sdk_tutorial"
METATABLE_NAMESPACE = "mainsequence-sdk-tutorial"

ASSET_TABLE_NAME = schema_table_name(PROJECT_TABLE_APP, "asset")
DAILY_PRICE_TABLE_NAME = schema_table_name(PROJECT_TABLE_APP, "daily_price")
ALEMBIC_VERSION_TABLE_NAME = schema_table_name(PROJECT_TABLE_APP, "alembic_version")

# Alembic-managed provider tables use their stable SQLAlchemy table names as
# catalog identifiers. Keep consumers on these aliases instead of reconstructing
# the physical naming convention independently.
ASSET_TABLE_IDENTIFIER = ASSET_TABLE_NAME
DAILY_PRICE_TABLE_IDENTIFIER = DAILY_PRICE_TABLE_NAME
ALEMBIC_VERSION_IDENTIFIER = "mainsequence_sdk_tutorial.alembic_version"

MIGRATION_PROVIDER = "mainsequence_sdk_tutorial.migrations:migration"
JOB_NAME = "MainSequence SDK Tutorial - Daily Price Update"
JOB_ENTRYPOINT = "scripts/daily_price_launcher.py"
FASTAPI_ENTRYPOINT = "src/apis/tutorial_api/main.py"
DASHBOARD_ENTRYPOINT = "dashboards/tutorial_price_dashboard/app.py"


@dataclass(frozen=True)
class TutorialAsset:
    uid: uuid.UUID
    identifier: str
    display_name: str


@dataclass(frozen=True)
class DailyPriceObservation:
    time_index: datetime.datetime
    asset_identifier: str
    close: float


TUTORIAL_ASSET_A = TutorialAsset(
    uid=uuid.UUID("00000000-0000-4000-8000-00000000000a"),
    identifier="TUTORIAL_ASSET_A",
    display_name="Tutorial Asset A",
)
TUTORIAL_ASSET_B = TutorialAsset(
    uid=uuid.UUID("00000000-0000-4000-8000-00000000000b"),
    identifier="TUTORIAL_ASSET_B",
    display_name="Tutorial Asset B",
)
TUTORIAL_ASSETS = (TUTORIAL_ASSET_A, TUTORIAL_ASSET_B)

TUTORIAL_START = datetime.datetime(2026, 1, 5, tzinfo=datetime.UTC)
TUTORIAL_END = datetime.datetime(2026, 1, 6, tzinfo=datetime.UTC)
TUTORIAL_PRICES = (
    DailyPriceObservation(TUTORIAL_START, TUTORIAL_ASSET_A.identifier, 100.0),
    DailyPriceObservation(TUTORIAL_START, TUTORIAL_ASSET_B.identifier, 200.0),
    DailyPriceObservation(TUTORIAL_END, TUTORIAL_ASSET_A.identifier, 101.5),
    DailyPriceObservation(TUTORIAL_END, TUTORIAL_ASSET_B.identifier, 198.5),
)
