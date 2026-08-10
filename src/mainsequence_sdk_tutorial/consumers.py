"""One shared read path for the script, FastAPI API, and Streamlit dashboard."""

from __future__ import annotations

from typing import Any

import pandas as pd
from mainsequence.meta_tables import APIDataNode

from .contracts import DAILY_PRICE_TABLE_IDENTIFIER


def read_daily_price_frame() -> pd.DataFrame:
    """Read the published DailyPrice table through its logical identifier."""

    data = APIDataNode.build_from_identifier(DAILY_PRICE_TABLE_IDENTIFIER)
    return data.get_df_between_dates()


def daily_price_rows(frame: pd.DataFrame | None = None) -> list[dict[str, Any]]:
    """Convert the published frame into JSON-friendly, sorted rows."""

    resolved = read_daily_price_frame() if frame is None else frame
    if resolved.empty:
        return []
    table = resolved.reset_index().sort_values(["time_index", "asset_identifier"])
    rows: list[dict[str, Any]] = []
    for record in table.to_dict(orient="records"):
        time_index = pd.Timestamp(record["time_index"])
        rows.append(
            {
                "time_index": time_index.isoformat(),
                "asset_identifier": str(record["asset_identifier"]),
                "close": float(record["close"]),
            }
        )
    return rows
