"""Exercise a learner's copy without mutating the checkout or any shared runtime."""

import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from mainsequence_sdk_tutorial import contracts, repository_setup
from mainsequence_sdk_tutorial.integration_testing import sdk_adapter
from mainsequence_sdk_tutorial.repository_setup import CARD_PATH, WORKFLOW_PATH

ROOT = Path(__file__).resolve().parents[1]


def test_setup_uses_registered_name_but_teardown_stays_canonical(monkeypatch, tmp_path):
    context = SimpleNamespace(status="resolved", code_repository_uid="learner-uid")
    monkeypatch.setattr(
        repository_setup, "require_code_repository_branch_context", lambda _: context
    )
    record = SimpleNamespace(code_repository_name="another-tutorial")
    monkeypatch.setattr(repository_setup.CodeRepository, "get", lambda *, uid: record)
    with pytest.raises(SystemExit, match="another-tutorial"):
        repository_setup.check_repository()
    monkeypatch.setattr(contracts, "CODE_REPOSITORY_NAME", record.code_repository_name)
    assert repository_setup.check_repository() is context
    monkeypatch.setattr(sdk_adapter, "get_code_repository_context", lambda **_: context)
    with pytest.raises(RuntimeError, match="Unexpected CodeRepository UID"):
        sdk_adapter.SDKIntegrationAdapter(tmp_path)._context()


def test_inventory_refuses_old_public_layout(monkeypatch, tmp_path):
    source = SimpleNamespace(data_source={"uid": "tutorial-source"})
    monkeypatch.setattr(sdk_adapter, "get_runtime_context", lambda: source)
    monkeypatch.setattr(sdk_adapter, "resolve_api_endpoint", lambda: SimpleNamespace(url="local"))

    def find_tables(**filters):
        assert filters == {
            "migration_provider_key": sdk_adapter.migration.migration_provider_key,
            "data_source__uid": "tutorial-source",
        }
        identifier = contracts.ASSET_TABLE_IDENTIFIER
        return [SimpleNamespace(relation=("public", identifier), identifier=identifier)]

    monkeypatch.setattr(sdk_adapter.MetaTable, "filter", find_tables)
    with pytest.raises(RuntimeError, match=r"Unexpected tutorial table binding: public\."):
        sdk_adapter.SDKIntegrationAdapter(tmp_path)._table_resources()


def test_names_that_normalize_or_shorten_do_not_collide():
    names = ["my-app", "my_app", "My App", "my.app", "a" * 75 + "x", "a" * 75 + "y"]
    namespaces = {contracts.repository_namespace(name) for name in names}
    assert len({name.replace("-", "_") for name in namespaces}) == len(names)
    assert all(len(name) <= 46 for name in namespaces)
    assert contracts.repository_namespace("mainsequence-sdk-tutorial") == "mainsequence_sdk_tutorial"
    for reserved in ("main", "public", "db-events", "pg-market", "sqlite-data"):
        assert contracts.repository_namespace(reserved).startswith("repo_")


# Import each copy in its own interpreter: SQLAlchemy binds names at import time.
# Exercise the physical revisions only, never a developer's real MetaTables API.
APPLY_COPY = """
import sys
from pathlib import Path
from alembic import command
from metatables.migrations import alembic_config_for_provider
from mainsequence_sdk_tutorial import contracts as c
from mainsequence_sdk_tutorial.migrations import migration
from mainsequence_sdk_tutorial.repository_setup import configure
assert c.CODE_REPOSITORY_NAME == sys.argv[1]
schema = sys.argv[1].replace("-", "_")
assert migration.branch_access == {schema: "editor"}
assert migration.alembic_registry.__metatable_namespace__ == schema
assert migration.alembic_registry.__metatable_identifier__ == sys.argv[1].replace("-", "_") + ".alembic_version"
assert all(m.__metatable_namespace__ == schema for m in migration.metatable_models)
concepts = {m.__metatable_concept_name__ for m in migration.metatable_models}
assert len(concepts) == 5
if sys.argv[1] != c.REFERENCE_NAME:
    assert all(concept.startswith(sys.argv[1] + " · ") for concept in concepts)
config = alembic_config_for_provider(migration, sqlalchemy_url="sqlite+metatables:///" + sys.argv[2])
command.upgrade(config, "head")
command.upgrade(config, "head")
configure(Path.cwd(), "development", write=True)
configure(Path.cwd(), "development", write=False)
"""


def test_two_copies_share_database_not_tables_or_resource_names(tmp_path):
    db = tmp_path / "tutorial.sqlite"
    expected_tables = set()
    labels = set()
    for name in ["mainsequence-sdk-tutorial", "mainsequence-sdk-tutorial-ab12cd34"]:
        copy = tmp_path / name
        package = copy / "mainsequence_sdk_tutorial"
        shutil.copytree(
            ROOT / "src" / package.name, package, ignore=shutil.ignore_patterns("__pycache__")
        )
        path = package / "contracts.py"
        source = path.read_text().replace(
            f'CODE_REPOSITORY_NAME = "{contracts.CODE_REPOSITORY_NAME}"',
            f'CODE_REPOSITORY_NAME = "{name}"',
        )
        path.write_text(source)
        for item in [WORKFLOW_PATH, CARD_PATH]:
            (copy / item).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / item, copy / item)
        subprocess.run([sys.executable, "-c", APPLY_COPY, name, str(db)], cwd=copy, check=True)
        workflow = yaml.safe_load((copy / WORKFLOW_PATH).read_text())
        resources = {r["key"]: r["spec"] for r in workflow["resources"]}
        assert workflow["name"] == f"{name}-development"
        assert (
            workflow["execution"] == yaml.safe_load((ROOT / WORKFLOW_PATH).read_text())["execution"]
        )
        current = {
            resources["tutorial-migration-job"]["name"],
            resources["tutorial-market-pipeline-job"]["name"],
            resources["tutorial-artifact-check-job"]["name"],
            resources["tutorial-market-briefing-agent"]["agent_card"]["name"],
            json.loads((copy / CARD_PATH).read_text())["name"],
        }
        assert len(current) == 5 and labels.isdisjoint(current)
        if name != contracts.REFERENCE_NAME:
            assert all(name in label for label in current)
        labels.update(current)
        prefix = name.replace("-", "_") + "__"
        expected_tables.update(
            prefix + suffix
            for suffix in (
                "asset",
                "daily_price",
                "daily_market_bar",
                "daily_market_metric",
                "user_profile",
                "alembic_version",
            )
        )
        with sqlite3.connect(db) as connection:
            assert {
                row[0]
                for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
            } == expected_tables
            for table in expected_tables:
                assert len(table) <= 63
                if table.endswith("__alembic_version"):
                    assert connection.execute(f'SELECT version_num FROM "{table}"').fetchall() == [
                        ("0003",)
                    ]
