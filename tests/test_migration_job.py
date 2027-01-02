from __future__ import annotations

import importlib
import runpy
import sys
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest

from mainsequence_sdk_tutorial import data_cli
from mainsequence_sdk_tutorial.contracts import (
    ALEMBIC_VERSION_TABLE_NAME,
    METATABLE_NAMESPACE,
    MIGRATION_JOB_ENTRYPOINT,
    MIGRATION_NAMESPACE,
    MIGRATION_PROVIDER,
)

CODE_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
JOB_MODULE = "scripts.migrate_tutorial"


@pytest.fixture
def upgrade_calls(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Replace the MetaTables client call before the Job module binds it."""

    calls: list[str] = []

    def upgrade_application(provider: str) -> dict[str, object]:
        calls.append(provider)
        return {"revision": "0003", "migrated": len(calls) == 1, "data_source_uid": "ds-1"}

    monkeypatch.setattr("metatables.upgrade_application", upgrade_application)
    return calls


@pytest.fixture
def migration_job(
    upgrade_calls: list[str], monkeypatch: pytest.MonkeyPatch
) -> Iterator[ModuleType]:
    monkeypatch.delitem(sys.modules, JOB_MODULE, raising=False)
    yield importlib.import_module(JOB_MODULE)
    sys.modules.pop(JOB_MODULE, None)


def test_importing_the_migration_job_migrates_nothing(
    migration_job: ModuleType, upgrade_calls: list[str]
) -> None:
    assert upgrade_calls == []
    assert migration_job.PROVIDERS == (MIGRATION_PROVIDER,)


def test_migration_job_applies_every_owned_provider_and_reports_it(
    migration_job: ModuleType, upgrade_calls: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    migration_job.main()
    migration_job.main()

    assert upgrade_calls == [MIGRATION_PROVIDER, MIGRATION_PROVIDER]
    assert capsys.readouterr().out.splitlines() == [
        f"{MIGRATION_PROVIDER}: 0003 (migrated) on ds-1",
        f"{MIGRATION_PROVIDER}: 0003 (already current) on ds-1",
    ]


def test_the_provider_keeps_its_history_and_declares_its_branch_role() -> None:
    from mainsequence_sdk_tutorial.migrations import migration

    # The applied Alembic history is bound to this provider key and version table.
    assert migration.migration_provider_key == f"mainsequence_sdk_tutorial:{MIGRATION_NAMESPACE}"
    assert migration.alembic_registry.__alembic_version_table_name__ == ALEMBIC_VERSION_TABLE_NAME
    # Every workload of the branch holds `editor` on its own namespace; nobody grants it.
    assert migration.branch_access == {METATABLE_NAMESPACE: "editor"}


def test_the_platform_runs_the_job_entrypoint_as_a_script(
    upgrade_calls: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert MIGRATION_JOB_ENTRYPOINT == "scripts/migrate_tutorial.py"

    runpy.run_path(str(CODE_REPOSITORY_ROOT / MIGRATION_JOB_ENTRYPOINT), run_name="__main__")

    assert upgrade_calls == [MIGRATION_PROVIDER]
    assert "0003 (migrated)" in capsys.readouterr().out


def test_a_failed_migration_fails_the_job(
    migration_job: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing_upgrade(provider: str) -> dict[str, object]:
        raise RuntimeError("finalization failed")

    monkeypatch.setattr(migration_job, "upgrade_application", failing_upgrade)

    with pytest.raises(RuntimeError, match="finalization failed"):
        migration_job.main()


def test_application_surfaces_never_migrate_at_startup() -> None:
    for path in sorted((CODE_REPOSITORY_ROOT / "api").rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        assert "upgrade_application" not in source, path
        assert "apply_tutorial_migrations" not in source, path


@pytest.mark.parametrize("action", ["migrate", "verify"])
def test_data_cli_refuses_hosted_migration_and_verification(
    action: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def unexpected(**_kwargs: object) -> None:
        raise AssertionError("No MetaTables connection may be configured.")

    monkeypatch.setattr(data_cli, "configure_tutorial_tables", unexpected)

    with pytest.raises(SystemExit) as exit_info:
        data_cli.main([action])

    assert exit_info.value.code == 2
    assert f"{action} requires --local" in capsys.readouterr().err


def test_hosted_migrate_points_to_the_deployment_job(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit):
        data_cli.main(["migrate"])

    assert "deployment workflow's migration Job" in capsys.readouterr().err


def test_local_migrate_runs_the_client_operation(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    configured: list[bool] = []
    monkeypatch.setattr(
        data_cli, "configure_tutorial_tables", lambda *, local: configured.append(local)
    )
    monkeypatch.setattr(
        "mainsequence_sdk_tutorial.migration_operations.apply_tutorial_migrations",
        lambda: {"revision": "0003", "migrated": False},
    )

    assert data_cli.main(["--local", "migrate"]) == 0

    assert configured == [True]
    assert '"revision": "0003"' in capsys.readouterr().out
