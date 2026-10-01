"""Run this application's own Alembic provider in the client process."""

from __future__ import annotations

from importlib.util import find_spec
from typing import Any

from .contracts import MIGRATION_PROVIDER


def apply_tutorial_migrations() -> dict[str, Any]:
    """Reserve, run local revision code, and finalize using the selected API."""

    if find_spec("metatables.migrations.runner") is None:
        raise RuntimeError(
            "This MetaTables build lacks application-owned client migrations. "
            "Install the matching client/API release before running this checkpoint."
        )
    from metatables import upgrade_application

    result = upgrade_application(MIGRATION_PROVIDER, revision="head")
    if not result.get("ok"):
        raise RuntimeError(
            "Tutorial migration finalization did not succeed; inspect its table results."
        )
    return result
