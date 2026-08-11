"""Print both published datasets without recalculating either one."""

from __future__ import annotations

import json

from mainsequence_sdk_tutorial.operations import inspect_market_data


def main() -> None:
    print(json.dumps(inspect_market_data(), indent=2))


if __name__ == "__main__":
    main()
