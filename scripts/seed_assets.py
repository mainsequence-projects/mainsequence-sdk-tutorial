"""Backward entrypoint; use ``seed_instruments.py`` in the current tutorial."""

from __future__ import annotations

import json

from mainsequence_sdk_tutorial.fixtures import seed_instruments


def main() -> None:
    print(json.dumps(seed_instruments(), indent=2, default=str))


if __name__ == "__main__":
    main()
