"""Keep platform identity separate from the MetaTables API's storage binding."""

from __future__ import annotations

from typing import Any

from metatables import configure_local_client, get_runtime_status
from metatables.runtime_context import get_runtime_context
from sqlalchemy import MetaData


def configure_tutorial_tables(*, local: bool = False) -> None:
    """Select local transport explicitly and fail closed before local writes."""

    if not local:
        return
    configure_local_client()
    state = get_runtime_status()
    source = state.get("data_source") or {}
    bootstrap = state.get("bootstrap") or {}
    if not (
        state.get("local_mode") is True
        and state.get("dialect") == "sqlite"
        and source.get("class_type") == "sqlite"
        and source.get("uid")
        and bootstrap.get("active") is True
        and bootstrap.get("status") == "ready"
        and not state.get("data_source_error")
    ):
        raise RuntimeError("Tutorial local operations require an initialized local SQLite runtime.")


def resolved_sql_table(resource: Any, model: type):
    """Compile against a resolved catalog binding, not a guessed physical name."""

    context = get_runtime_context()
    source = context.data_source or {}
    source_uid = str(source.get("uid") or "")
    resource_source_uid = str(resource.data_source_uid or "")
    if not source_uid or source_uid != resource_source_uid:
        raise RuntimeError("The tutorial table is not in the active MetaTables DataSource.")
    table = model.__table__.to_metadata(
        MetaData(), name=resource.physical_table_name, schema=resource.physical_schema
    )
    return table, source_uid, context.dialect
