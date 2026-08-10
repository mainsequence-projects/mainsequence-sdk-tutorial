"""Print the rows that all tutorial consumers read."""

from __future__ import annotations

import json

from mainsequence_sdk_tutorial.consumers import daily_price_rows


def main() -> None:
    print(json.dumps(daily_price_rows(), indent=2))


if __name__ == "__main__":
    main()
