"""Canonical identities shared by the tutorial's producers and consumers."""

from __future__ import annotations

import datetime
import hashlib
import re
import uuid
from dataclasses import dataclass

# Set this once in a new copy, before its first migration. Keep it on both branches.
CODE_REPOSITORY_NAME = "mainsequence-sdk-tutorial"
REFERENCE_NAME = "mainsequence-sdk-tutorial"
WATCH_SECRET = "TUTORIAL_JOB_WATCH_KEY"
# The maintainer teardown allowlist is deliberately independent of learner configuration.
EXPECTED_CODE_REPOSITORY_UID = "6ef49578-7630-45a9-b968-5f00fb8f1ff9"
EXPECTED_REPOSITORY = "github.com/mainsequence-projects/mainsequence-sdk-tutorial"


def repository_slug(name: str) -> str:
    """Keep short repository slugs readable without merging e.g. 'my_app' and 'my-app'."""
    if not name or name != name.strip() or not name.isprintable():
        raise ValueError("Set CODE_REPOSITORY_NAME to the exact registered name.")
    if (
        len(name) <= 46
        and re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", name)
        and not re.fullmatch(r"repo-.+-[0-9a-f]{12}", name)
    ):
        return name
    # Leave space for the table suffix and ledger identifier. Distinguish names that
    # would otherwise normalize to the same SQL prefix, including long common prefixes.
    slug = re.sub("[^a-z0-9]+", "-", name.lower()).strip("-") or "tutorial"
    suffix = hashlib.sha256(name.encode()).hexdigest()[:12]
    return f"repo-{slug[:28].rstrip('-')}-{suffix}"


def repository_namespace(name: str) -> str:
    """A portable SQL schema; keep the workflow slug and migration key separate."""
    namespace = repository_slug(name).replace("-", "_")
    reserved = {
        "public", "dbo", "metatables", "information_schema", "sys", "guest",
        "mysql", "performance_schema", "main", "temp",
    }
    if namespace in reserved or namespace.startswith(("pg_", "db_", "sqlite_", "timescaledb_")):
        return f"repo_{namespace[:28].rstrip('_')}_{hashlib.sha256(name.encode()).hexdigest()[:12]}"
    return namespace


def display_name(role: str, original: str) -> str:
    """Preserve existing deployed names; label every learner's copy by repository."""
    if CODE_REPOSITORY_NAME == REFERENCE_NAME:
        return original
    return f"{CODE_REPOSITORY_NAME} · {role}"


CODE_REPOSITORY_AGENT_NAME = display_name("Tutorial Helper", "MainSequence Tutorial Helper")
TUTORIAL_HELPER_KEY = "tutorial-harness-agent"
MARKET_BRIEFING_AGENT_KEY = "tutorial-market-briefing-agent"
MARKET_BRIEFING_AGENT_NAME = display_name(
    "Market Briefing Assistant", "MainSequence Market Briefing Assistant"
)
TUTORIAL_AGENT_KEYS = frozenset({TUTORIAL_HELPER_KEY, MARKET_BRIEFING_AGENT_KEY})
METATABLE_NAMESPACE = repository_namespace(CODE_REPOSITORY_NAME)
MIGRATION_NAMESPACE = repository_slug(CODE_REPOSITORY_NAME)

# Model names are independent of the catalog identifiers carried by existing API clients.
ASSET_TABLE_NAME = "asset"
LEGACY_DAILY_PRICE_TABLE_NAME = "daily_price"
DAILY_MARKET_BAR_TABLE_NAME = "daily_market_bar"
DAILY_MARKET_METRIC_TABLE_NAME = "daily_market_metric"
USER_PROFILE_TABLE_NAME = "user_profile"
ALEMBIC_VERSION_TABLE_NAME = "alembic_version"

ASSET_TABLE_IDENTIFIER = f"{METATABLE_NAMESPACE}__asset"
LEGACY_DAILY_PRICE_TABLE_IDENTIFIER = f"{METATABLE_NAMESPACE}__daily_price"
DAILY_MARKET_BAR_TABLE_IDENTIFIER = f"{METATABLE_NAMESPACE}__daily_market_bar"
DAILY_MARKET_METRIC_TABLE_IDENTIFIER = f"{METATABLE_NAMESPACE}__daily_market_metric"
USER_PROFILE_TABLE_IDENTIFIER = f"{METATABLE_NAMESPACE}__user_profile"
ALEMBIC_VERSION_IDENTIFIER = f"{METATABLE_NAMESPACE}.alembic_version"

