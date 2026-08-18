"""Application-owned personalization keyed by the authenticated public user UID."""

from __future__ import annotations

import datetime
from typing import Any, Literal

from mainsequence.client import MetaTable
from mainsequence.meta_tables.compiled_sql.v1 import build_operation
from pydantic import BaseModel, ConfigDict

from .contracts import (
    DEFAULT_EXPERIENCE_LEVEL,
    DEFAULT_PREFERRED_METRIC,
    DEFAULT_PREFERRED_SYMBOL,
    USER_PROFILE_TABLE_IDENTIFIER,
)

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
    operation = build_operation(
        operation="select",
        sql=f"""
            SELECT
                user_uid,
                experience_level,
                preferred_symbol,
                preferred_metric,
                updated_at
            FROM {profile_table.physical_table_name}
            WHERE user_uid = %(user_uid)s
            LIMIT 1
        """,
        parameters={"user_uid": user_uid},
        scope={
            "tables": [
                {
                    "meta_table_uid": profile_table.uid,
                    "alias": "tutorial_user_profile",
                    "access": "read",
                }
            ]
        },
        limits={"max_rows": 1, "statement_timeout_ms": 15000},
    )
    result = MetaTable.execute_operation(operation)
    rows = result.get("rows") if isinstance(result, dict) else None
    if not rows:
        return None
    return StoredUserProfile.model_validate(rows[0])


def save_user_preferences(user_uid: str, preferences: UserPreferences) -> StoredUserProfile:
    """Upsert preferences for the authenticated user; callers cannot choose another UID."""

    profile_table = _profile_table()
    operation = build_operation(
        operation="insert",
        sql=f"""
            INSERT INTO {profile_table.physical_table_name}
                (user_uid, experience_level, preferred_symbol, preferred_metric, updated_at)
            VALUES
                (
                    %(user_uid)s,
                    %(experience_level)s,
                    %(preferred_symbol)s,
                    %(preferred_metric)s,
                    CURRENT_TIMESTAMP
                )
            ON CONFLICT (user_uid) DO UPDATE SET
                experience_level = EXCLUDED.experience_level,
                preferred_symbol = EXCLUDED.preferred_symbol,
                preferred_metric = EXCLUDED.preferred_metric,
                updated_at = CURRENT_TIMESTAMP
            RETURNING
                user_uid,
                experience_level,
                preferred_symbol,
                preferred_metric,
                updated_at
        """,
        parameters={"user_uid": user_uid, **preferences.model_dump()},
        scope={
            "tables": [
                {
                    "meta_table_uid": profile_table.uid,
                    "alias": "tutorial_user_profile",
                    "access": "write",
                }
            ]
        },
        limits={"max_rows": 1, "statement_timeout_ms": 15000},
    )
    result: Any = MetaTable.execute_operation(operation)
    rows = result.get("rows") if isinstance(result, dict) else None
    if not isinstance(rows, list) or len(rows) != 1:
        raise RuntimeError("Saving tutorial user preferences did not return exactly one row.")
    return StoredUserProfile.model_validate(rows[0])
