from __future__ import annotations

from api.tutorial_api import main
from mainsequence_sdk_tutorial.command_center_api import (
    discovery_document,
    market_bar_tabular_frame,
    market_metric_tabular_frame,
)
from mainsequence_sdk_tutorial.consumers import daily_market_bar_rows
from mainsequence_sdk_tutorial.contracts import (
    COMMAND_CENTER_TABULAR_FRAME_CONTRACT,
    DAILY_MARKET_BAR_TABLE_IDENTIFIER,
)
from mainsequence_sdk_tutorial.market_metrics import build_market_metric_frame


def test_shared_consumer_serializes_recorded_bar(market_bars_frame) -> None:
    rows = daily_market_bar_rows(market_bars_frame.head(1))
    assert rows == [
        {
            "time_index": "2026-06-15T00:00:00+00:00",
            "asset_identifier": "IWM",
            "open": 296.559998,
            "high": 297.910004,
            "low": 293.920013,
            "close": 294.640015,
            "adjusted_close": 294.640015,
            "volume": 23889000,
        }
    ]


def test_command_center_discovery_names_exact_response_contract() -> None:
    discovery = discovery_document()
    query_operations = [
        operation
        for operation in discovery["availableOperations"]
        if "query" in operation["capabilities"]
    ]
    assert {operation["operationId"] for operation in query_operations} == {
        "listMarketBars",
        "listMarketMetrics",
        "latestMarketSnapshot",
    }
    assert all(
        operation["responseContract"] == COMMAND_CENTER_TABULAR_FRAME_CONTRACT
        for operation in query_operations
    )


def test_tabular_frames_preserve_real_and_derived_values(market_bars_frame) -> None:
    metrics = build_market_metric_frame(market_bars_frame)
    bars_payload = market_bar_tabular_frame(market_bars_frame, max_rows=2)
    metrics_payload = market_metric_tabular_frame(metrics, max_rows=2)

    assert bars_payload["source"]["id"] == DAILY_MARKET_BAR_TABLE_IDENTIFIER
    assert len(bars_payload["rows"]) == 2
    assert bars_payload["rows"][-1]["symbol"] == "SPY"
    assert metrics_payload["fields"][-1]["provenance"] == "derived"
    assert metrics_payload["meta"]["measurement"]["windowTradingSessions"] == 20


def test_fastapi_routes_return_the_shared_contract(monkeypatch, market_bars_frame) -> None:
    metrics = build_market_metric_frame(market_bars_frame)
    monkeypatch.setattr(main, "read_daily_market_bar_frame", lambda **_kwargs: market_bars_frame)
    monkeypatch.setattr(main, "read_daily_market_metric_frame", lambda **_kwargs: metrics)
    assert main.health()["status"] == "ok"
    assert main.current_deployment_context()["context_source"] in {
        "backend-derived",
        "local-unassigned",
    }
    assert main.command_center_connection_contract()["contractVersion"] == 1
    bars_response = main.market_bars(
        symbol="SPY", start=None, end=None, max_rows=1
    )
    assert bars_response["columns"][0:2] == ["timestamp", "symbol"]
    metrics_response = main.market_metrics(
        symbol="SPY", start=None, end=None, max_rows=1
    )
    assert metrics_response["status"] == "ready"
    latest_response = main.latest_market_snapshot(symbol=None)
    assert {row["symbol"] for row in latest_response["rows"]} == {"SPY", "QQQ", "IWM"}
