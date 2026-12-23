from __future__ import annotations

from mainsequence_sdk_tutorial.contracts import (
    CODE_REPOSITORY_NAME,
    EXPECTED_CODE_REPOSITORY_UID,
    EXPECTED_REPOSITORY,
    MIGRATION_JOB_ENTRYPOINT,
    MIGRATION_JOB_NAME,
)
from mainsequence_sdk_tutorial.integration_testing.acceptance import (
    evaluate_rebuilt_inventory,
)
from mainsequence_sdk_tutorial.integration_testing.models import (
    Component,
    Inventory,
    InventoryResource,
    ResourceKind,
)
from mainsequence_sdk_tutorial.migrations import migration

BRANCH_UID = "11111111-1111-4111-8111-111111111111"
ENVIRONMENT_UID = "22222222-2222-4222-8222-222222222222"
CURRENT_COMMIT = "a" * 40
HISTORICAL_COMMIT = "b" * 40


def _resource(
    uid: str,
    kind: ResourceKind,
    component: Component,
    name: str,
    metadata: dict[str, object],
) -> InventoryResource:
    return InventoryResource(
        uid=uid,
        kind=kind,
        component=component,
        name=name,
        code_repository_branch_uid=None if kind is ResourceKind.META_TABLE else BRANCH_UID,
        organization_environment_uid=None if kind is ResourceKind.META_TABLE else ENVIRONMENT_UID,
        metadata=metadata,
    )


def _inventory(
    *, include_current_project_image: bool = True, include_migration_job: bool = True
) -> Inventory:
    resources = [
        _resource(
            "api-release",
            ResourceKind.RESOURCE_RELEASE,
            Component.API,
            "tutorial_api",
            {
                "automatic_deployment": True,
                "automatic_redeployment_tag_regex": None,
                "cors_allowed_origins": [
                    "https://*.site-dev.main-sequence.app",
                    "https://*.site.main-sequence.app",
                    "https://*.site-dev-t-73bcdc5a.main-sequence.app",
                ],
            },
        ),
        _resource(
            "pipeline-job",
            ResourceKind.JOB,
            Component.PIPELINE,
            "MainSequence SDK Tutorial - Market Pipeline Update",
            {
                "automatic_deployment": True,
                "automatic_redeployment_tag_regex": None,
                "commit": CURRENT_COMMIT,
            },
        ),
        _resource(
            "tutorial-harness-agent-release",
            ResourceKind.RESOURCE_RELEASE,
            Component.AGENT,
            "MainSequence Tutorial Helper",
            {
                "release_kind": "harness_agent",
                "workflow_key": "tutorial-harness-agent",
                "automatic_deployment": True,
                "automatic_redeployment_tag_regex": None,
            },
        ),
        _resource(
            "historical-runtime-image",
            ResourceKind.CODE_REPOSITORY_IMAGE,
            Component.IMAGE,
            "Runtime Image - mainsequence-sdk-tutorial",
            {
                "commit": HISTORICAL_COMMIT,
                "is_ready": True,
                "image_role": "project",
            },
        ),
    ]
    resources.extend([
        _resource(
            "briefing-release", ResourceKind.RESOURCE_RELEASE, Component.AGENT,
            "MainSequence Market Briefing Assistant",
            {"release_kind": "harness_agent", "workflow_key": "tutorial-market-briefing-agent",
             "automatic_deployment": True, "automatic_redeployment_tag_regex": None},
        ),
        _resource("helper-identity", ResourceKind.AGENT, Component.AGENT, "Helper",
                  {"workflow_key": "tutorial-harness-agent",
                   "runtime_release_uid": "tutorial-harness-agent-release"}),
        _resource("briefing-identity", ResourceKind.AGENT, Component.AGENT, "Briefing",
                  {"workflow_key": "tutorial-market-briefing-agent",
                   "runtime_release_uid": "briefing-release"}),
    ])
    if include_migration_job:
        resources.append(
            _resource(
                "migration-job",
                ResourceKind.JOB,
                Component.MIGRATION,
                MIGRATION_JOB_NAME,
                {
                    "execution_path": MIGRATION_JOB_ENTRYPOINT,
                    "automatic_deployment": True,
                    "automatic_redeployment_tag_regex": None,
                    "commit": CURRENT_COMMIT,
                },
            )
        )
    if include_current_project_image:
        resources.append(
            _resource(
                "current-project-image",
                ResourceKind.CODE_REPOSITORY_IMAGE,
                Component.IMAGE,
                "Project Image - mainsequence-sdk-tutorial",
                {
                    "commit": CURRENT_COMMIT,
                    "is_ready": True,
                    "image_role": "project",
                },
            )
        )
    identifiers = {
        str(model.__metatable_identifier__) for model in migration.metatable_models
    }
    identifiers.add(str(migration.alembic_registry.__metatable_identifier__))
    for index, identifier in enumerate(sorted(identifiers)):
        resources.append(
            _resource(
                f"table-{index}",
                ResourceKind.META_TABLE,
                Component.DATA,
                identifier,
                {
                    "identifier": identifier,
                    "migration_provider_key": migration.migration_provider_key,
                    "api_endpoint": "https://tables.example.invalid",
                    "data_source_uid": "data-source-uid",
                    "physical_table_name": f"tutorial_table_{index}",
                    "provisioning_status": "active",
                },
            )
        )
    return Inventory(
        code_repository_uid=EXPECTED_CODE_REPOSITORY_UID,
        code_repository_name=CODE_REPOSITORY_NAME,
        repository=EXPECTED_REPOSITORY,
        repository_branch="development",
        code_repository_branch_uid=BRANCH_UID,
        organization_environment_uid=ENVIRONMENT_UID,
        git_commit=CURRENT_COMMIT,
        git_dirty=False,
        backend_origin="https://example.invalid",
        resources=tuple(resources),
    )


def test_acceptance_allows_ready_images_retained_from_older_commits() -> None:
    checks = evaluate_rebuilt_inventory(_inventory())

    assert all(check.passed for check in checks)


def test_acceptance_requires_a_current_project_image() -> None:
    checks = {
        check.id: check
        for check in evaluate_rebuilt_inventory(
            _inventory(include_current_project_image=False)
        )
    }

    assert checks["current-images-ready-with-retained-history"].passed is False


def test_acceptance_requires_the_deployment_migration_job() -> None:
    checks = {
        check.id: check
        for check in evaluate_rebuilt_inventory(_inventory(include_migration_job=False))
    }

    assert checks["exact-migration-job"].passed is False
    assert checks["migration-job-automatic"].passed is False
