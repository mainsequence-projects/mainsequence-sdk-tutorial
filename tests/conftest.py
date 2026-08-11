from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

FIXTURE_PATH = (
    Path(__file__).parent
    / "fixtures"
    / "yahoo_spy_qqq_iwm_2026-06-15_2026-07-17.csv"
)


@pytest.fixture
def market_bars_frame() -> pd.DataFrame:
    table = pd.read_csv(FIXTURE_PATH, parse_dates=["date"])
    table = table.rename(columns={"date": "time_index", "symbol": "asset_identifier"})
    table["time_index"] = pd.to_datetime(table["time_index"], utc=True)
    return table.set_index(["time_index", "asset_identifier"]).sort_index()
