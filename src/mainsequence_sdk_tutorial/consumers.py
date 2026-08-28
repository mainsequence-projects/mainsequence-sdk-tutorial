"""Shared governed reads for scripts, FastAPI, and other consumers."""

from __future__ import annotations

import datetime
from typing import Any

import pandas as pd
from mainsequence.meta_tables import TimeIndexTableRef

from .contracts import (
    DAILY_MARKET_BAR_TABLE_IDENTIFIER,
    DAILY_MARKET_METRIC_TABLE_IDENTIFIER,
)
from .market_data import BAR_COLUMNS
from .market_metrics import METRIC_COLUMNS


def _read_published_frame(
    identifier: str,
    *,
    start_date: datetime.datetime | str | None = None,
    end_date: datetime.datetime | str | None = None,
    symbols: tuple[str, ...] | list[str] | None = None,
) -> pd.DataFrame:
    data = TimeIndexTableRef.from_identifier(identifier)
    kwargs: dict[str, Any] = {}
    if start_date is not None:
        kwargs["start_date"] = start_date
    if end_date is not None:
        kwargs["end_date"] = end_date
    if symbols:
        kwargs["dimension_filters"] = {"asset_identifier": list(symbols)}
    return data.get_df_between_dates(**kwargs)


def read_daily_market_bar_frame(
    *,
    start_date: datetime.datetime | str | None = None,
    end_date: datetime.datetime | str | None = None,
    symbols: tuple[str, ...] | list[str] | None = None,
) -> pd.DataFrame:
    """Read the published OHLCV table through its logical identifier."""

    return _read_published_frame(
        DAILY_MARKET_BAR_TABLE_IDENTIFIER,
        start_date=start_date,
        end_date=end_date,
        symbols=symbols,
    )


def read_daily_market_metric_frame(
    *,
    start_date: datetime.datetime | str | None = None,
    end_date: datetime.datetime | str | None = None,
    symbols: tuple[str, ...] | list[str] | None = None,
) -> pd.DataFrame:
    """Read the published measured-return table through its logical identifier."""

    return _read_published_frame(
        DAILY_MARKET_METRIC_TABLE_IDENTIFIER,
        start_date=start_date,
        end_date=end_date,
        symbols=symbols,
    )


def _json_rows(frame: pd.DataFrame, value_columns: tuple[str, ...]) -> list[dict[str, Any]]:
    if frame.empty:
        return []
    table = frame.reset_index().sort_values(["time_index", "asset_identifier"])
    rows: list[dict[str, Any]] = []
    for record in table.to_dict(orient="records"):
        row: dict[str, Any] = {
            "time_index": pd.Timestamp(record["time_index"]).isoformat(),
            "asset_identifier": str(record["asset_identifier"]),
        }
        for column in value_columns:
            value = record[column]
            row[column] = int(value) if column == "volume" else float(value)
        rows.append(row)
    return rows


def daily_market_bar_rows(frame: pd.DataFrame | None = None) -> list[dict[str, Any]]:
    resolved = read_daily_market_bar_frame() if frame is None else frame
    return _json_rows(resolved, BAR_COLUMNS)


def daily_market_metric_rows(frame: pd.DataFrame | None = None) -> list[dict[str, Any]]:
    resolved = read_daily_market_metric_frame() if frame is None else frame
    return _json_rows(resolved, METRIC_COLUMNS)
