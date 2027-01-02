from __future__ import annotations

import datetime
from types import SimpleNamespace
from uuid import UUID

from metatables import RuntimeContext
from metatables.client import runtime_context

from mainsequence_sdk_tutorial import table_connection, user_profiles
from mainsequence_sdk_tutorial.user_profiles import UserPreferences

USER_UID = "8f5d6b54-2f5e-4a8b-bb10-0b17f3f4c123"
DATA_SOURCE_UID = "data-source-uid"


def _offline_sqlite_runtime(monkeypatch) -> None:
    """Run the real compiler offline; never ask a MetaTables API for its runtime."""

    context = RuntimeContext(
        git_source=None,
        dialect="sqlite",
        paramstyle="qmark",
        data_source={"uid": DATA_SOURCE_UID},
        default_schema="main",
    )
    monkeypatch.setattr(table_connection, "get_runtime_context", lambda: context)
    monkeypatch.setattr(runtime_context, "get_runtime_context", lambda: context)


def _profile_table() -> SimpleNamespace:
    return SimpleNamespace(
        uid="profile-table-uid",
        relation=(user_profiles.TutorialUserProfile.__table__.schema, "user_profile"),
        physical_schema=None,
        data_source_uid=DATA_SOURCE_UID,
    )


def test_read_user_profile_compiles_one_row_select(monkeypatch) -> None:
    operations = []
    _offline_sqlite_runtime(monkeypatch)
    monkeypatch.setattr(user_profiles.MetaTable, "get", lambda **_kwargs: _profile_table())
    monkeypatch.setattr(
        user_profiles.MetaTable,
        "execute_operation",
        lambda operation: operations.append(operation) or {"rows": []},
    )

    assert user_profiles.read_user_profile(USER_UID) is None
    assert operations[0].operation == "select"
    assert UUID(USER_UID).hex in operations[0].statement.parameters
    assert operations[0].data_source_uid == DATA_SOURCE_UID
    assert operations[0].dialect == "sqlite"
    assert operations[0].limits.max_rows == 1


def test_save_user_preferences_compiles_one_row_upsert(monkeypatch) -> None:
    operations = []
    _offline_sqlite_runtime(monkeypatch)
    monkeypatch.setattr(user_profiles.MetaTable, "get", lambda **_kwargs: _profile_table())
    monkeypatch.setattr(
        user_profiles.MetaTable,
        "execute_operation",
        lambda operation: (
            operations.append(operation)
            or {
                "rows": [
                    {
                        "user_uid": USER_UID,
                        "experience_level": "advanced",
                        "preferred_symbol": "IWM",
                        "preferred_metric": "daily_return",
                        "updated_at": datetime.datetime(2026, 8, 17, 12, 0, tzinfo=datetime.UTC),
                    }
                ]
            }
        ),
    )

    saved = user_profiles.save_user_preferences(
        USER_UID,
        UserPreferences(
            experience_level="advanced",
            preferred_symbol="IWM",
            preferred_metric="daily_return",
        ),
    )

    assert saved.user_uid == USER_UID
    assert saved.preferred_symbol == "IWM"
    assert operations[0].operation == "insert"
    assert "ON CONFLICT (user_uid) DO UPDATE" in operations[0].statement.sql
    assert UUID(USER_UID).hex in operations[0].statement.parameters
    assert operations[0].data_source_uid == DATA_SOURCE_UID
    assert operations[0].limits.max_rows == 1
