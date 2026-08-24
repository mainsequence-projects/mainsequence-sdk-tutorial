from __future__ import annotations

from dataclasses import replace

from mainsequence_sdk_tutorial.contracts import (
    EXPECTED_PROJECT_UID,
    EXPECTED_REPOSITORY,
    PROJECT_NAME,
)
from mainsequence_sdk_tutorial.integration_testing.models import (
    Component,
    Inventory,
    InventoryResource,
    ResourceKind,
)

BRANCH_UID = "00000000-0000-4000-8000-000000000201"
ENVIRONMENT_UID = "00000000-0000-4000-8000-000000000202"


def resource(
    uid_suffix: int,
    kind: ResourceKind,
    component: Component,
    *,
    depends_on: tuple[str, ...] = (),
    delete_rank: int = 0,
) -> InventoryResource:
    uid = f"00000000-0000-4000-8000-{uid_suffix:012d}"
    return InventoryResource(
        uid=uid,
        kind=kind,
        component=component,
        name=f"{component.value}-{uid_suffix}",
        project_branch_uid=BRANCH_UID,
        organization_environment_uid=ENVIRONMENT_UID,
        depends_on_uids=depends_on,
        metadata={"delete_rank": delete_rank},
    )


def inventory(
    resources: tuple[InventoryResource, ...],
    *,
    dirty: bool = False,
    active_jobs: tuple[str, ...] = (),
    active_deployments: tuple[str, ...] = (),
) -> Inventory:
    return Inventory(
        project_uid=EXPECTED_PROJECT_UID,
        project_name=PROJECT_NAME,
        repository=EXPECTED_REPOSITORY,
        repository_branch="development",
        project_branch_uid=BRANCH_UID,
        organization_environment_uid=ENVIRONMENT_UID,
        git_commit="a" * 40,
        git_dirty=dirty,
        backend_origin="https://dev.example.test",
        resources=resources,
        active_job_run_uids=active_jobs,
        active_deployment_run_uids=active_deployments,
    )


class FakeAdapter:
    def __init__(
        self,
        initial: Inventory,
        *,
        fail_once_uid: str | None = None,
        cascades: dict[str, set[str]] | None = None,
    ) -> None:
        self.identity = initial
        self.resources = {resource.uid: resource for resource in initial.resources}
        self.fail_once_uid = fail_once_uid
        self.failed = False
        self.cascades = cascades or {}
        self.delete_calls: list[str] = []

    def snapshot(self) -> Inventory:
        return replace(self.identity, resources=tuple(self.resources.values()))

    def exists(self, target: InventoryResource) -> bool:
        return target.uid in self.resources

    def delete(self, target: InventoryResource) -> None:
        self.delete_calls.append(target.uid)
        if target.uid == self.fail_once_uid and not self.failed:
            self.failed = True
            raise RuntimeError("sanitized test failure")
        self.resources.pop(target.uid, None)
        for dependent_uid in self.cascades.get(target.uid, set()):
            self.resources.pop(dependent_uid, None)
