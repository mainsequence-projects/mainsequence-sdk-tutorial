from __future__ import annotations

from apis.tutorial_api import main
from mainsequence_sdk_tutorial.contracts import DAILY_PRICE_TABLE_IDENTIFIER


def test_health_names_the_canonical_table() -> None:
    assert main.health() == {
        "status": "ok",
        "daily_price_identifier": DAILY_PRICE_TABLE_IDENTIFIER,
    }


def test_prices_returns_shared_consumer_rows(monkeypatch) -> None:
    expected = [
        {
            "time_index": "2026-01-05T00:00:00+00:00",
            "asset_identifier": "TUTORIAL_ASSET_A",
            "close": 100.0,
        }
    ]
    monkeypatch.setattr(main, "daily_price_rows", lambda: expected)
    assert main.prices() == expected
