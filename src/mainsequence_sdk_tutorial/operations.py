"""Reusable operations kept outside thin script and Job entrypoints."""

from __future__ import annotations

from typing import Any

from .consumers import daily_market_bar_rows, daily_market_metric_rows
from .contracts import DAILY_MARKET_BAR_TABLE_IDENTIFIER, DAILY_MARKET_METRIC_TABLE_IDENTIFIER
from .fixtures import seed_instruments
from .market_metrics import DailyMarketMetric


def run_market_pipeline() -> dict[str, Any]:
    instruments = seed_instruments()
    updater = DailyMarketMetric()
    result = updater.run(debug_mode=True, force_update=True)
    return {
        "instruments_seeded": len(instruments),
        "dependency_identifier": DAILY_MARKET_BAR_TABLE_IDENTIFIER,
        "output_identifier": DAILY_MARKET_METRIC_TABLE_IDENTIFIER,
        "update_hash": updater.update_hash,
        "metric_rows_returned": len(result) if hasattr(result, "__len__") else None,
    }


def inspect_market_data() -> dict[str, Any]:
    return {
        "market_bars": daily_market_bar_rows(),
        "market_metrics": daily_market_metric_rows(),
    }
