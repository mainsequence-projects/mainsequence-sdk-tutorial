"""Command Center Adapter From API discovery and exact tabular responses."""

from __future__ import annotations

from typing import Any

import pandas as pd

from .command_center_contracts import validate_contract
from .contracts import (
    COMMAND_CENTER_DISCOVERY_CONTRACT,
    COMMAND_CENTER_TABULAR_FRAME_CONTRACT,
    DAILY_MARKET_BAR_TABLE_IDENTIFIER,
    DAILY_MARKET_METRIC_TABLE_IDENTIFIER,
    DEFAULT_MARKET_SYMBOLS,
    MARKET_DATA_PROVIDER,
    METRIC_WINDOW,
)
from .market_data import BAR_COLUMNS
from .market_metrics import METRIC_COLUMNS


def discovery_document() -> dict[str, Any]:
    symbol_options = [{"label": symbol, "value": symbol} for symbol in DEFAULT_MARKET_SYMBOLS]
    common_parameters = {
        "path": [],
        "query": [
            {
                "key": "symbol",
                "label": "ETF symbol",
                "description": "Optional single-symbol filter.",
                "type": "select",
                "required": False,
                "options": symbol_options,
            },
            {
                "key": "start",
                "label": "Start date",
                "description": "Optional inclusive ISO date, for example 2026-06-01.",
                "type": "string",
                "required": False,
            },
            {
                "key": "end",
                "label": "End date",
                "description": "Optional inclusive ISO date.",
                "type": "string",
                "required": False,
            },
            {
                "key": "max_rows",
                "label": "Maximum rows",
                "type": "number",
                "required": False,
                "defaultValue": 500,
                "validation": {"min": 1, "max": 5000},
            },
        ],
        "headers": [],
    }
    document: dict[str, Any] = {
        "contractVersion": 1,
        "adapter": {
            "type": "adapter-from-api",
            "id": "mainsequence-sdk-tutorial-market-data",
            "title": "MainSequence tutorial market data",
            "description": (
                "Reads the tutorial's published daily ETF bars and measured market metrics."
            ),
        },
        "openapi": {"url": "/openapi.json", "version": "3.1.0"},
        "configVariables": [],
        "secretVariables": [],
        "availableOperations": [
            {
                "operationId": "health",
                "label": "API health",
                "description": "Checks only that the tutorial API process can answer.",
                "method": "GET",
                "path": "/health",
                "kind": "resource",
                "capabilities": ["resource"],
                "parameters": {"path": [], "query": [], "headers": []},
                "requestBody": None,
                "cache": {"policy": "disabled", "dedupeInFlight": False},
            },
            {
                "operationId": "listMarketBars",
                "label": "Daily market bars",
                "description": "Returns published OHLCV observations for SPY, QQQ, and IWM.",
                "method": "GET",
                "path": "/market/bars",
                "kind": "query",
                "capabilities": ["query"],
                "requiresTimeRange": False,
                "supportsVariables": False,
                "supportsMaxRows": False,
                "parameters": common_parameters,
                "requestBody": None,
                "responseContract": COMMAND_CENTER_TABULAR_FRAME_CONTRACT,
                "responseModel": "TabularFrameSourceV1",
                "cache": {"policy": "safe", "ttlMs": 300000, "dedupeInFlight": True},
            },
            {
                "operationId": "listMarketMetrics",
                "label": "Measured market metrics",
                "description": "Returns returns and realized volatility derived from those bars.",
                "method": "GET",
                "path": "/market/metrics",
                "kind": "query",
                "capabilities": ["query"],
                "requiresTimeRange": False,
                "supportsVariables": False,
                "supportsMaxRows": False,
                "parameters": common_parameters,
                "requestBody": None,
                "responseContract": COMMAND_CENTER_TABULAR_FRAME_CONTRACT,
                "responseModel": "TabularFrameSourceV1",
                "cache": {"policy": "safe", "ttlMs": 300000, "dedupeInFlight": True},
            },
            {
                "operationId": "latestMarketSnapshot",
                "label": "Latest market snapshot",
                "description": "Joins each symbol's latest bar to its latest measured metrics.",
                "method": "GET",
                "path": "/market/latest",
                "kind": "query",
                "capabilities": ["query"],
                "requiresTimeRange": False,
                "supportsVariables": False,
                "supportsMaxRows": False,
                "parameters": {
                    "path": [],
                    "query": [common_parameters["query"][0]],
                    "headers": [],
                },
                "requestBody": None,
                "responseContract": COMMAND_CENTER_TABULAR_FRAME_CONTRACT,
                "responseModel": "TabularFrameSourceV1",
                "cache": {"policy": "safe", "ttlMs": 300000, "dedupeInFlight": True},
            },
        ],
        "health": {"operationId": "health", "expectedStatus": 200, "timeoutMs": 5000},
    }
    validate_contract(document, COMMAND_CENTER_DISCOVERY_CONTRACT)
    return document


