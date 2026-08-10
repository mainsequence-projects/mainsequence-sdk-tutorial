"""Seed the two deterministic Asset rows after applying migrations."""

from __future__ import annotations

import json

from mainsequence_sdk_tutorial.fixtures import seed_assets


def main() -> None:
    print(json.dumps(seed_assets(), indent=2, default=str))


if __name__ == "__main__":
    main()
