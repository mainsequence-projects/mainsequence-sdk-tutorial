"""FastAPI surface shared by Command Center and the tutorial dashboard."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from mainsequence_sdk_tutorial.command_center_api import (
    discovery_document,
    latest_market_tabular_frame,
    market_bar_tabular_frame,
    market_metric_tabular_frame,
)
from mainsequence_sdk_tutorial.consumers import (
    read_daily_market_bar_frame,
    read_daily_market_metric_frame,
)
from mainsequence_sdk_tutorial.contracts import (
    DAILY_MARKET_BAR_TABLE_IDENTIFIER,
    DAILY_MARKET_METRIC_TABLE_IDENTIFIER,
)
from mainsequence_sdk_tutorial.deployment_context import deployment_context

app = FastAPI(
    title="MainSequence tutorial market API",
    description=(
        "Contract-bearing consumer of the tutorial's published market bars and measurements."
    ),
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["Content-Type"],
)


def _symbols(symbol: str | None) -> list[str] | None:
    return [symbol] if symbol else None


@app.get("/health", operation_id="health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "checks": {"api_process": "ready"},
        "published_tables": {
            "market_bars": DAILY_MARKET_BAR_TABLE_IDENTIFIER,
            "market_metrics": DAILY_MARKET_METRIC_TABLE_IDENTIFIER,
        },
        "note": "This route does not read platform data; query routes prove data access.",
    }


@app.get("/deployment-context", operation_id="deploymentContext")
def current_deployment_context() -> dict[str, Any]:
    """Show which backend-derived ProjectBranch runtime is answering."""

    return deployment_context()


@app.get(
    "/.well-known/command-center/connection-contract",
    operation_id="command_center_connection_contract",
)
def command_center_connection_contract() -> dict[str, Any]:
    return discovery_document()


@app.get("/market/bars", operation_id="listMarketBars")
def market_bars(
    symbol: str | None = Query(default=None, pattern="^(SPY|QQQ|IWM)$"),
    start: str | None = None,
    end: str | None = None,
    max_rows: int = Query(default=500, ge=1, le=5000),
) -> dict[str, Any]:
    frame = read_daily_market_bar_frame(
        start_date=start,
        end_date=end,
        symbols=_symbols(symbol),
    )
    return market_bar_tabular_frame(frame, max_rows=max_rows)


@app.get("/market/metrics", operation_id="listMarketMetrics")
def market_metrics(
    symbol: str | None = Query(default=None, pattern="^(SPY|QQQ|IWM)$"),
    start: str | None = None,
    end: str | None = None,
    max_rows: int = Query(default=500, ge=1, le=5000),
) -> dict[str, Any]:
    frame = read_daily_market_metric_frame(
        start_date=start,
        end_date=end,
        symbols=_symbols(symbol),
    )
    return market_metric_tabular_frame(frame, max_rows=max_rows)


@app.get("/market/latest", operation_id="latestMarketSnapshot")
def latest_market_snapshot(
    symbol: str | None = Query(default=None, pattern="^(SPY|QQQ|IWM)$"),
) -> dict[str, Any]:
    symbols = _symbols(symbol)
    bars = read_daily_market_bar_frame(symbols=symbols)
    metrics = read_daily_market_metric_frame(symbols=symbols)
    return latest_market_tabular_frame(bars, metrics)
