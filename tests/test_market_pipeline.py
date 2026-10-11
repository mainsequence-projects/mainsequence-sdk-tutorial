from __future__ import annotations

import datetime
import math
from types import SimpleNamespace

import pandas as pd
import pytest
from metatables.transfer import TransferDeadlineError, TransferLimitError

from mainsequence_sdk_tutorial.market_data import (
    BAR_COLUMNS,
    completed_market_data_end,
    normalize_yahoo_download,
)
from mainsequence_sdk_tutorial.market_metrics import (
    BAR_READ_ATTEMPTS,
    BAR_READ_DEADLINE_SECONDS,
    BAR_READ_PAGE_SIZE,
    DailyMarketMetric,
    build_market_metric_frame,
)


def test_recorded_fixture_is_real_multi_instrument_ohlcv(market_bars_frame: pd.DataFrame) -> None:
    assert market_bars_frame.index.names == ["time_index", "asset_identifier"]
    assert list(market_bars_frame.columns) == list(BAR_COLUMNS)
    assert set(market_bars_frame.index.get_level_values("asset_identifier")) == {
        "SPY",
        "QQQ",
        "IWM",
    }
    assert len(market_bars_frame) == 69
    assert market_bars_frame["volume"].min() > 0


def test_yahoo_multi_index_is_normalized_to_storage_grain(
    market_bars_frame: pd.DataFrame,
) -> None:
    source_names = {
        "open": "Open",
        "high": "High",
        "low": "Low",
        "close": "Close",
        "adjusted_close": "Adj Close",
        "volume": "Volume",
    }
    raw_parts = {}
    for symbol in ("SPY", "QQQ"):
        part = market_bars_frame.xs(symbol, level="asset_identifier").head(2).copy()
        raw_parts[symbol] = part.rename(columns=source_names)
    raw = pd.concat(raw_parts, axis="columns")

    normalized = normalize_yahoo_download(raw, ("SPY", "QQQ"))

    assert normalized.index.names == ["time_index", "asset_identifier"]
    assert len(normalized) == 4
    assert normalized.loc[(pd.Timestamp("2026-06-15", tz="UTC"), "SPY"), "close"] == pytest.approx(
        754.830017
    )


def test_completed_data_end_excludes_the_current_utc_day() -> None:
    now = datetime.datetime(2026, 8, 11, 18, 30, tzinfo=datetime.UTC)
    assert completed_market_data_end(now) == pd.Timestamp("2026-08-11", tz="UTC")


def test_metric_updater_measures_returns_and_realized_volatility(
    market_bars_frame: pd.DataFrame,
) -> None:
    metrics = build_market_metric_frame(market_bars_frame)

    assert metrics.index.names == ["time_index", "asset_identifier"]
    assert len(metrics) == 9
    spy_prices = market_bars_frame.xs("SPY", level="asset_identifier")["adjusted_close"]
    spy_latest = metrics.xs("SPY", level="asset_identifier").iloc[-1]
    expected_daily = spy_prices.iloc[-1] / spy_prices.iloc[-2] - 1
    expected_20d = spy_prices.iloc[-1] / spy_prices.iloc[-21] - 1
    expected_volatility = spy_prices.pct_change().tail(20).std(ddof=1) * math.sqrt(252)
    assert spy_latest["daily_return"] == pytest.approx(expected_daily)
    assert spy_latest["return_20d"] == pytest.approx(expected_20d)
    assert spy_latest["realized_volatility_20d"] == pytest.approx(expected_volatility)


def test_metric_second_update_returns_only_newer_measurements(
    market_bars_frame: pd.DataFrame,
) -> None:
    metrics = build_market_metric_frame(
        market_bars_frame,
        after=pd.Timestamp("2026-07-16", tz="UTC"),
    )
    assert len(metrics) == 3
    assert set(metrics.index.get_level_values("time_index")) == {
        pd.Timestamp("2026-07-17", tz="UTC")
    }


class _PublishedBars:
    """Stands in for the DailyMarketBar dependency's published-table reader."""

    def __init__(self, *outcomes) -> None:
        self.outcomes = list(outcomes)
        self.calls: list[dict] = []

    def get_df_between_dates(self, **kwargs):
        self.calls.append(kwargs)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def _metric_reader(bars: _PublishedBars) -> SimpleNamespace:
    warnings: list[str] = []
    return SimpleNamespace(
        market_bars=bars,
        config=SimpleNamespace(symbols=("SPY", "QQQ", "IWM")),
        logger=SimpleNamespace(warning=warnings.append),
        warnings=warnings,
    )


def test_metric_bar_read_uses_small_pages_and_a_wider_collection_budget(
    market_bars_frame: pd.DataFrame,
) -> None:
    bars = _PublishedBars(market_bars_frame)
    reader = _metric_reader(bars)
    start = pd.Timestamp("2026-06-01", tz="UTC")

    result = DailyMarketMetric._read_bars(reader, start)

    assert result is market_bars_frame
    assert bars.calls == [
        {
            "start_date": start.to_pydatetime(),
            "dimension_filters": {"asset_identifier": ["SPY", "QQQ", "IWM"]},
            "page_size": BAR_READ_PAGE_SIZE,
            "deadline_seconds": BAR_READ_DEADLINE_SECONDS,
        }
    ]
    # Each request stays far below the 60-second per-request cap, while the whole
    # initial load may span several pages.
    assert BAR_READ_PAGE_SIZE <= 100
    assert BAR_READ_DEADLINE_SECONDS > 60
    assert reader.warnings == []


def test_metric_bar_read_retries_one_stalled_transfer(market_bars_frame: pd.DataFrame) -> None:
    stalled = TransferDeadlineError("Retry-After exceeds the remaining transfer deadline.")
    bars = _PublishedBars(stalled, market_bars_frame)
    reader = _metric_reader(bars)

    result = DailyMarketMetric._read_bars(reader, pd.Timestamp("2026-06-01", tz="UTC"))

    assert result is market_bars_frame
    assert len(bars.calls) == 2
    assert len(reader.warnings) == 1
    assert "TransferDeadlineError" in reader.warnings[0]


def test_metric_bar_read_gives_up_after_its_bounded_attempts() -> None:
    bars = _PublishedBars(*(TransferDeadlineError("stalled") for _ in range(BAR_READ_ATTEMPTS)))
    reader = _metric_reader(bars)

    with pytest.raises(TransferDeadlineError):
        DailyMarketMetric._read_bars(reader, pd.Timestamp("2026-06-01", tz="UTC"))

    assert len(bars.calls) == BAR_READ_ATTEMPTS == 2


def test_metric_bar_read_does_not_retry_a_deterministic_limit_error() -> None:
    bars = _PublishedBars(TransferLimitError("transfer_response_too_large"))
    reader = _metric_reader(bars)

    with pytest.raises(TransferLimitError):
        DailyMarketMetric._read_bars(reader, pd.Timestamp("2026-06-01", tz="UTC"))

    assert len(bars.calls) == 1
