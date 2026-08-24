from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from mainsequence.client.models_helpers import ResourceReleaseKind

from mainsequence_sdk_tutorial.contracts import EXPECTED_PROJECT_UID, EXPECTED_REPOSITORY
from mainsequence_sdk_tutorial.integration_testing.sdk_adapter import (
    SDKIntegrationAdapter,
    _api_origin,
    _provider_table_contract,
    _string_value,
    _workflow_release_sources,
)
from mainsequence_sdk_tutorial.migrations import migration


def test_release_enum_uses_wire_value() -> None:
    assert _string_value(ResourceReleaseKind.FAST_API) == "fastapi"


def test_api_origin_comes_from_the_sdk_endpoint() -> None:
    assert _api_origin("https://dev.example.test/api/v1") == "https://dev.example.test"


def test_adapter_accepts_the_sdk_resolved_status_literal(monkeypatch, tmp_path) -> None:
    context = SimpleNamespace(
        status="resolved",
        detail="",
        project_uid=EXPECTED_PROJECT_UID,
        canonical_repository_identity=EXPECTED_REPOSITORY,
        repository_branch="main",
        project_branch_uid="00000000-0000-4000-8000-000000000201",
        organization_project_environment_uid="00000000-0000-4000-8000-000000000202",
    )
    monkeypatch.setattr(
        "mainsequence_sdk_tutorial.integration_testing.sdk_adapter.get_project_runtime_context",
        lambda *, project_dir: context,
    )

    assert SDKIntegrationAdapter(tmp_path)._context() is context


def test_current_workflow_sources_are_unique_and_complete() -> None:
    project_root = Path(__file__).resolve().parents[2]
    sources = _workflow_release_sources(project_root)

    assert ("fastapi", "af669e94-7e49-4f6e-9e41-55d6ba413644") in sources
    assert ("streamlit_dashboard", "1d3e413f-1ff0-4c66-902d-de68724c0239") in sources
    assert len(sources) == 2


def test_provider_contract_includes_every_model_and_registry() -> None:
    identifiers, dependencies, ranks = _provider_table_contract()
    registry = str(migration.alembic_registry.__metatable_identifier__)
    models = {str(model.__metatable_identifier__) for model in migration.metatable_models}

    assert identifiers == models | {registry}
    assert dependencies[registry] == set()
    assert all(registry in dependencies[identifier] for identifier in models)
    assert ranks[registry] > max(ranks[identifier] for identifier in models)
