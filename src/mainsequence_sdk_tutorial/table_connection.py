"""Keep platform identity separate from the MetaTables API's storage binding."""

from __future__ import annotations

from typing import Any

from metatables import MetaTable, configure_local_client, get_runtime_context, get_runtime_status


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


def catalog_table(model: type) -> MetaTable:
    """Find the declared relation in this API's active DataSource."""
    table = model.__table__
    source_uid = (get_runtime_context().data_source or {}).get("uid")
    if not source_uid:
        raise RuntimeError("The MetaTables API has no active DataSource.")
    return MetaTable.get(
        namespace=table.schema,
        physical_table_name=table.name,
        data_source__uid=str(source_uid),
    )


def resolved_sql_table(resource: Any, model: type):
    """Compile against a resolved catalog binding, not a guessed physical name."""

    context = get_runtime_context()
    source = context.data_source or {}
    source_uid = str(source.get("uid") or "")
    resource_source_uid = str(resource.data_source_uid or "")
    if not source_uid or source_uid != resource_source_uid:
        raise RuntimeError("The tutorial table is not in the active MetaTables DataSource.")
    table = model.__table__
    if resource.relation != (table.schema, table.name):
        raise RuntimeError("Unexpected tutorial table in the active MetaTables DataSource.")
    return table, source_uid, context.dialect
