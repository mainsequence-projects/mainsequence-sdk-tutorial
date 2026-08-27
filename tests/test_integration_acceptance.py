from __future__ import annotations

from mainsequence_sdk_tutorial.contracts import (
    EXPECTED_PROJECT_UID,
    EXPECTED_REPOSITORY,
    PROJECT_NAME,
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
        project_branch_uid=BRANCH_UID,
        organization_environment_uid=ENVIRONMENT_UID,
        metadata=metadata,
    )


def _inventory(*, include_current_executor: bool = True) -> Inventory:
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
            "tutorial-agent",
            ResourceKind.AGENT,
            Component.AGENT,
            "MainSequence Tutorial Helper",
            {"automatic_deployment": True},
        ),
        _resource(
            "current-runtime-image",
            ResourceKind.PROJECT_IMAGE,
            Component.IMAGE,
            "Runtime Image - mainsequence-sdk-tutorial",
            {
                "commit": CURRENT_COMMIT,
                "is_ready": True,
                "image_role": "project_runtime",
            },
        ),
        _resource(
            "historical-runtime-image",
            ResourceKind.PROJECT_IMAGE,
            Component.IMAGE,
            "Runtime Image - mainsequence-sdk-tutorial",
            {
                "commit": HISTORICAL_COMMIT,
                "is_ready": True,
                "image_role": "project_runtime",
            },
        ),
    ]
    if include_current_executor:
        resources.append(
            _resource(
                "current-executor-image",
                ResourceKind.PROJECT_IMAGE,
                Component.IMAGE,
                "Project Agent Executor Image - mainsequence-sdk-tutorial",
                {
                    "commit": CURRENT_COMMIT,
                    "is_ready": True,
                    "image_role": "project_executor",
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
                },
            )
        )
    return Inventory(
        project_uid=EXPECTED_PROJECT_UID,
        project_name=PROJECT_NAME,
        repository=EXPECTED_REPOSITORY,
        repository_branch="development",
        project_branch_uid=BRANCH_UID,
        organization_environment_uid=ENVIRONMENT_UID,
        git_commit=CURRENT_COMMIT,
        git_dirty=False,
        backend_origin="https://example.invalid",
        resources=tuple(resources),
    )


def test_acceptance_allows_ready_images_retained_from_older_commits() -> None:
    checks = evaluate_rebuilt_inventory(_inventory())

    assert all(check.passed for check in checks)


def test_acceptance_requires_a_current_project_executor_image() -> None:
    checks = {
        check.id: check for check in evaluate_rebuilt_inventory(_inventory(include_current_executor=False))
    }

    assert checks["current-images-ready-with-retained-history"].passed is False
