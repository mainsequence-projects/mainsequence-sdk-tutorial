"""Read-only MCP application over the same published market product as the HTTP API."""

from __future__ import annotations

import datetime
from typing import Literal

from mainsequence.client import User
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from .command_center_api import latest_market_tabular_frame
from .consumers import read_daily_market_bar_frame, read_daily_market_metric_frame
from .deployment_context import deployment_context


def create_tutorial_mcp() -> FastMCP:
    # Main Sequence routes the release host and install_mcp enforces authenticated
    # POST and Origin policy. FastMCP's localhost-only guard would reject that host.
    mcp = FastMCP(
        "Tutorial market data",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )

    @mcp.tool()
    def get_access_context() -> dict:
        """Show the verified caller, optional requesting person, and this API's branch."""
        caller = User.get_logged_user()
        requester = User.get_requester()
        return {
            "caller_uid": str(caller.uid),
            "requester_uid": str(requester.uid) if requester else None,
            "deployment": deployment_context(),
            "explanation": "The caller is making the request. A requester, when present, is the person the platform verified it serves. This API cannot forward that delegation to read their Secrets.",
        }

    @mcp.tool()
    def get_market_snapshot(symbol: Literal["SPY", "QQQ", "IWM"] = "SPY") -> dict:
        """Read a latest published ETF measurement; this tool never starts a Job."""
        User.get_logged_user()
        start = datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=120)
        try:
            bars = read_daily_market_bar_frame(start_date=start, symbols=[symbol])
            metrics = read_daily_market_metric_frame(start_date=start, symbols=[symbol])
            rows = latest_market_tabular_frame(bars, metrics)["rows"]
        except Exception:
            return {
                "status": "unavailable",
                "symbol": symbol,
                "message": "Published data could not be read. Check the tutorial data pipeline; no Job was started.",
            }
        if not rows:
            return {
                "status": "no_data",
                "symbol": symbol,
                "message": "No matching observations in the last 120 days. Use the tutorial's data-refresh action before requesting a briefing.",
            }
        row = rows[0]
        age = datetime.datetime.now(datetime.UTC).timestamp() - row["timestamp"] / 1000
        return {
            "status": "stale" if age > 86400 else "ready",
            "symbol": symbol,
            "measurement": row,
            "stale_after_seconds": 86400,
            "message": "Published observations, not a live quote or a forecast. Non-trading days can make the last daily observation older than one day.",
        }

    return mcp
