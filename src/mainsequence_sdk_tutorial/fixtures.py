"""Idempotent seed operation for the tutorial Asset MetaTable."""

from __future__ import annotations

from typing import Any

from mainsequence.client import MetaTable
from mainsequence.meta_tables.compiled_sql.v1 import build_operation

from .contracts import ASSET_TABLE_IDENTIFIER, TUTORIAL_ASSETS


def seed_assets() -> list[dict[str, Any]]:
    """Create or refresh the two deterministic Asset rows."""

    asset_table = MetaTable.get(identifier=ASSET_TABLE_IDENTIFIER)
    first, second = TUTORIAL_ASSETS
    operation = build_operation(
        operation="insert",
        sql=f"""
            INSERT INTO {asset_table.physical_table_name}
                (uid, asset_identifier, display_name)
            VALUES
                (%(uid_a)s, %(identifier_a)s, %(display_name_a)s),
                (%(uid_b)s, %(identifier_b)s, %(display_name_b)s)
            ON CONFLICT (asset_identifier) DO UPDATE SET
                display_name = EXCLUDED.display_name
            RETURNING uid, asset_identifier, display_name
        """,
        parameters={
            "uid_a": str(first.uid),
            "identifier_a": first.identifier,
            "display_name_a": first.display_name,
            "uid_b": str(second.uid),
            "identifier_b": second.identifier,
            "display_name_b": second.display_name,
        },
        scope={
            "tables": [
                {
                    "meta_table_uid": asset_table.uid,
                    "alias": "asset",
                    "access": "write",
                }
            ]
        },
        limits={"max_rows": 2, "statement_timeout_ms": 15000},
    )
    result = MetaTable.execute_operation(operation)
    rows = result.get("rows") if isinstance(result, dict) else None
    if not isinstance(rows, list) or len(rows) != 2:
        raise RuntimeError("Asset seed did not return the two expected rows.")
    return rows
