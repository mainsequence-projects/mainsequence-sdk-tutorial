from __future__ import annotations

import asyncio
import datetime
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from api.tutorial_api import main
from mainsequence_sdk_tutorial.random_walk import (
    RandomWalkCommand,
    next_random_walk_point,
)

USER_UID = "8f5d6b54-2f5e-4a8b-bb10-0b17f3f4c123"


class FixedRandom:
    def gauss(self, _mean: float, _standard_deviation: float) -> float:
        return 0.347


class FakeWebSocket:
    def __init__(self, commands: list[dict]) -> None:
        self.state = SimpleNamespace(
            user_uid=USER_UID,
            user=SimpleNamespace(uid=USER_UID, username="jose"),
        )
        self.commands = iter(commands)
        self.accepted = False
        self.sent: list[dict] = []
        self.close_code: int | None = None

    async def accept(self) -> None:
        self.accepted = True

    async def send_json(self, payload: dict) -> None:
        self.sent.append(payload)

    async def receive_json(self) -> dict:
        return next(self.commands)

    async def close(self, *, code: int) -> None:
        self.close_code = code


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


def test_random_walk_stream_starts_emits_a_point_and_stops(monkeypatch) -> None:
    websocket = FakeWebSocket([{"action": "start"}, {"action": "stop"}])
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

    asyncio.run(main.random_walk_stream(websocket))

    assert websocket.accepted
    assert websocket.close_code == 1000
    assert [event["event"] for event in websocket.sent] == [
        "random_walk.ready",
        "random_walk.started",
        "random_walk.point",
        "random_walk.stopped",
    ]
    point = websocket.sent[2]["point"]
    assert point["sequence"] == 1
    assert point["simulated_price"] == 100.35
    assert point["change"] == 0.35
    assert websocket.sent[0]["viewer"] == {"uid": USER_UID, "username": "jose"}
    assert all(event["repository_branch"] == "development" for event in websocket.sent)
    serialized = str(websocket.sent).lower()
    assert "organization_environment_uid" not in serialized
    assert "code_repository_branch_uid" not in serialized
    assert "credential" not in serialized
    assert "ticket" not in serialized


def test_random_walk_stream_rejects_an_invalid_command(monkeypatch) -> None:
    websocket = FakeWebSocket([{"action": "pause"}])
    monkeypatch.setattr(main, "_repository_branch", lambda: "main")

    asyncio.run(main.random_walk_stream(websocket))

    assert websocket.close_code == 1003
    assert [event["event"] for event in websocket.sent] == [
        "random_walk.ready",
        "random_walk.error",
    ]
