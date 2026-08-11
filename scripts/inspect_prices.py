"""Backward entrypoint; use ``inspect_market_data.py`` in the current tutorial."""

import json

from mainsequence_sdk_tutorial.operations import inspect_market_data


def main() -> None:
    print(json.dumps(inspect_market_data(), indent=2))


if __name__ == "__main__":
    main()
