"""Small, bounded message contract for the tutorial's interactive WebSocket."""

from __future__ import annotations

import datetime
import random
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class RandomWalkAction(StrEnum):
    """Commands accepted from the connected browser."""

    START = "start"
    STOP = "stop"


class RandomWalkCommand(BaseModel):
    """One deliberately small browser-to-API command."""

    model_config = ConfigDict(extra="forbid")

    action: RandomWalkAction


class RandomWalkEventType(StrEnum):
    """Application events sent by the simulated-price stream."""

    READY = "random_walk.ready"
    STARTED = "random_walk.started"
    POINT = "random_walk.point"
    STOPPED = "random_walk.stopped"
    COMPLETED = "random_walk.completed"
    ERROR = "random_walk.error"


class RandomWalkViewer(BaseModel):
    """Public identity supplied by the authenticated Main Sequence runtime."""

    model_config = ConfigDict(extra="forbid")

    uid: str
    username: str | None = None


class RandomWalkPoint(BaseModel):
    """One simulated observation suitable for both a chart and a table."""

    model_config = ConfigDict(extra="forbid")

    sequence: int = Field(ge=0)
    simulated_price: float = Field(gt=0)
    change: float
    observed_at: datetime.datetime


class RandomWalkEvent(BaseModel):
    """Server-to-browser event for the interactive tutorial stream."""

    model_config = ConfigDict(extra="forbid")

    event: RandomWalkEventType
    viewer: RandomWalkViewer
    repository_branch: str
    status: str
    message: str
    interval_ms: int = Field(gt=0)
    max_points: int = Field(gt=0)
    point: RandomWalkPoint | None = None


def next_random_walk_point(
    *,
    current_price: float,
    sequence: int,
    random_source: random.Random,
    observed_at: datetime.datetime | None = None,
) -> RandomWalkPoint:
    """Advance a synthetic price by one small normally distributed step."""

    change = round(random_source.gauss(0.0, 0.35), 2)
    simulated_price = round(max(0.01, current_price + change), 2)
    return RandomWalkPoint(
        sequence=sequence,
        simulated_price=simulated_price,
        change=round(simulated_price - current_price, 2),
        observed_at=observed_at or datetime.datetime.now(datetime.UTC),
    )
