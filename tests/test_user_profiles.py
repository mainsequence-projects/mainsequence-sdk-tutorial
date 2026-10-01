from __future__ import annotations

import datetime
from types import SimpleNamespace
from uuid import UUID

from mainsequence_sdk_tutorial import table_connection, user_profiles
from mainsequence_sdk_tutorial.user_profiles import UserPreferences

USER_UID = "8f5d6b54-2f5e-4a8b-bb10-0b17f3f4c123"


def test_read_user_profile_builds_one_row_read_scope(monkeypatch) -> None:
    profile_table = SimpleNamespace(
        uid="profile-table-uid",
        physical_table_name="profile_table",
        physical_schema=None,
        data_source_uid="data-source-uid",
    )
    operations = []
    monkeypatch.setattr(
        table_connection,
        "get_runtime_context",
        lambda: SimpleNamespace(data_source={"uid": "data-source-uid"}, dialect="sqlite"),
    )
    monkeypatch.setattr(user_profiles.MetaTable, "get", lambda **_kwargs: profile_table)
    monkeypatch.setattr(
        user_profiles.MetaTable,
        "execute_operation",
        lambda operation: operations.append(operation) or {"rows": []},
    )

    assert user_profiles.read_user_profile(USER_UID) is None
    assert operations[0].operation == "select"
    assert UUID(USER_UID).hex in operations[0].statement.parameters.values()
    assert operations[0].data_source_uid == "data-source-uid"
    assert operations[0].dialect == "sqlite"
    assert operations[0].limits.max_rows == 1


def test_save_user_preferences_builds_scoped_upsert(monkeypatch) -> None:
    profile_table = SimpleNamespace(
        uid="profile-table-uid",
        physical_table_name="profile_table",
        physical_schema=None,
        data_source_uid="data-source-uid",
    )
    operations = []
    monkeypatch.setattr(
        table_connection,
        "get_runtime_context",
        lambda: SimpleNamespace(data_source={"uid": "data-source-uid"}, dialect="sqlite"),
    )
    monkeypatch.setattr(user_profiles.MetaTable, "get", lambda **_kwargs: profile_table)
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
    assert operations[0].statement.parameters["user_uid"] == UUID(USER_UID).hex
    assert operations[0].data_source_uid == "data-source-uid"
    assert operations[0].limits.max_rows == 1