# Backward-readable names for the frozen 0001 migration.
DAILY_PRICE_TABLE_NAME = LEGACY_DAILY_PRICE_TABLE_NAME
DAILY_PRICE_TABLE_IDENTIFIER = LEGACY_DAILY_PRICE_TABLE_IDENTIFIER

MIGRATION_PROVIDER = "mainsequence_sdk_tutorial.migrations:migration"
# The deployment workflow runs this Job before the API and Tutorial Helper roll out.
# It is the only process that migrates a hosted MetaTables runtime.
MIGRATION_JOB_NAME = display_name("Migrations", "MainSequence SDK Tutorial - Migrations")
MIGRATION_JOB_ENTRYPOINT = "scripts/migrate_tutorial.py"
JOB_NAME = display_name("Market Pipeline Update", "MainSequence SDK Tutorial - Market Pipeline Update")
JOB_ENTRYPOINT = "scripts/market_pipeline_launcher.py"
# No deployment step runs this Job: a run stores a file as an Artifact and reads it back, which
# shows that a workload reaches the storage of the Organization's cloud.
ARTIFACT_CHECK_JOB_NAME = display_name(
    "Artifact Check", "MainSequence SDK Tutorial - Artifact Check"
)
ARTIFACT_CHECK_JOB_ENTRYPOINT = "scripts/artifact_check.py"
# The Job creates this Bucket with its upload and deletes it before the run ends.
ARTIFACT_CHECK_BUCKET = f"{MIGRATION_NAMESPACE}-artifact-check"
ARTIFACT_CHECK_ARTIFACT = "artifact-check.bin"
FASTAPI_ENTRYPOINT = "api/tutorial_api/main.py"
TUTORIAL_MCP_RESOURCE_KEY = "tutorial_api"
PERSONAL_NEWS_SECRET_PREFIX = "TUTORIAL_NEWS_API_KEY__"
PERSONAL_NEWS_URL = "https://finnhub.io/api/v1/news"
MARKET_STALE_AFTER = datetime.timedelta(days=1)
MARKET_REFRESH_SUCCESS_COOLDOWN = datetime.timedelta(days=1)
MARKET_REFRESH_FAILURE_COOLDOWN = datetime.timedelta(minutes=10)

MARKET_DATA_PROVIDER = "Yahoo Finance via yfinance"
DEFAULT_MARKET_SYMBOLS = ("SPY", "QQQ", "IWM")
DEFAULT_MARKET_START = datetime.datetime(2026, 1, 2, tzinfo=datetime.UTC)
TRADING_DAYS_PER_YEAR = 252
METRIC_WINDOW = 20

DEFAULT_EXPERIENCE_LEVEL = "beginner"
DEFAULT_PREFERRED_SYMBOL = "SPY"
DEFAULT_PREFERRED_METRIC = "realized_volatility_20d"

COMMAND_CENTER_SDK_COMMIT = "14bddb3ed97bebecb4d25a832fa705f2b8e610ec"
COMMAND_CENTER_DISCOVERY_CONTRACT = "command-center.adapter_from_api.discovery@v1"
COMMAND_CENTER_TABULAR_FRAME_CONTRACT = "core.tabular_frame@v1"

# A browser WebSocket offers the platform ticket's subprotocol first and this fixed platform value
# second; the gateway refuses a ticket handshake without it. Application subprotocols follow both.
PLATFORM_WEBSOCKET_BRIDGE_SUBPROTOCOL = "mainsequence.ws-bridge.v1"
# The simulated-price route's own application subprotocol. A client that offers it after the two
# platform values gets it back as the connection's selected protocol.
RANDOM_WALK_SUBPROTOCOL = "tutorial.random-walk.v1"


@dataclass(frozen=True)
class TutorialInstrument:
    uid: uuid.UUID
    symbol: str
    display_name: str


TUTORIAL_INSTRUMENTS = (
    TutorialInstrument(
        uid=uuid.UUID("00000000-0000-4000-8000-000000000101"),
        symbol="SPY",
        display_name="SPDR S&P 500 ETF Trust",
    ),
    TutorialInstrument(
        uid=uuid.UUID("00000000-0000-4000-8000-000000000102"),
        symbol="QQQ",
        display_name="Invesco QQQ Trust",
    ),
    TutorialInstrument(
        uid=uuid.UUID("00000000-0000-4000-8000-000000000103"),
        symbol="IWM",
        display_name="iShares Russell 2000 ETF",
    ),
)
