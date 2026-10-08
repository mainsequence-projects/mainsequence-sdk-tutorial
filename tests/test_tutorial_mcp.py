"""Exercise the real MCP ASGI mount/lifespan with local test authentication, not live acceptance."""

import json

import pytest
from starlette.testclient import TestClient

from api.tutorial_api import main
from mainsequence_sdk_tutorial import tutorial_mcp


@pytest.fixture
def client(local_platform, monkeypatch):
    # Each ASGI process gets its own MCP manager: FastMCP managers are single-use.
    import importlib.util

    spec = importlib.util.spec_from_file_location("mcp_test_api", main.__file__)
    api = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(api)
    monkeypatch.setattr(
        tutorial_mcp, "deployment_context", lambda: {"repository_branch": "development"}
    )
    with TestClient(
        api.app,
        headers={
            "Authorization": local_platform.authorization,
            "Accept": "application/json, text/event-stream",
        },
    ) as value:
        yield value


def call(client, method, params=None):
    response = client.post(
        "/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
    )
    assert response.status_code == 200, response.text
    return response.json()["result"]


def test_mcp_catalog_and_verified_person(client, local_platform):
    initialized = call(
        client,
        "initialize",
        {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "tutorial-check", "version": "1"},
        },
    )
    assert initialized["serverInfo"]["name"] == "Tutorial market data"
    catalog = call(client, "tools/list")
    assert {tool["name"] for tool in catalog["tools"]} == {
        "get_access_context",
        "get_market_snapshot",
    }
    result = call(client, "tools/call", {"name": "get_access_context", "arguments": {}})
    assert not result.get("isError")
    context = json.loads(result["content"][0]["text"])
    assert context["caller_uid"] == local_platform.uid
    assert context["requester_uid"] is None
    assert context["deployment"]["repository_branch"] == "development"


def test_mcp_requires_auth_and_correct_method_and_origin(client):
    client.headers.pop("Authorization")
    assert client.post("/mcp", json={}).status_code == 401


def test_mcp_rejects_get_and_wrong_origin(client):
    assert client.get("/mcp").status_code == 405
    assert (
        client.post("/mcp", headers={"Origin": "https://wrong.example"}, json={}).status_code == 403
    )


def test_mcp_reports_empty_data_and_rejects_unlisted_symbol(client, monkeypatch):
    import pandas as pd

    monkeypatch.setattr(tutorial_mcp, "read_daily_market_bar_frame", lambda **_: pd.DataFrame())
    monkeypatch.setattr(tutorial_mcp, "read_daily_market_metric_frame", lambda **_: pd.DataFrame())
    result = call(
        client, "tools/call", {"name": "get_market_snapshot", "arguments": {"symbol": "SPY"}}
    )
    assert json.loads(result["content"][0]["text"])["status"] == "no_data"
    invalid = call(
        client, "tools/call", {"name": "get_market_snapshot", "arguments": {"symbol": "BAD"}}
    )
    assert invalid["isError"] is True
