"""Streamlit consumer of the same API contract used by Command Center."""

from __future__ import annotations

import json
import os
from urllib.parse import urlencode
from urllib.request import urlopen

import pandas as pd
import streamlit as st

DEFAULT_API_BASE_URL = "http://127.0.0.1:8001"


@st.cache_data(ttl=300)
def fetch_json(api_base_url: str, path: str, query: dict | None = None) -> dict:
    url = f"{api_base_url.rstrip('/')}{path}"
    if query:
        url = f"{url}?{urlencode(query)}"
    with urlopen(url, timeout=15) as response:  # noqa: S310 - learner-selected local/release URL
        return json.load(response)


def fetch_tabular_frame(api_base_url: str, path: str, query: dict | None = None) -> dict:
    payload = fetch_json(api_base_url, path, query)
    if payload.get("status") != "ready" or not isinstance(payload.get("rows"), list):
        raise ValueError(f"{path} did not return core.tabular_frame@v1")
    return payload


st.set_page_config(page_title="Tutorial market pipeline", layout="wide")
st.title("One connected market-data product")
st.caption("Yahoo bars → measured returns and volatility → FastAPI → this dashboard")

api_base_url = st.sidebar.text_input(
    "Tutorial API base URL",
    value=os.getenv("TUTORIAL_API_BASE_URL", DEFAULT_API_BASE_URL),
    help="Use the local FastAPI URL while learning, then the released API URL after deployment.",
)
symbol = st.sidebar.selectbox("ETF", ["SPY", "QQQ", "IWM"])

try:
    deployment = fetch_json(api_base_url, "/deployment-context")
    latest_payload = fetch_tabular_frame(api_base_url, "/market/latest", {"symbol": symbol})
    bars_payload = fetch_tabular_frame(
        api_base_url,
        "/market/bars",
        {"symbol": symbol, "max_rows": 120},
    )
    metrics_payload = fetch_tabular_frame(
        api_base_url,
        "/market/metrics",
        {"symbol": symbol, "max_rows": 120},
    )
except Exception as exc:
    st.error(f"The tutorial API could not be read: {exc}")
    st.info("Start checkpoint 7's FastAPI command, confirm /health, then refresh this page.")
    st.stop()

experience = deployment.get("experience", {})
experience_label = str(experience.get("label") or "UNKNOWN RUNTIME")
experience_message = str(experience.get("message") or "")
if experience.get("key") == "development-preview":
    st.warning(f"{experience_label} — {experience_message}")
else:
    st.caption(f"{experience_label} — {experience_message}")
st.sidebar.caption(
    "API branch: "
    f"{deployment.get('repository_branch') or 'unknown'} · "
    f"context: {deployment.get('context_source') or 'unknown'}"
)

latest = pd.DataFrame(latest_payload["rows"])
bars = pd.DataFrame(bars_payload["rows"])
metrics = pd.DataFrame(metrics_payload["rows"])
if latest.empty or bars.empty or metrics.empty:
    st.warning("The API is healthy, but the pipeline has not published enough data yet.")
    st.stop()

for frame in (latest, bars, metrics):
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], unit="ms", utc=True)

snapshot = latest.iloc[-1]
first, second, third, fourth = st.columns(4)
first.metric("Adjusted close", f"${snapshot['adjusted_close']:,.2f}")
second.metric("Daily return", f"{snapshot['daily_return']:.2%}")
third.metric("20-session return", f"{snapshot['return_20d']:.2%}")
fourth.metric("20-session volatility", f"{snapshot['realized_volatility_20d']:.2%}")

price_tab, measurement_tab, rows_tab = st.tabs(["Price", "Measurements", "Contract rows"])
with price_tab:
    st.line_chart(bars.set_index("timestamp")[["adjusted_close"]])
with measurement_tab:
    st.line_chart(
        metrics.set_index("timestamp")[[
            "daily_return",
            "return_20d",
            "realized_volatility_20d",
        ]]
    )
with rows_tab:
    st.write("These are the exact row-oriented values returned to Command Center.")
    st.dataframe(latest, width="stretch", hide_index=True)