def _timestamp_ms(value: Any) -> int:
    return int(pd.Timestamp(value).value // 1_000_000)


def _bounded_table(frame: pd.DataFrame, max_rows: int) -> pd.DataFrame:
    if frame.empty:
        return frame
    table = frame.reset_index().sort_values(["time_index", "asset_identifier"])
    return table.tail(max_rows)


def _source(identifier: str, label: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    source: dict[str, Any] = {
        "kind": "mainsequence-metatable",
        "id": identifier,
        "label": label,
    }
    if rows:
        source["updatedAtMs"] = max(row["timestamp"] for row in rows)
    return source


def with_market_refresh(
    payload: dict[str, Any],
    refresh: dict[str, Any],
) -> dict[str, Any]:
    """Attach application refresh state without changing the pinned top-level contract."""

    payload.setdefault("meta", {})["refresh"] = refresh
    data_state = refresh["data_state"]
    refresh_state = refresh["refresh_state"]
    if data_state == "empty":
        if refresh_state in {"started", "already_running", "recently_succeeded"}:
            payload["status"] = "loading"
            payload.pop("error", None)
        elif refresh_state in {"unavailable", "failed", "recently_failed"}:
            payload["status"] = "error"
            payload["error"] = refresh["message"]
    validate_contract(payload, COMMAND_CENTER_TABULAR_FRAME_CONTRACT)
    return payload


def market_bar_tabular_frame(frame: pd.DataFrame, *, max_rows: int = 500) -> dict[str, Any]:
    table = _bounded_table(frame, max_rows)
    rows = [
        {
            "timestamp": _timestamp_ms(record["time_index"]),
            "symbol": str(record["asset_identifier"]),
            "open": float(record["open"]),
            "high": float(record["high"]),
            "low": float(record["low"]),
            "close": float(record["close"]),
            "adjusted_close": float(record["adjusted_close"]),
            "volume": int(record["volume"]),
        }
        for record in table.to_dict(orient="records")
    ]
    columns = ["timestamp", "symbol", *BAR_COLUMNS]
    payload: dict[str, Any] = {
        "status": "ready",
        "columns": columns,
        "rows": rows,
        "fields": [
            {"key": "timestamp", "label": "Trading day", "type": "datetime", "nullable": False, "provenance": "backend"},
            {"key": "symbol", "label": "Symbol", "type": "string", "nullable": False, "provenance": "backend"},
            *[
                {
                    "key": column,
                    "label": column.replace("_", " ").title(),
                    "type": "integer" if column == "volume" else "number",
                    "nullable": False,
                    "provenance": "backend",
                }
                for column in BAR_COLUMNS
            ],
        ],
        "meta": {
            "timeSeries": {
                "shape": "wide",
                "timeField": "timestamp",
                "timeUnit": "ms",
                "timezone": "UTC",
                "sorted": True,
                "valueFields": list(BAR_COLUMNS),
                "seriesField": "symbol",
                "seriesLabelFields": ["symbol"],
                "frequency": "1d",
                "calendar": "US equities",
                "gapPolicy": "drop_nulls",
                "duplicatePolicy": "latest",
                "unitByField": {
                    "open": "USD",
                    "high": "USD",
                    "low": "USD",
                    "close": "USD",
                    "adjusted_close": "USD",
                    "volume": "units",
                },
            },
            "provider": MARKET_DATA_PROVIDER,
        },
        "source": _source(
            DAILY_MARKET_BAR_TABLE_IDENTIFIER,
            "Tutorial daily market bars",
            rows,
        ),
    }
    validate_contract(payload, COMMAND_CENTER_TABULAR_FRAME_CONTRACT)
    return payload


def market_metric_tabular_frame(frame: pd.DataFrame, *, max_rows: int = 500) -> dict[str, Any]:
    table = _bounded_table(frame, max_rows)
    rows = [
        {
            "timestamp": _timestamp_ms(record["time_index"]),
            "symbol": str(record["asset_identifier"]),
            "daily_return": float(record["daily_return"]),
            "return_20d": float(record["return_20d"]),
            "realized_volatility_20d": float(record["realized_volatility_20d"]),
        }
        for record in table.to_dict(orient="records")
    ]
    payload: dict[str, Any] = {
        "status": "ready",
        "columns": ["timestamp", "symbol", *METRIC_COLUMNS],
        "rows": rows,
        "fields": [
            {"key": "timestamp", "label": "Measurement day", "type": "datetime", "nullable": False, "provenance": "backend"},
            {"key": "symbol", "label": "Symbol", "type": "string", "nullable": False, "provenance": "backend"},
            *[
                {
                    "key": column,
                    "label": column.replace("_", " ").title(),
                    "type": "number",
                    "nullable": False,
                    "provenance": "derived",
                    "derivedFrom": ["adjusted_close"],
                }
                for column in METRIC_COLUMNS
            ],
        ],
        "meta": {
            "timeSeries": {
                "shape": "wide",
                "timeField": "timestamp",
                "timeUnit": "ms",
                "timezone": "UTC",
                "sorted": True,
                "valueFields": list(METRIC_COLUMNS),
                "seriesField": "symbol",
                "seriesLabelFields": ["symbol"],
                "frequency": "1d",
                "calendar": "US equities",
                "gapPolicy": "drop_nulls",
                "duplicatePolicy": "latest",
                "unitByField": {column: "decimal" for column in METRIC_COLUMNS},
            },
            "measurement": {
                "windowTradingSessions": METRIC_WINDOW,
                "volatilityAnnualizationSessions": 252,
            },
        },
        "source": _source(
            DAILY_MARKET_METRIC_TABLE_IDENTIFIER,
            "Tutorial measured market metrics",
            rows,
        ),
    }
    validate_contract(payload, COMMAND_CENTER_TABULAR_FRAME_CONTRACT)
    return payload


def latest_market_tabular_frame(
    bars: pd.DataFrame,
    metrics: pd.DataFrame,
) -> dict[str, Any]:
    if bars.empty or metrics.empty:
        latest = pd.DataFrame()
    else:
        bar_table = bars.reset_index().sort_values("time_index").groupby("asset_identifier").tail(1)
        metric_table = metrics.reset_index().sort_values("time_index").groupby("asset_identifier").tail(1)
        latest = bar_table.merge(
            metric_table,
            on="asset_identifier",
            how="inner",
            suffixes=("_bar", "_metric"),
        ).sort_values("asset_identifier")
    rows = [
        {
            "timestamp": _timestamp_ms(record["time_index_metric"]),
            "symbol": str(record["asset_identifier"]),
            "adjusted_close": float(record["adjusted_close"]),
            "daily_return": float(record["daily_return"]),
            "return_20d": float(record["return_20d"]),
            "realized_volatility_20d": float(record["realized_volatility_20d"]),
        }
        for record in latest.to_dict(orient="records")
    ]
    payload: dict[str, Any] = {
        "status": "ready",
        "columns": [
            "timestamp",
            "symbol",
            "adjusted_close",
            "daily_return",
            "return_20d",
            "realized_volatility_20d",
        ],
        "rows": rows,
        "fields": [
            {"key": "timestamp", "type": "datetime", "nullable": False, "provenance": "derived"},
            {"key": "symbol", "type": "string", "nullable": False, "provenance": "backend"},
            {"key": "adjusted_close", "type": "number", "nullable": False, "provenance": "backend"},
            {"key": "daily_return", "type": "number", "nullable": False, "provenance": "derived", "derivedFrom": ["adjusted_close"]},
            {"key": "return_20d", "type": "number", "nullable": False, "provenance": "derived", "derivedFrom": ["adjusted_close"]},
            {"key": "realized_volatility_20d", "type": "number", "nullable": False, "provenance": "derived", "derivedFrom": ["adjusted_close"]},
        ],
        "meta": {
            "tableVisuals": {
                "columns": {
                    "adjusted_close": {"format": "price", "decimals": 2},
                    "daily_return": {"format": "percent", "decimals": 2},
                    "return_20d": {"format": "percent", "decimals": 2},
                    "realized_volatility_20d": {"format": "percent", "decimals": 2},
                }
            }
        },
        "source": {"kind": "mainsequence-api", "id": "latest-market-snapshot", "label": "Latest market snapshot"},
    }
    validate_contract(payload, COMMAND_CENTER_TABULAR_FRAME_CONTRACT)
    return payload
