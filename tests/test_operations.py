from __future__ import annotations

from mainsequence_sdk_tutorial import operations


def test_market_pipeline_seeds_instruments_before_running_graph(monkeypatch) -> None:
    calls: list[str] = []

    monkeypatch.setattr(
        operations,
        "seed_instruments",
        lambda: calls.append("seed") or [{}, {}, {}],
    )

    class FakeMetricUpdater:
        update_hash = "tutorial-update-hash"

        def __init__(self) -> None:
            calls.append("construct")

        def run(self, *, debug_mode: bool, force_update: bool):
            calls.append("run")
            assert debug_mode is True
            assert force_update is True
            return ["first metric", "second metric"]

    monkeypatch.setattr(operations, "DailyMarketMetric", FakeMetricUpdater)

    result = operations.run_market_pipeline()

    assert calls == ["seed", "construct", "run"]
    assert result["instruments_seeded"] == 3
    assert result["update_hash"] == "tutorial-update-hash"
    assert result["metric_rows_returned"] == 2
