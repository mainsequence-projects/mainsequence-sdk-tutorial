"""Idempotent seed operation for the tutorial instrument master."""

from __future__ import annotations

from typing import Any

from metatables import MetaTable
from metatables.compiled_sql.v1 import compile_sqlalchemy_statement, dialect_upsert
from sqlalchemy import select

from .contracts import ASSET_TABLE_IDENTIFIER, TUTORIAL_INSTRUMENTS
from .models import Asset
from .table_connection import resolved_sql_table


def seed_instruments() -> list[dict[str, Any]]:
    """Create or refresh the three real ETF instruments used by every checkpoint."""

    resource = MetaTable.get(identifier=ASSET_TABLE_IDENTIFIER)
    table, source_uid, dialect = resolved_sql_table(resource, Asset)
    for instrument in TUTORIAL_INSTRUMENTS:
        statement = dialect_upsert(
            table,
            {
                "uid": instrument.uid,
                "asset_identifier": instrument.symbol,
                "display_name": instrument.display_name,
            },
            key_columns=["asset_identifier"],
            update_columns=["display_name"],
            dialect=dialect,
        )
        MetaTable.execute_operation(
            compile_sqlalchemy_statement(
                statement,
                operation="insert",
                data_source_uid=source_uid,
                dialect=dialect,
                limits={"max_rows": 3, "statement_timeout_ms": 15000},
            )
        )
    statement = (
        select(table)
        .where(
            table.c.asset_identifier.in_([instrument.symbol for instrument in TUTORIAL_INSTRUMENTS])
        )
        .order_by(table.c.asset_identifier)
    )
    operation = compile_sqlalchemy_statement(
        statement,
        operation="select",
        data_source_uid=source_uid,
        dialect=dialect,
        limits={"max_rows": 3, "statement_timeout_ms": 15000},
    )
    result = MetaTable.execute_operation(operation)
    rows = result.get("rows") if isinstance(result, dict) else None
    if not isinstance(rows, list) or len(rows) != 3:
        raise RuntimeError("Instrument seed did not return the three expected rows.")
    return rows


# The old name remains callable for already-deployed revision-0001 entrypoints.
seed_assets = seed_instruments
