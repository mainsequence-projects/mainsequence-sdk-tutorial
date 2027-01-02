"""Shared governed reads for scripts, FastAPI, and other consumers."""

from __future__ import annotations

import datetime
from typing import Any

import pandas as pd
from metatables import TimeIndexTableRef, get_runtime_context

from .market_data import BAR_COLUMNS
from .market_metrics import METRIC_COLUMNS
from .models import DailyMarketBarStorage, DailyMarketMetricStorage


def _read_published_frame(
    model: type[DailyMarketBarStorage] | type[DailyMarketMetricStorage],
    *,
    start_date: datetime.datetime | str | None = None,
    end_date: datetime.datetime | str | None = None,
    symbols: tuple[str, ...] | list[str] | None = None,
) -> pd.DataFrame:
    table = model.__table__
    source_uid = (get_runtime_context().data_source or {}).get("uid")
    if not source_uid:
        raise RuntimeError("The MetaTables API has no active DataSource.")
    data = TimeIndexTableRef.from_physical_identity(
        schema=table.schema, table_name=table.name, data_source_uid=str(source_uid)
    )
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
    """Read the published OHLCV table by namespace and table name."""

    return _read_published_frame(
        DailyMarketBarStorage,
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
    """Read the published measured-return table by namespace and table name."""

    return _read_published_frame(
        DailyMarketMetricStorage,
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
