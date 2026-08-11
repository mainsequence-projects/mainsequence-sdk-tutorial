"""Canonical Job entrypoint for the connected bar-and-metrics DataNode tree."""

from __future__ import annotations

from mainsequence_sdk_tutorial.operations import run_market_pipeline


def main() -> None:
    print(run_market_pipeline())


if __name__ == "__main__":
    main()
