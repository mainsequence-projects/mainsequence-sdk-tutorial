"""Meaningful measurements derived from the published daily market bars."""

from __future__ import annotations

import datetime
import math

import pandas as pd
from metatables import (
    PlatformTimeIndexMetaTable,
    TimeIndexTableUpdateConfig,
    TimeIndexTableUpdater,
)
from metatables.transfer import TransferDeadlineError, TransferRetryExhausted
from pydantic import Field

from .contracts import (
    DEFAULT_MARKET_START,
    DEFAULT_MARKET_SYMBOLS,
    METRIC_WINDOW,
    TRADING_DAYS_PER_YEAR,
)
from .market_data import DailyMarketBar, DailyMarketBarConfig, _as_utc
from .models import DailyMarketBarStorage, DailyMarketMetricStorage

METRIC_COLUMNS = ("daily_return", "return_20d", "realized_volatility_20d")

# The metric update reads back the bars the pipeline just published. MetaTables caps every
# request of that read at 60 seconds on both client and server, and clients cannot raise the cap.
# Small pages keep each request well inside it, the collection budget lets the initial load span
# several pages, and one retry covers a stalled request. A read has no side effects, and the
# client returns the complete selection or raises; it never returns a partial frame.
BAR_READ_PAGE_SIZE = 100
BAR_READ_DEADLINE_SECONDS = 300
BAR_READ_ATTEMPTS = 2


def build_market_metric_frame(
    bars: pd.DataFrame,
    *,
    window: int = METRIC_WINDOW,
    annualization_periods: int = TRADING_DAYS_PER_YEAR,
    after: datetime.datetime | pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Measure returns and volatility from adjusted closes, never from random values."""

    if bars.empty:
        return pd.DataFrame()
    table = bars.reset_index().copy()
    required = {"time_index", "asset_identifier", "adjusted_close"}
    missing = sorted(required - set(table.columns))
    if missing:
        raise ValueError(f"Market-bar frame is missing columns: {', '.join(missing)}")

    table["time_index"] = pd.to_datetime(table["time_index"], utc=True)
    table = table.sort_values(["asset_identifier", "time_index"])
    adjusted_close = table.groupby("asset_identifier", sort=False)["adjusted_close"]
    table["daily_return"] = adjusted_close.pct_change(fill_method=None)
    table["return_20d"] = adjusted_close.pct_change(periods=window, fill_method=None)
    table["realized_volatility_20d"] = table.groupby(
        "asset_identifier", sort=False
    )["daily_return"].transform(
        lambda series: series.rolling(window=window, min_periods=window).std(ddof=1)
        * math.sqrt(annualization_periods)
    )
    table = table.dropna(subset=list(METRIC_COLUMNS))
    if after is not None:
        table = table.loc[table["time_index"] > _as_utc(after)]
    if table.empty:
        return pd.DataFrame()
    table = table.sort_values(["time_index", "asset_identifier"])
    return table.set_index(["time_index", "asset_identifier"])[list(METRIC_COLUMNS)]


class DailyMarketMetricConfig(TimeIndexTableUpdateConfig):
    """Transformation settings and the explicit dependency storage contract."""

    symbols: tuple[str, ...] = Field(
        default=DEFAULT_MARKET_SYMBOLS,
        description="Symbols measured by this derived dataset.",
        examples=[["SPY", "QQQ", "IWM"]],
    )
    offset_start: datetime.datetime = Field(
        default=DEFAULT_MARKET_START,
        description="First bar date considered by the transformation.",
        examples=["2026-06-15T00:00:00Z"],
    )
    window: int = Field(
        default=METRIC_WINDOW,
        ge=2,
        description="Trading sessions used for total return and realized volatility.",
        examples=[20],
    )
    annualization_periods: int = Field(
        default=TRADING_DAYS_PER_YEAR,
        ge=2,
        description="Trading sessions per year used to annualize daily volatility.",
        examples=[252],
    )
    market_bar_storage: type[PlatformTimeIndexMetaTable] = Field(
        default=DailyMarketBarStorage,
        description="Registered storage table consumed by this transformation.",
    )


class DailyMarketMetric(TimeIndexTableUpdater):
    """Publish measurements from an explicit DailyMarketBar dependency."""

    def __init__(
        self,
        config: DailyMarketMetricConfig | None = None,
        output_table: type[PlatformTimeIndexMetaTable] = DailyMarketMetricStorage,
        *,
        hash_namespace: str | None = None,
    ) -> None:
        resolved_config = config or DailyMarketMetricConfig()
        self.market_bars = DailyMarketBar(
            config=DailyMarketBarConfig(
                symbols=resolved_config.symbols,
                offset_start=resolved_config.offset_start,
            ),
            output_table=resolved_config.market_bar_storage,
            hash_namespace=hash_namespace,
        )
        super().__init__(
            config=resolved_config,
            output_table=output_table,
            hash_namespace=hash_namespace,
        )

    def dependencies(self) -> dict:
        return {"market_bars": self.market_bars}

    def update(self) -> pd.DataFrame:
        last = self.update_statistics.max_time_index_value
        read_start = _as_utc(self.config.offset_start)
        if last is not None:
            lookback_days = max(45, self.config.window * 3)
            read_start = _as_utc(last) - pd.Timedelta(days=lookback_days)
        bars = self._read_bars(read_start)
        return build_market_metric_frame(
            bars,
            window=self.config.window,
            annualization_periods=self.config.annualization_periods,
            after=last,
        )

    def _read_bars(self, read_start: pd.Timestamp) -> pd.DataFrame:
        """Read the published bars in small pages, retrying a stalled read once."""

        attempt = 1
        while True:
            try:
                return self.market_bars.get_df_between_dates(
                    start_date=read_start.to_pydatetime(),
                    dimension_filters={"asset_identifier": list(self.config.symbols)},
                    page_size=BAR_READ_PAGE_SIZE,
                    deadline_seconds=BAR_READ_DEADLINE_SECONDS,
                )
            except (TransferDeadlineError, TransferRetryExhausted) as error:
                if attempt >= BAR_READ_ATTEMPTS:
                    raise
                attempt += 1
                self.logger.warning(
                    f"Reading the published bars stopped ({type(error).__name__}); "
                    f"retrying the read, attempt {attempt} of {BAR_READ_ATTEMPTS}."
                )
