"""Canonical Job entrypoint for the DailyPrice DataNode."""

from __future__ import annotations

from mainsequence_sdk_tutorial.contracts import DAILY_PRICE_TABLE_IDENTIFIER
from mainsequence_sdk_tutorial.daily_price import DailyPrice


def main() -> None:
    node = DailyPrice()
    result = node.run(debug_mode=True, force_update=True)
    row_count = len(result) if hasattr(result, "__len__") else None
    print(
        {
            "identifier": DAILY_PRICE_TABLE_IDENTIFIER,
            "update_hash": node.update_hash,
            "rows_returned": row_count,
        }
    )


if __name__ == "__main__":
    main()
