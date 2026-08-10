"""FastAPI consumer of the already-published tutorial data."""

from __future__ import annotations

from fastapi import FastAPI

from mainsequence_sdk_tutorial.consumers import daily_price_rows
from mainsequence_sdk_tutorial.contracts import DAILY_PRICE_TABLE_IDENTIFIER

app = FastAPI(
    title="MainSequence SDK tutorial prices",
    description="A consumer of the canonical DailyPrice MetaTable.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "daily_price_identifier": DAILY_PRICE_TABLE_IDENTIFIER,
    }


@app.get("/prices")
def prices() -> list[dict]:
    return daily_price_rows()
