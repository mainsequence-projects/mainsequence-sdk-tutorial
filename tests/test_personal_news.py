"""Source-level safety checks; these do not replace the hosted two-user acceptance gate."""

import asyncio
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from mainsequence_sdk_tutorial import personal_news as news

PERSON = "8f5d6b54-2f5e-4a8b-bb10-0b17f3f4c123"
SECRET = "00000000-0000-4000-8000-000000000123"
KEY = "test-only-provider-canary-never-publish"


class Platform:
    def __init__(self, *, list_status=200, detail_status=200, exists=True, refused=False, value=KEY):
        self.calls = []
        self.value = value
        self.list_status, self.detail_status = list_status, detail_status
        self.exists, self.refused = exists, refused

    async def request(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        if self.refused:
            raise PermissionError(KEY)
        name = news.PERSONAL_NEWS_SECRET_PREFIX + PERSON
        if path == "/api/v1/secrets/":
            assert kwargs == {"params": {"name": name}}
            return httpx.Response(
                self.list_status,
                json={
                    "results": [{"uid": SECRET, "name": name}] if self.exists else [],
                    "count": int(self.exists),
                    "next": None,
                },
            )
        assert path == f"/api/v1/secrets/{SECRET}/"
        return httpx.Response(
            self.detail_status, json={"uid": SECRET, "name": name, "value": self.value}
        )


def setup(monkeypatch, platform):
    monkeypatch.setattr(news, "current_requester", lambda: SimpleNamespace(uid=PERSON))

    def client(*, delegation):
        assert delegation == "required"
        return platform

    monkeypatch.setattr(news, "platform_client", client)


def test_missing_requester_sends_nothing(monkeypatch):
    monkeypatch.setattr(news, "current_requester", lambda: None)
    monkeypatch.setattr(
        news, "platform_client", lambda **_: pytest.fail("No requester must send nothing")
    )
    assert asyncio.run(news.personal_news(fetch=True))["status"] == "requester_required"


@pytest.mark.parametrize(
    ("options", "status", "calls"),
    [
        ({"exists": False}, "connection_required", 1),
        ({"list_status": 403}, "access_unavailable", 1),
        ({"detail_status": 404}, "access_unavailable", 2),
        ({"detail_status": 403}, "access_unavailable", 2),
        ({"value": ""}, "invalid_key", 2),
        ({"refused": True}, "delegation_refused", 1),
    ],
)
def test_refused_and_missing_credentials_never_call_provider(
    monkeypatch, options, status, calls, caplog
):
    platform = Platform(**options)
    setup(monkeypatch, platform)
    monkeypatch.setattr(news, "_headlines", lambda *_: pytest.fail("Provider must not be called"))
    result = asyncio.run(news.personal_news(fetch=True))
    assert result["status"] == status
    assert len(platform.calls) == calls
    assert all(method == "GET" for method, *_ in platform.calls)
    if status in {"connection_required", "invalid_key"}:
        assert "Main Sequence Foundry → Secrets" in result["message"]
        assert "Never paste the key in chat" in result["message"]
        assert ("create" in result["message"].lower()) == (status == "connection_required")
        assert ("replace" in result["message"].lower()) == (status == "invalid_key")
    else:
        assert not {"create", "replace"} & set(result["message"].lower().split())
    assert KEY not in json.dumps(result) + caplog.text


def test_connection_check_reads_metadata_only(monkeypatch):
    platform = Platform()
    setup(monkeypatch, platform)
    assert asyncio.run(news.personal_news(fetch=False))["status"] == "connected"
    assert len(platform.calls) == 1


@pytest.mark.parametrize("mode", ["success", "error", "reflection", "redirect", "oversize"])
def test_provider_contract_and_no_credentials_in_results(monkeypatch, mode, caplog):
    setup(monkeypatch, Platform())
    factory = httpx.AsyncClient

    def provider(request):
        assert request.url == httpx.URL(news.PERSONAL_NEWS_URL + "?category=general")
        assert request.headers["X-Finnhub-Token"] == KEY
        if mode == "error":
            raise httpx.ConnectError(KEY, request=request)
        if mode == "redirect":
            return httpx.Response(302, headers={"location": "https://other.invalid"})
        if mode == "oversize":
            return httpx.Response(200, content=b"a" * 1_048_577)
        return httpx.Response(
            200,
            json=[
                {
                    "headline": KEY if mode == "reflection" else "General market news",
                    "source": "Example",
                    "datetime": 1720000000,
                    "url": "https://news.example/article",
                    "ignored_key": KEY,
                }
            ],
        )

    monkeypatch.setattr(
        news.httpx,
        "AsyncClient",
        lambda **kwargs: factory(**kwargs, transport=httpx.MockTransport(provider)),
    )
    result = asyncio.run(news.personal_news(fetch=True))
    assert result["status"] == (
        "ready"
        if mode == "success"
        else "unsafe_provider_response"
        if mode == "reflection"
        else "unavailable"
        if mode == "error"
        else "provider_unavailable"
    )
    assert KEY not in json.dumps(result) + caplog.text
    if mode == "success":
        assert set(result["articles"][0]) == {"headline", "source", "published_at", "url"}


@pytest.mark.parametrize("http_status", [401, 403, 429, 503])
def test_finnhub_rejection_is_not_a_missing_secret(monkeypatch, http_status, caplog):
    setup(monkeypatch, Platform())
    factory = httpx.AsyncClient
    requests = []

    def provider(request):
        requests.append(request.url)
        return httpx.Response(http_status, text=KEY)

    monkeypatch.setattr(
        news.httpx, "AsyncClient",
        lambda **kwargs: factory(**kwargs, transport=httpx.MockTransport(provider)),
    )
    result = asyncio.run(news.personal_news(fetch=True))
    assert len(requests) == 1
    assert KEY not in json.dumps(result) + caplog.text
    assert "create" not in result["message"].lower()
    if http_status == 401:
        assert result["status"] == "invalid_key"
        assert "existing Secret" in result["message"]
        assert "same name and Environment" in result["message"]
    else:
        assert result["status"] == "provider_unavailable"
        assert "replace" not in result["message"].lower()


def test_cancellation_stops_before_platform(monkeypatch):
    setup(monkeypatch, Platform())
    monkeypatch.setattr(news, "platform_client", lambda **_: pytest.fail("Cancelled request sent"))
    assert (
        asyncio.run(
            news.personal_news(fetch=True, signal=SimpleNamespace(is_cancelled=lambda: True))
        )["status"]
        == "cancelled"
    )


def test_real_tau_extension_rejects_selector_arguments():
    path = Path(".tau/extensions/personal_briefing/extension.py")
    spec = importlib.util.spec_from_file_location("personal_briefing_test", path)
    extension = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(extension)
    tools = []
    extension.setup(SimpleNamespace(register_tool=tools.append))
    assert {tool.name for tool in tools} == {"tutorial_news_connection", "tutorial_personal_news"}
    for tool in tools:
        assert tool.parameters == {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        }
        result = asyncio.run(tool.execute_fn("call", {"user_uid": PERSON}))
        assert result.details["status"] == "invalid_arguments"
