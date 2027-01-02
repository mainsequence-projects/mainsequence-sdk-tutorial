"""A real local API integration routine, not a mocked/offline evaluation."""

from __future__ import annotations

import math
from typing import Any

import pandas as pd
from metatables import MetaTable, get_runtime_status

from .consumers import read_daily_market_bar_frame, read_daily_market_metric_frame
from .contracts import (
    ALEMBIC_VERSION_TABLE_NAME,
    DEFAULT_MARKET_SYMBOLS,
    METATABLE_NAMESPACE,
    METRIC_WINDOW,
    TRADING_DAYS_PER_YEAR,
)
from .fixtures import seed_instruments
from .migration_operations import apply_tutorial_migrations
from .migrations import migration
from .operations import run_market_pipeline
from .table_connection import configure_tutorial_tables
from .user_profiles import UserPreferences, read_user_profile, save_user_preferences

# Uploaded fractional measurements use ten decimal places in the JSON wire format.
METRIC_ABSOLUTE_TOLERANCE = 1e-10


def _provider_bindings(source_uid: str) -> dict[str, str]:
    bindings = {}
    relations = {
        model.__table__.name: model.__metatable_concept_name__ for model in migration.metatable_models
    }
    relations[ALEMBIC_VERSION_TABLE_NAME] = None
    for name, concept in relations.items():
        table = MetaTable.get(
            namespace=METATABLE_NAMESPACE, physical_table_name=name, data_source__uid=source_uid
        )
        if table.relation != (METATABLE_NAMESPACE, name) or (concept and table.concept_name != concept):
            raise RuntimeError(f"Unexpected tutorial relation or concept for {name}.")
        if (
            str(table.data_source_uid) != source_uid
            or table.provisioning_status != "active"
            or table.migration_provider_key != migration.migration_provider_key
        ):
            raise RuntimeError("A tutorial binding is not active in the verified local DataSource.")
        bindings[name] = str(table.uid)
    return bindings


def _check_append(previous: pd.DataFrame, current: pd.DataFrame) -> None:
    """A provider can publish the next session between two real reads."""
    if not current.index.is_unique:
        raise RuntimeError("The update created duplicate observations.")
    pd.testing.assert_frame_equal(previous, current.loc[previous.index])
    for symbol in DEFAULT_MARKET_SYMBOLS:
        before = previous.xs(symbol, level="asset_identifier").index.sort_values()
        after = current.xs(symbol, level="asset_identifier").index.sort_values()
        pd.testing.assert_index_equal(before, after[: len(before)])


def verify_local_product() -> dict[str, Any]:
    """Exercise migration, real Yahoo updates, readers and caller preferences."""

    configure_tutorial_tables(local=True)
    status = get_runtime_status()
    source_uid = str(status["data_source"]["uid"])
    first = apply_tutorial_migrations()
    bindings = _provider_bindings(source_uid)
    if seed_instruments() != seed_instruments():
        raise RuntimeError("Repeated seeding changed instrument identity.")
    result = run_market_pipeline()
    if result["error_on_last_update"]:
        raise RuntimeError("The live Yahoo/metric pipeline reported an update error.")
    bars = read_daily_market_bar_frame()
    metrics = read_daily_market_metric_frame()
    if bars.empty or metrics.empty or not bars.index.is_unique or not metrics.index.is_unique:
        raise RuntimeError("Live market tables are empty or have duplicate observation grain.")
    # Allow one strictly append-only catch-up, then require a stable repeat.
    for attempt in range(2):
        if run_market_pipeline()["error_on_last_update"]:
            raise RuntimeError("The repeated pipeline reported an update error.")
        next_bars = read_daily_market_bar_frame()
        next_metrics = read_daily_market_metric_frame()
        if attempt == 0 and len(next_bars) > len(bars):
            _check_append(bars, next_bars)
            _check_append(metrics, next_metrics)
            bars, metrics = next_bars, next_metrics
            continue
        pd.testing.assert_frame_equal(bars, next_bars)
        pd.testing.assert_frame_equal(metrics, next_metrics)
        break
    for symbol in DEFAULT_MARKET_SYMBOLS:
        closes = bars.xs(symbol, level="asset_identifier").sort_index()["adjusted_close"]
        measured = metrics.xs(symbol, level="asset_identifier").sort_index()
        if len(closes) <= METRIC_WINDOW or measured.empty:
            raise RuntimeError(f"{symbol} has insufficient real observations for the measurement.")
        pd.testing.assert_index_equal(measured.index, closes.index[METRIC_WINDOW:])
        timestamp = measured.index[-1]
        closes = closes.loc[:timestamp]
        changes = closes.pct_change(fill_method=None)
        expected = {
            "daily_return": closes.iloc[-1] / closes.iloc[-2] - 1,
            "return_20d": closes.iloc[-1] / closes.iloc[-1 - METRIC_WINDOW] - 1,
            "realized_volatility_20d": (
                changes.iloc[-METRIC_WINDOW:].std(ddof=1) * math.sqrt(TRADING_DAYS_PER_YEAR)
            ),
        }
        for field, value in expected.items():
            if not math.isclose(
                float(measured.loc[timestamp, field]),
                float(value),
                rel_tol=1e-9,
                abs_tol=METRIC_ABSOLUTE_TOLERANCE,
            ):
                raise RuntimeError(
                    f"The stored {symbol} {field} disagrees with the real source bars."
                )
    user_uid = str(status.get("user_uid") or "")
    if not user_uid:
        raise RuntimeError("The local runtime did not supply an authenticated user UID.")
    existing = read_user_profile(user_uid)
    preferences = (
        UserPreferences.model_validate(
            existing.model_dump(include=set(UserPreferences.model_fields))
        )
        if existing
        else UserPreferences()
    )
    saved = save_user_preferences(user_uid, preferences)
    if read_user_profile(user_uid) != saved:
        raise RuntimeError("The authenticated caller's profile did not round-trip.")
    second = apply_tutorial_migrations()
    if second["migrated"] or second["revisions"] != first["revisions"]:
        raise RuntimeError("Reapplying the same head changed the applied migration revision.")
    if _provider_bindings(source_uid) != bindings:
        raise RuntimeError("Reapplying the same head changed provider table identities.")
    pd.testing.assert_frame_equal(bars, read_daily_market_bar_frame())
    pd.testing.assert_frame_equal(metrics, read_daily_market_metric_frame())
    if read_user_profile(user_uid) != saved:
        raise RuntimeError("Repeated migration changed the saved caller preferences.")
    return {
        "status": "passed",
        "evidence_source": "live_local_metatables_api_and_yahoo",
        "local_mode": True,
        "dialect": "sqlite",
        "data_source_uid": source_uid,
        "revision": second["revision"],
        "active_provider_tables": len(bindings),
        "market_bar_rows": len(bars),
        "market_metric_rows": len(metrics),
        "checks": [
            "client-owned migration",
            "namespace, five concept names and version ledger",
            "repeatable instrument seed",
            "real Yahoo pipeline",
            "independently recomputed measurements",
            "repeat update without duplicate grain",
            "authenticated caller profile round-trip",
            "repeat migration preserving UIDs and rows",
        ],
    }
