from __future__ import annotations

import asyncio
import datetime
import json

import pytest
from pydantic import ValidationError

from api.tutorial_api import main
from mainsequence_sdk_tutorial.random_walk import (
    RandomWalkCommand,
    next_random_walk_point,
)

USER_UID = "8f5d6b54-2f5e-4a8b-bb10-0b17f3f4c123"
# The platform gateway forwards the human whose one-time ticket opened the connection.
WEBSOCKET_CALLER = {"X-User-UID": USER_UID, "X-Username": "jose"}


class FixedRandom:
    def gauss(self, _mean: float, _standard_deviation: float) -> float:
        return 0.347


def _sent_events(messages: list[dict]) -> list[dict]:
    return [
        json.loads(message["text"])
        for message in messages
        if message["type"] == "websocket.send"
    ]


def test_random_walk_command_accepts_only_start_or_stop() -> None:
    assert RandomWalkCommand.model_validate({"action": "start"}).action == "start"
    assert RandomWalkCommand.model_validate({"action": "stop"}).action == "stop"

    with pytest.raises(ValidationError):
        RandomWalkCommand.model_validate({"action": "pause"})
    with pytest.raises(ValidationError):
        RandomWalkCommand.model_validate({"action": "start", "user_uid": USER_UID})


def test_random_walk_point_is_small_positive_and_timestamped() -> None:
    observed_at = datetime.datetime(2026, 9, 13, 12, 0, tzinfo=datetime.UTC)

    point = next_random_walk_point(
        current_price=100.0,
        sequence=1,
        random_source=FixedRandom(),
        observed_at=observed_at,
    )

    assert point.sequence == 1
    assert point.simulated_price == 100.35
    assert point.change == 0.35
    assert point.observed_at == observed_at


def test_random_walk_stream_starts_emits_a_point_and_stops(
    monkeypatch,
    websocket_session,
) -> None:
    wait_calls = 0

    async def wait_once_before_stop(tasks, *, timeout):
        nonlocal wait_calls
        assert timeout == main.RANDOM_WALK_INTERVAL_SECONDS
        wait_calls += 1
        if wait_calls == 1:
            return set(), tasks
        await asyncio.sleep(0)
        return tasks, set()

    monkeypatch.setattr(main.asyncio, "wait", wait_once_before_stop)
    monkeypatch.setattr(main, "_repository_branch", lambda: "development")
    monkeypatch.setattr(main.random, "Random", FixedRandom)

    messages = websocket_session(
        main.app,
        path="/ws/random-walk",
        headers=WEBSOCKET_CALLER,
        commands=[{"action": "start"}, {"action": "stop"}],
    )
    sent = _sent_events(messages)

    assert messages[0] == {"type": "websocket.accept", "subprotocol": None, "headers": []}
    assert messages[-1] == {"type": "websocket.close", "code": 1000, "reason": ""}
    assert [event["event"] for event in sent] == [
        "random_walk.ready",
        "random_walk.started",
        "random_walk.point",
        "random_walk.stopped",
    ]
    point = sent[2]["point"]
    assert point["sequence"] == 1
    assert point["simulated_price"] == 100.35
    assert point["change"] == 0.35
    assert sent[0]["viewer"] == {"uid": USER_UID, "username": "jose"}
    assert all(event["repository_branch"] == "development" for event in sent)
    serialized = str(sent).lower()
    assert "organization_environment_uid" not in serialized
    assert "code_repository_branch_uid" not in serialized
    assert "credential" not in serialized
    assert "ticket" not in serialized


@pytest.mark.parametrize(
    ("offered", "selected"),
    [
        (["tutorial.random-walk.v1"], "tutorial.random-walk.v1"),
        (["chat.v2", "tutorial.random-walk.v1"], "tutorial.random-walk.v1"),
        (["chat.v2"], None),
        (["Tutorial.Random-Walk.V1"], None),
    ],
)
def test_random_walk_stream_selects_its_subprotocol_only_when_offered(
    monkeypatch,
    websocket_session,
    offered,
    selected,
) -> None:
    monkeypatch.setattr(main, "_repository_branch", lambda: "development")

    messages = websocket_session(
        main.app,
        path="/ws/random-walk",
        headers=WEBSOCKET_CALLER,
        commands=[{"action": "stop"}],
        subprotocols=offered,
    )

    assert messages[0] == {"type": "websocket.accept", "subprotocol": selected, "headers": []}
    assert messages[-1] == {"type": "websocket.close", "code": 1000, "reason": ""}
    assert [event["event"] for event in _sent_events(messages)] == [
        "random_walk.ready",
        "random_walk.stopped",
    ]


def test_random_walk_stream_rejects_an_invalid_command(monkeypatch, websocket_session) -> None:
    monkeypatch.setattr(main, "_repository_branch", lambda: "main")

    messages = websocket_session(
        main.app,
        path="/ws/random-walk",
        headers=WEBSOCKET_CALLER,
        commands=[{"action": "pause"}],
    )

    assert messages[-1] == {"type": "websocket.close", "code": 1003, "reason": ""}
    assert [event["event"] for event in _sent_events(messages)] == [
        "random_walk.ready",
        "random_walk.error",
    ]
