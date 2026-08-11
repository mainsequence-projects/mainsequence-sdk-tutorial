"""Seed the three real ETF instruments after applying migrations."""

from __future__ import annotations

import json

from mainsequence_sdk_tutorial.fixtures import seed_instruments


def main() -> None:
    print(json.dumps(seed_instruments(), indent=2, default=str))


if __name__ == "__main__":
    main()
