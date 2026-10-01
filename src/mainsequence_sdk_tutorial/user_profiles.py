"""Application-owned personalization keyed by the authenticated public user UID."""

from __future__ import annotations

import datetime
from typing import Literal
from uuid import UUID

from metatables import MetaTable
from metatables.compiled_sql.v1 import compile_sqlalchemy_statement, dialect_upsert
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from .contracts import (
    DEFAULT_EXPERIENCE_LEVEL,
    DEFAULT_PREFERRED_METRIC,
    DEFAULT_PREFERRED_SYMBOL,
    USER_PROFILE_TABLE_IDENTIFIER,
)
from .models import TutorialUserProfile
from .table_connection import resolved_sql_table

ExperienceLevel = Literal["beginner", "comfortable", "advanced"]
PreferredSymbol = Literal["SPY", "QQQ", "IWM"]
PreferredMetric = Literal["daily_return", "return_20d", "realized_volatility_20d"]


class UserPreferences(BaseModel):
    """Fields the tutorial application owns and may change for one user."""

    model_config = ConfigDict(extra="forbid")

    experience_level: ExperienceLevel = DEFAULT_EXPERIENCE_LEVEL
    preferred_symbol: PreferredSymbol = DEFAULT_PREFERRED_SYMBOL
    preferred_metric: PreferredMetric = DEFAULT_PREFERRED_METRIC


class StoredUserProfile(UserPreferences):
    """Persisted application profile returned by the governed MetaTable operation."""

    user_uid: str
    updated_at: datetime.datetime | None = None


def default_user_preferences() -> UserPreferences:
    """Return documented defaults without creating data as a side effect of GET."""

    return UserPreferences()


def _profile_table() -> MetaTable:
    return MetaTable.get(identifier=USER_PROFILE_TABLE_IDENTIFIER)


def read_user_profile(user_uid: str) -> StoredUserProfile | None:
    """Read only the application profile belonging to the authenticated user UID."""

    profile_table = _profile_table()
    table, source_uid, dialect = resolved_sql_table(profile_table, TutorialUserProfile)
    operation = compile_sqlalchemy_statement(
        select(table).where(table.c.user_uid == UUID(user_uid)).limit(1),
        operation="select",
        data_source_uid=source_uid,
        dialect=dialect,
        limits={"max_rows": 1, "statement_timeout_ms": 15000},
    )
    result = MetaTable.execute_operation(operation)
    rows = result.get("rows") if isinstance(result, dict) else None
    if not rows:
        return None
    row = dict(rows[0])
    row["user_uid"] = str(UUID(str(row["user_uid"])))
    return StoredUserProfile.model_validate(row)


def save_user_preferences(user_uid: str, preferences: UserPreferences) -> StoredUserProfile:
    """Upsert preferences for the authenticated user; callers cannot choose another UID."""

    profile_table = _profile_table()
    table, source_uid, dialect = resolved_sql_table(profile_table, TutorialUserProfile)
    statement = dialect_upsert(
        table,
        {"user_uid": UUID(user_uid), **preferences.model_dump(), "updated_at": func.now()},
        key_columns=["user_uid"],
        dialect=dialect,
    )
    operation = compile_sqlalchemy_statement(
        statement,
        operation="insert",
        data_source_uid=source_uid,
        dialect=dialect,
        limits={"max_rows": 1, "statement_timeout_ms": 15000},
    )
    MetaTable.execute_operation(operation)
    saved = read_user_profile(user_uid)
    if saved is None:
        raise RuntimeError("Saving tutorial user preferences did not return exactly one row.")
    return saved
