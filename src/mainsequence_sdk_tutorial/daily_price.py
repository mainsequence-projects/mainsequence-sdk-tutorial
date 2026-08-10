"""Deterministic DailyPrice DataNode used by every consumer in the tutorial."""

from __future__ import annotations

import datetime

import pandas as pd
from mainsequence.meta_tables import DataNode, DataNodeConfiguration
from pydantic import Field

from .contracts import TUTORIAL_END, TUTORIAL_PRICES, TUTORIAL_START
from .models import DailyPriceStorage


class DailyPriceConfig(DataNodeConfiguration):
    """The intentionally small update range for this beginner product."""

    start_date: datetime.datetime = Field(
        default=TUTORIAL_START,
        description="First UTC day included by this deterministic tutorial updater.",
    )
    end_date: datetime.datetime = Field(
        default=TUTORIAL_END,
        description="Last UTC day included by this deterministic tutorial updater.",
    )


def _as_utc(value: datetime.datetime | pd.Timestamp) -> pd.Timestamp:
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        return timestamp.tz_localize("UTC")
    return timestamp.tz_convert("UTC")


def build_daily_price_frame(
    *,
    start_date: datetime.datetime = TUTORIAL_START,
    end_date: datetime.datetime = TUTORIAL_END,
    after: datetime.datetime | None = None,
) -> pd.DataFrame:
    """Return canonical rows in the exact shape expected by DailyPriceStorage."""

    start = _as_utc(start_date)
    end = _as_utc(end_date)
    last = _as_utc(after) if after is not None else None
    observations = [
        observation
        for observation in TUTORIAL_PRICES
        if start <= _as_utc(observation.time_index) <= end
        and (last is None or _as_utc(observation.time_index) > last)
    ]
    if not observations:
        return pd.DataFrame()

    index = pd.MultiIndex.from_arrays(
        [
            pd.DatetimeIndex(
                [observation.time_index for observation in observations],
                dtype="datetime64[ns, UTC]",
            ),
            [observation.asset_identifier for observation in observations],
        ],
        names=["time_index", "asset_identifier"],
    )
    return pd.DataFrame(
        {"close": [observation.close for observation in observations]},
        index=index,
    )


class DailyPrice(DataNode):
    """Publish the fixed tutorial rows once, then return no work on a safe rerun."""

    def __init__(self, config: DailyPriceConfig | None = None):
        resolved_config = config or DailyPriceConfig()
        super().__init__(config=resolved_config, storage_table=DailyPriceStorage)

    def dependencies(self) -> dict:
        return {}

    def update(self) -> pd.DataFrame:
        last = self.update_statistics.max_time_index_value
        return build_daily_price_frame(
            start_date=self.config.start_date,
            end_date=self.config.end_date,
            after=last,
        )
