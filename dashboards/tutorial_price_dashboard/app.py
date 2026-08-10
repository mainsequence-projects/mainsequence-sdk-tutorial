"""Streamlit consumer of the canonical DailyPrice MetaTable."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from mainsequence_sdk_tutorial.consumers import daily_price_rows
from mainsequence_sdk_tutorial.contracts import DAILY_PRICE_TABLE_IDENTIFIER

st.set_page_config(page_title="Tutorial daily prices", layout="wide")
st.title("Tutorial daily prices")
st.caption(f"Published table: `{DAILY_PRICE_TABLE_IDENTIFIER}`")

rows = daily_price_rows()
if not rows:
    st.warning("No prices exist yet. Complete checkpoint 4, then refresh this page.")
    st.stop()

frame = pd.DataFrame(rows)
frame["time_index"] = pd.to_datetime(frame["time_index"], utc=True)
chart = frame.pivot(index="time_index", columns="asset_identifier", values="close")

st.line_chart(chart)
st.dataframe(frame, use_container_width=True, hide_index=True)
