"""Exercise the real MCP ASGI mount/lifespan with local test authentication, not live acceptance."""

import asyncio
import importlib.util
import json
from dataclasses import asdict
from pathlib import Path

import pandas as pd
import pytest
from mainsequence.client import User
from metatables import ApiStartingError
from starlette.testclient import TestClient

from api.tutorial_api import main
from mainsequence_sdk_tutorial import tutorial_mcp
from mainsequence_sdk_tutorial.tutorial_lookup import (
    checkpoint_section,
    list_checkpoints,
    load_sections,
    search_sections,
)

TUTORIAL_PATH = Path(__file__).resolve().parents[1] / "docs" / "index.md"
DOCUMENTATION_TOOLS = {"tutorial_list_checkpoints", "tutorial_get_checkpoint", "tutorial_search"}


@pytest.fixture
def client(local_platform, monkeypatch):
    # Each ASGI process gets its own MCP session manager, which runs only once.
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


def call_tool(client, name, arguments=None):
    return call(client, "tools/call", {"name": name, "arguments": arguments or {}})


def payload(result):
    assert not result.get("isError"), result
    return json.loads(result["content"][0]["text"])


def error_text(result):
    assert result["isError"] is True
    return " ".join(item["text"] for item in result["content"])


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
    assert initialized["serverInfo"]["name"] == "MainSequence tutorial"
    catalog = call(client, "tools/list")
    assert {tool["name"] for tool in catalog["tools"]} == DOCUMENTATION_TOOLS | {
        "get_access_context",
        "get_market_snapshot",
    }
    # Every operation only reads; none accepts an identity, UID, token or path argument.
    for tool in catalog["tools"]:
        assert tool["annotations"]["readOnlyHint"] is True
        assert tool["annotations"]["destructiveHint"] is False
        assert tool["inputSchema"]["additionalProperties"] is False
        assert set(tool["inputSchema"].get("properties", {})) <= {
            "checkpoint",
            "query",
            "limit",
            "symbol",
        }
    context = payload(call_tool(client, "get_access_context"))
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


def test_mcp_reports_empty_data_and_rejects_unlisted_symbol(client, monkeypatch, operator):
    monkeypatch.setattr(tutorial_mcp, "read_daily_market_bar_frame", lambda **_: pd.DataFrame())
    monkeypatch.setattr(tutorial_mcp, "read_daily_market_metric_frame", lambda **_: pd.DataFrame())
    result = call_tool(client, "get_market_snapshot", {"symbol": "SPY"})
    assert payload(result)["status"] == "no_data"
    invalid = call_tool(client, "get_market_snapshot", {"symbol": "BAD-SYMBOL-VALUE"})
    text = error_text(invalid)
    assert "symbol" in text
    assert "BAD-SYMBOL-VALUE" not in text


def test_mcp_keeps_service_wake_distinct_from_empty_data(client, monkeypatch, operator):
    def waking(**kwargs):
        raise ApiStartingError("private diagnostic")

    monkeypatch.setattr(tutorial_mcp, "read_daily_market_bar_frame", waking)
    result = payload(call_tool(client, "get_market_snapshot", {"symbol": "SPY"}))
    assert result["status"] == "unavailable"
    assert result["code"] == "dependency_starting"
    assert "private diagnostic" not in str(result)


def test_market_reads_run_off_the_event_loop_as_the_verified_caller(
    operator,
    client, local_platform, monkeypatch
):
    seen = []

    def read_bars(**_):
        try:
            asyncio.get_running_loop()
            on_event_loop = True
        except RuntimeError:
            on_event_loop = False
        seen.append((on_event_loop, User.get_logged_user().uid))
        return pd.DataFrame()

    monkeypatch.setattr(tutorial_mcp, "read_daily_market_bar_frame", read_bars)
    monkeypatch.setattr(tutorial_mcp, "read_daily_market_metric_frame", lambda **_: pd.DataFrame())
    assert payload(call_tool(client, "get_market_snapshot"))["symbol"] == "SPY"
    assert seen == [(False, local_platform.uid)]


def test_mcp_documentation_tools_return_the_canonical_lookup_evidence(client):
    _, sections = load_sections(str(TUTORIAL_PATH))

    checkpoints = payload(call_tool(client, "tutorial_list_checkpoints"))
    assert checkpoints["schema_version"] == "1"
    assert checkpoints["source"] == "docs/index.md"
    assert checkpoints["checkpoints"] == list_checkpoints(sections)

    checkpoint = payload(call_tool(client, "tutorial_get_checkpoint", {"checkpoint": 10}))
    assert checkpoint["section"] == asdict(checkpoint_section(sections, 10))

    search = payload(
        call_tool(client, "tutorial_search", {"query": "automatic deployment", "limit": 3})
    )
    assert search["matches"] == search_sections(sections, "automatic deployment", 3)
    assert 1 <= len(search["matches"]) <= 3


@pytest.mark.parametrize(
    ("name", "arguments", "rejected"),
    [
        ("tutorial_get_checkpoint", {"checkpoint": 987654}, "987654"),
        ("tutorial_get_checkpoint", {"checkpoint": -987654}, "-987654"),
        ("tutorial_get_checkpoint", {"checkpoint": "not-a-number-value"}, "not-a-number-value"),
        ("tutorial_search", {"query": "!!! ??? ..."}, "!!! ??? ..."),
        ("tutorial_search", {"query": "deployment", "limit": 98765}, "98765"),
    ],
)
def test_mcp_documentation_errors_never_quote_the_arguments(client, name, arguments, rejected):
    assert rejected not in error_text(call_tool(client, name, arguments))


@pytest.mark.parametrize(
    ("name", "arguments"),
    [
        ("get_access_context", {"user_uid": "00000000-0000-4000-8000-000000000123"}),
        ("tutorial_list_checkpoints", {"path": "../AGENTS.md"}),
        ("get_market_snapshot", {"symbol": "SPY", "token": "never-echo-this-value"}),
    ],
)
def test_mcp_tools_reject_arguments_outside_their_schema(client, name, arguments):
    text = error_text(call_tool(client, name, arguments))
    assert "Unexpected arguments" in text
    assert all(str(value) not in text for value in arguments.values() if value != "SPY")
