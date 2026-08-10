from __future__ import annotations

import pandas as pd

from mainsequence_sdk_tutorial.contracts import TUTORIAL_END
from mainsequence_sdk_tutorial.daily_price import build_daily_price_frame


def test_first_update_is_deterministic() -> None:
    frame = build_daily_price_frame()
    assert frame.index.names == ["time_index", "asset_identifier"]
    assert frame["close"].tolist() == [100.0, 200.0, 101.5, 198.5]
    assert str(frame.index.get_level_values("time_index").dtype) == "datetime64[ns, UTC]"


def test_safe_second_update_has_no_new_rows() -> None:
    frame = build_daily_price_frame(after=TUTORIAL_END)
    assert isinstance(frame, pd.DataFrame)
    assert frame.empty
