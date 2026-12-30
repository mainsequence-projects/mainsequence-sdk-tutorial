from __future__ import annotations

from mainsequence_sdk_tutorial.contracts import (
    CODE_REPOSITORY_NAME,
    EXPECTED_CODE_REPOSITORY_UID,
    EXPECTED_REPOSITORY,
)
from mainsequence_sdk_tutorial.integration_testing.models import (
    Component,
    Inventory,
    InventoryResource,
    ResourceKind,
    TeardownProfile,
)
from mainsequence_sdk_tutorial.integration_testing.planner import build_teardown_plan

BRANCH_UID = "11111111-1111-4111-8111-111111111111"
ENVIRONMENT_UID = "22222222-2222-4222-8222-222222222222"


def _platform_resource(
    uid: str, kind: ResourceKind, component: Component, depends_on: tuple[str, ...] = ()
) -> InventoryResource:
    return InventoryResource(
        uid=uid,
        kind=kind,
        component=component,
        name=uid,
        code_repository_branch_uid=BRANCH_UID,
        organization_environment_uid=ENVIRONMENT_UID,
        depends_on_uids=depends_on,
    )


def _inventory() -> Inventory:
    return Inventory(
        code_repository_uid=EXPECTED_CODE_REPOSITORY_UID,
        code_repository_name=CODE_REPOSITORY_NAME,
        repository=EXPECTED_REPOSITORY,
        repository_branch="main",
        code_repository_branch_uid=BRANCH_UID,
        organization_environment_uid=ENVIRONMENT_UID,
        git_commit="a" * 40,
        git_dirty=False,
        backend_origin="https://example.invalid",
        resources=(
            _platform_resource("project-image", ResourceKind.CODE_REPOSITORY_IMAGE, Component.IMAGE),
            _platform_resource(
                "migration-job", ResourceKind.JOB, Component.MIGRATION, ("project-image",)
            ),
            _platform_resource(
                "pipeline-job", ResourceKind.JOB, Component.PIPELINE, ("project-image",)
            ),
            _platform_resource(
                "artifact-check-job", ResourceKind.JOB, Component.ARTIFACT_CHECK, ("project-image",)
            ),
            _platform_resource("api-release", ResourceKind.RESOURCE_RELEASE, Component.API),
        ),
    )


def _planned_uids(profile: TeardownProfile) -> list[str]:
    plan = build_teardown_plan(_inventory(), profile)
    return [action.resource.uid for action in plan.actions]


def test_deployment_teardown_removes_the_migration_job_before_its_image() -> None:
    planned = _planned_uids(TeardownProfile.DEPLOYMENTS)

    assert set(planned) == {
        "api-release",
        "migration-job",
        "pipeline-job",
        "artifact-check-job",
        "project-image",
    }
    assert planned.index("migration-job") < planned.index("project-image")
    assert planned.index("artifact-check-job") < planned.index("project-image")
    assert "migration-job" in _planned_uids(TeardownProfile.FULL)


def test_component_profiles_keep_the_migration_job() -> None:
    assert "migration-job" not in _planned_uids(TeardownProfile.PIPELINE)
    assert "artifact-check-job" not in _planned_uids(TeardownProfile.PIPELINE)
    assert "migration-job" not in _planned_uids(TeardownProfile.API)
    assert "migration-job" not in _planned_uids(TeardownProfile.DATA)
