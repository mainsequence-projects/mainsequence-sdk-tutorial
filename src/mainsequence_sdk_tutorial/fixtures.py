"""Idempotent seed operation for the tutorial instrument master."""

from __future__ import annotations

from typing import Any

from mainsequence.client import MetaTable
from mainsequence.meta_tables.compiled_sql.v1 import build_operation

from .contracts import ASSET_TABLE_IDENTIFIER, TUTORIAL_INSTRUMENTS


def seed_instruments() -> list[dict[str, Any]]:
    """Create or refresh the three real ETF instruments used by every checkpoint."""

    asset_table = MetaTable.get(identifier=ASSET_TABLE_IDENTIFIER)
    spy, qqq, iwm = TUTORIAL_INSTRUMENTS
    operation = build_operation(
        operation="insert",
        sql=f"""
            INSERT INTO {asset_table.physical_table_name}
                (uid, asset_identifier, display_name)
            VALUES
                (%(spy_uid)s, %(spy_symbol)s, %(spy_name)s),
                (%(qqq_uid)s, %(qqq_symbol)s, %(qqq_name)s),
                (%(iwm_uid)s, %(iwm_symbol)s, %(iwm_name)s)
            ON CONFLICT (asset_identifier) DO UPDATE SET
                display_name = EXCLUDED.display_name
            RETURNING uid, asset_identifier, display_name
        """,
        parameters={
            "spy_uid": str(spy.uid),
            "spy_symbol": spy.symbol,
            "spy_name": spy.display_name,
            "qqq_uid": str(qqq.uid),
            "qqq_symbol": qqq.symbol,
            "qqq_name": qqq.display_name,
            "iwm_uid": str(iwm.uid),
            "iwm_symbol": iwm.symbol,
            "iwm_name": iwm.display_name,
        },
        scope={
            "tables": [
                {
                    "meta_table_uid": asset_table.uid,
                    "alias": "instrument",
                    "access": "write",
                }
            ]
        },
        limits={"max_rows": 3, "statement_timeout_ms": 15000},
    )
    result = MetaTable.execute_operation(operation)
    rows = result.get("rows") if isinstance(result, dict) else None
    if not isinstance(rows, list) or len(rows) != 3:
        raise RuntimeError("Instrument seed did not return the three expected rows.")
    return rows


# The old name remains callable for already-deployed revision-0001 entrypoints.
seed_assets = seed_instruments
