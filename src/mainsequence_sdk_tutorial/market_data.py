"""Real daily market bars published from Yahoo Finance."""

from __future__ import annotations

import datetime
from collections.abc import Sequence
from typing import Protocol

import pandas as pd
import yfinance as yf
from mainsequence.meta_tables import (
    PlatformTimeIndexMetaTable,
    TimeIndexTableUpdateConfig,
    TimeIndexTableUpdater,
)
from pydantic import Field

from .contracts import DEFAULT_MARKET_START, DEFAULT_MARKET_SYMBOLS
from .models import DailyMarketBarStorage

BAR_COLUMNS = ("open", "high", "low", "close", "adjusted_close", "volume")
YAHOO_COLUMN_NAMES = {
    "Open": "open",
    "High": "high",
    "Low": "low",
    "Close": "close",
    "Adj Close": "adjusted_close",
    "Volume": "volume",
}


class MarketDataProvider(Protocol):
    """Small boundary that keeps external network calls out of unit tests."""

    def fetch_daily_bars(
        self,
        *,
        symbols: Sequence[str],
        start: datetime.datetime,
        end_exclusive: datetime.datetime,
    ) -> pd.DataFrame: ...


def _as_utc(value: datetime.datetime | pd.Timestamp) -> pd.Timestamp:
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        return timestamp.tz_localize("UTC")
    return timestamp.tz_convert("UTC")


def completed_market_data_end(
    now: datetime.datetime | pd.Timestamp | None = None,
) -> pd.Timestamp:
    """Return today's UTC boundary, excluding today's potentially incomplete bar."""

    resolved = pd.Timestamp.now(tz="UTC") if now is None else _as_utc(now)
    return resolved.normalize()


def _ticker_slice(raw: pd.DataFrame, symbol: str) -> pd.DataFrame:
    if not isinstance(raw.columns, pd.MultiIndex):
        return raw.copy()
    level_zero = set(raw.columns.get_level_values(0))
    if symbol in level_zero:
        return raw[symbol].copy()
    level_one = set(raw.columns.get_level_values(1))
    if symbol in level_one:
        return raw.xs(symbol, axis="columns", level=1).copy()
    raise ValueError(f"Yahoo response did not contain requested symbol {symbol!r}.")


def normalize_yahoo_download(raw: pd.DataFrame, symbols: Sequence[str]) -> pd.DataFrame:
    """Convert yfinance's column MultiIndex into the storage table's row grain."""

    if raw is None or raw.empty:
        return pd.DataFrame()

    normalized_symbols = tuple(dict.fromkeys(symbol.strip().upper() for symbol in symbols))
    frames: list[pd.DataFrame] = []
    for symbol in normalized_symbols:
        part = _ticker_slice(raw, symbol).rename(columns=YAHOO_COLUMN_NAMES)
        missing = sorted(set(BAR_COLUMNS) - set(part.columns))
        if missing:
            raise ValueError(f"Yahoo response for {symbol} is missing columns: {', '.join(missing)}")
        part = part.loc[:, list(BAR_COLUMNS)].copy()
        part["asset_identifier"] = symbol
        part["time_index"] = pd.to_datetime(part.index, utc=True).normalize()
        part = part.dropna(subset=list(BAR_COLUMNS))
        if part.empty:
            raise ValueError(f"Yahoo returned no complete daily bars for {symbol}.")
        frames.append(part.reset_index(drop=True))

    table = pd.concat(frames, ignore_index=True)
    table["volume"] = table["volume"].astype("int64")
    invalid_ohlc = (
        (table[["open", "high", "low", "close", "adjusted_close"]] <= 0).any(axis=1)
        | (table["high"] < table[["open", "close", "low"]].max(axis=1))
        | (table["low"] > table[["open", "close", "high"]].min(axis=1))
        | (table["volume"] < 0)
    )
    if invalid_ohlc.any():
        raise ValueError("Yahoo returned an invalid OHLCV relationship.")
    table = table.sort_values(["time_index", "asset_identifier"])
    table = table.drop_duplicates(["time_index", "asset_identifier"], keep="last")
    return table.set_index(["time_index", "asset_identifier"])[list(BAR_COLUMNS)]


class YahooFinanceProvider:
    """No-key educational market-data source backed by yfinance."""

    def fetch_daily_bars(
        self,
        *,
        symbols: Sequence[str],
        start: datetime.datetime,
        end_exclusive: datetime.datetime,
    ) -> pd.DataFrame:
        raw = yf.download(
            tickers=list(symbols),
            start=_as_utc(start).date().isoformat(),
            end=_as_utc(end_exclusive).date().isoformat(),
            interval="1d",
            actions=False,
            auto_adjust=False,
            group_by="ticker",
            multi_level_index=True,
            progress=False,
            threads=False,
            timeout=20,
        )
        return normalize_yahoo_download(raw, symbols)


class DailyMarketBarConfig(TimeIndexTableUpdateConfig):
    """Stable source scope and first-run boundary for the daily bar updater."""

    symbols: tuple[str, ...] = Field(
        default=DEFAULT_MARKET_SYMBOLS,
        description="Public ETF symbols downloaded together from Yahoo Finance.",
        examples=[["SPY", "QQQ", "IWM"]],
    )
    offset_start: datetime.datetime = Field(
        default=DEFAULT_MARKET_START,
        description="First UTC date requested on a new table.",
        examples=["2026-06-15T00:00:00Z"],
    )


class DailyMarketBar(TimeIndexTableUpdater):
    """Incrementally publish completed daily OHLCV bars for the tutorial symbols."""

    def __init__(
        self,
        config: DailyMarketBarConfig | None = None,
        output_table: type[PlatformTimeIndexMetaTable] = DailyMarketBarStorage,
        *,
        provider: MarketDataProvider | None = None,
        hash_namespace: str | None = None,
    ) -> None:
        resolved_config = config or DailyMarketBarConfig()
        self.provider = provider or YahooFinanceProvider()
        super().__init__(
            config=resolved_config,
            output_table=output_table,
            hash_namespace=hash_namespace,
        )

    def dependencies(self) -> dict:
        return {}

    def update(self) -> pd.DataFrame:
        last = self.update_statistics.max_time_index_value
        start = _as_utc(self.config.offset_start)
        if last is not None:
            start = _as_utc(last) + pd.Timedelta(days=1)
        end_exclusive = completed_market_data_end()
        if start >= end_exclusive:
            return pd.DataFrame()
        return self.provider.fetch_daily_bars(
            symbols=self.config.symbols,
            start=start.to_pydatetime(),
            end_exclusive=end_exclusive.to_pydatetime(),
        )
