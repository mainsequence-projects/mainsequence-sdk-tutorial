from __future__ import annotations

import json

import pytest

from mainsequence_sdk_tutorial.watch_market_refresh import (
    RefreshStreamVerificationError,
    observe_market_refresh,
)

JOB_RUN_UID = "00000000-0000-4000-8000-000000000999"
RELEASE_UID = "00000000-0000-4000-8000-000000000888"
USER_UID = "8f5d6b54-2f5e-4a8b-bb10-0b17f3f4c123"
ORIGIN = "https://00000000-0000-4000-8000-000000000777.site-dev.main-sequence.app"
PATH = f"/ws/market-refresh/{JOB_RUN_UID}"


def _event(event: str, status: str) -> str:
    return json.dumps(
        {
            "event": event,
            "viewer": {"uid": USER_UID, "username": "jose"},
            "data_state": "stale",
            "job_name": "MainSequence SDK Tutorial - Market Pipeline Update",
            "job_run": {
                "uid": JOB_RUN_UID,
                "status": status,
                "execution_start": "2026-09-12T20:00:00+00:00",
                "execution_end": None,
                "response_status": None,
                "triggered_by": "manual",
                "commit_hash": "abc123",
            },
            "latest_observation_at": "2026-09-11T00:00:00+00:00",
            "repository_branch": "development",
            "message": f"The run is {status}.",
            "stale_after_seconds": 86400,
        }
    )


class FakeClient:
    def __init__(self, *, path: str = PATH) -> None:
        self.path = path
        self.calls: list[tuple[str, str, dict]] = []

    def request(self, method: str, path: str, *, json: dict):
        self.calls.append((method, path, json))
        return {
            "resource_release_uid": RELEASE_UID,
            "origin": ORIGIN,
            "path": self.path,
            "websocket_url": f"wss://{RELEASE_UID}.fapi-dev.main-sequence.app{PATH}",
            "subprotocol": "mainsequence.ws-ticket.secret-value-never-printed",
        }


class FakeWebSocket:
    def send(self, message):
        assert json.loads(message) == {"proof": "test-proof"}

    def __init__(self, messages: list[str]) -> None:
        self.messages = iter(messages)

    def recv(self, *, timeout: float):
        assert timeout == 30
        return next(self.messages)


class FakeConnectionContext:
    def __init__(self, websocket: FakeWebSocket) -> None:
        self.websocket = websocket

    def __enter__(self):
        return self.websocket

    def __exit__(self, *_args):
        return False


def test_live_observer_uses_ticket_without_exposing_it(monkeypatch) -> None:
    from types import SimpleNamespace

    def answer(method, path, timeout):
        assert method == "POST" and path == f"/market/refresh/{JOB_RUN_UID}/watch/{USER_UID}"
        return SimpleNamespace(status_code=200, json=lambda: {"proof": "test-proof"})

    monkeypatch.setattr(
        "mainsequence_sdk_tutorial.watch_market_refresh.ResourceRelease.get_by_uid",
        lambda uid: SimpleNamespace(request=answer),
    )
    client = FakeClient()
    connector_calls: list[tuple[str, dict]] = []

    def connector(url: str, **kwargs):
        connector_calls.append((url, kwargs))
        return FakeConnectionContext(
            FakeWebSocket(
                [
                    json.dumps({"event": "watch.challenge", "nonce": USER_UID}),
                    _event("connection.ready", "PENDING"),
                    _event("market_refresh.status", "RUNNING"),
                    _event("market_refresh.finished", "SUCCEEDED"),
                ]
            )
        )

    events = observe_market_refresh(
        job_run_uid=JOB_RUN_UID,
        origin=ORIGIN,
        resource_release_uid=RELEASE_UID,
        expected_repository_branch="development",
        timeout_seconds=30,
        client=client,
        connector=connector,
    )

    assert client.calls == [
        (
            "POST",
            f"resource-releases/{RELEASE_UID}/websocket-ticket/",
            {"origin": ORIGIN, "path": PATH},
        )
    ]
    assert connector_calls[0][1]["origin"] == ORIGIN
    assert connector_calls[0][1]["subprotocols"] == [
        "mainsequence.ws-ticket.secret-value-never-printed",
        "mainsequence.ws-bridge.v1",
    ]
    assert [event["event"] for event in events] == [
        "connection.ready",
        "market_refresh.status",
        "market_refresh.finished",
    ]
    assert "secret-value-never-printed" not in json.dumps(events)


def test_live_observer_rejects_ticket_for_another_path() -> None:
    with pytest.raises(
        RefreshStreamVerificationError,
        match="different path",
    ):
        observe_market_refresh(
            job_run_uid=JOB_RUN_UID,
            origin=ORIGIN,
            resource_release_uid=RELEASE_UID,
            expected_repository_branch="development",
            client=FakeClient(path="/ws/another-run"),
            connector=lambda *_args, **_kwargs: None,
        )
