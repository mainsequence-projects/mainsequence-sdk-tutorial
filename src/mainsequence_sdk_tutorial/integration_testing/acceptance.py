"""Deterministic inventory-level acceptance checks for a rebuilt tutorial branch."""

from __future__ import annotations

import dataclasses
from collections import Counter
from typing import Any

from mainsequence_sdk_tutorial.contracts import (
    CODE_REPOSITORY_NAME,
    EXPECTED_CODE_REPOSITORY_UID,
    EXPECTED_REPOSITORY,
    TUTORIAL_AGENT_KEYS,
)
from mainsequence_sdk_tutorial.migrations import migration

from .models import Component, Inventory, InventoryScope, ResourceKind

ALLOWED_FASTAPI_ORIGINS = {
    "https://*.site-dev.main-sequence.app",
    "https://*.site.main-sequence.app",
    "https://*.site-dev-t-73bcdc5a.main-sequence.app",
}


@dataclasses.dataclass(frozen=True)
class AcceptanceCheck:
    id: str
    passed: bool
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return dataclasses.asdict(self)


def _check(identifier: str, passed: bool, detail: str) -> AcceptanceCheck:
    return AcceptanceCheck(id=identifier, passed=passed, detail=detail)


def evaluate_rebuilt_inventory(inventory: Inventory) -> tuple[AcceptanceCheck, ...]:
    """Check the exact durable inventory expected after one branch rebuild."""

    resources = list(inventory.resources)
    counts = Counter((resource.kind, resource.component) for resource in resources)
    checks = [
        _check(
            "full-inventory-coverage",
            inventory.scope is InventoryScope.FULL,
            "Rebuilt-tutorial acceptance requires live platform and MetaTables inventory.",
        ),
        _check(
            "canonical-code-repository-context",
            inventory.code_repository_uid == EXPECTED_CODE_REPOSITORY_UID
            and inventory.code_repository_name == CODE_REPOSITORY_NAME
            and inventory.repository == EXPECTED_REPOSITORY
            and inventory.repository_branch in {"main", "development"}
            and not inventory.git_dirty,
            "Acceptance must use a clean canonical main or development CodeRepository worktree.",
        ),
        _check(
            "no-active-runs",
            not inventory.active_job_run_uids and not inventory.active_deployment_run_uids,
            "No tutorial JobRun or DeploymentRun may remain active at acceptance time.",
        ),
        _check(
            "exact-fastapi-release",
            counts[(ResourceKind.RESOURCE_RELEASE, Component.API)] == 1,
            "The branch must own exactly one tutorial FastAPI release.",
        ),
        _check(
            "no-undeclared-releases",
            counts[(ResourceKind.RESOURCE_RELEASE, Component.UNDECLARED_RELEASE)] == 0,
            "The branch must not retain a release omitted from its current workflow.",
        ),
        _check(
            "exact-pipeline-job",
            counts[(ResourceKind.JOB, Component.PIPELINE)] == 1,
            "The branch must own exactly one scheduled market-pipeline Job.",
        ),
        _check(
            "exact-migration-job",
            counts[(ResourceKind.JOB, Component.MIGRATION)] == 1,
            "The branch must own exactly one deployment-workflow migration Job.",
        ),
        _check(
            "exact-harness-agent-release",
            {
                item.metadata.get("workflow_key") for item in resources
                if item.kind is ResourceKind.RESOURCE_RELEASE and item.component is Component.AGENT
            } == TUTORIAL_AGENT_KEYS
            and counts[(ResourceKind.RESOURCE_RELEASE, Component.AGENT)] == len(TUTORIAL_AGENT_KEYS),
            "Each declared tutorial Agent key must have exactly one runtime release.",
        ),
    ]

    releases = [
        resource for resource in resources if resource.kind is ResourceKind.RESOURCE_RELEASE
    ]
    checks.append(
        _check(
            "all-releases-automatic",
            bool(releases)
            and all(
                release.metadata.get("automatic_deployment") is True
                and release.metadata.get("automatic_redeployment_tag_regex") is None
                for release in releases
            ),
            "Every declared release must follow every eligible synchronized commit.",
        )
    )
    api_releases = [release for release in releases if release.component is Component.API]
    checks.append(
        _check(
            "fastapi-cors",
            len(api_releases) == 1
            and set(api_releases[0].metadata.get("cors_allowed_origins", []))
            == ALLOWED_FASTAPI_ORIGINS,
            "The FastAPI release must permit the standard and tenant-specific static-site origins.",
        )
    )

    pipeline_jobs = [
        resource
        for resource in resources
        if resource.kind is ResourceKind.JOB and resource.component is Component.PIPELINE
    ]
    checks.append(
        _check(
            "pipeline-exact-commit",
            len(pipeline_jobs) == 1
            and pipeline_jobs[0].metadata.get("automatic_deployment") is True
            and pipeline_jobs[0].metadata.get("automatic_redeployment_tag_regex") is None
            and pipeline_jobs[0].metadata.get("commit") == inventory.git_commit,
            "The scheduled Job must be automatic and point at the synchronized commit.",
        )
    )

    migration_jobs = [
        resource
        for resource in resources
        if resource.kind is ResourceKind.JOB and resource.component is Component.MIGRATION
    ]
    checks.append(
        _check(
            "migration-job-automatic",
            len(migration_jobs) == 1
            and migration_jobs[0].metadata.get("automatic_deployment") is True
            and migration_jobs[0].metadata.get("automatic_redeployment_tag_regex") is None,
            "The migration Job must run for every push that deploys the API and Tutorial Helper.",
        )
    )

    agents = [
        resource
        for resource in resources
        if resource.kind is ResourceKind.RESOURCE_RELEASE and resource.component is Component.AGENT
    ]
    checks.append(
        _check(
            "agent-automatic",
            len(agents) == len(TUTORIAL_AGENT_KEYS)
            and all(
                item.metadata.get("release_kind") == "harness_agent"
                and item.metadata.get("automatic_deployment") is True
                and item.metadata.get("automatic_redeployment_tag_regex") is None
                for item in agents
            ),
            "Every declared tutorial Agent release must follow synchronized commits.",
        )
    )

    identities = [item for item in resources if item.kind is ResourceKind.AGENT]
    checks.append(_check(
        "exact-durable-agents",
        len(identities) == len(TUTORIAL_AGENT_KEYS)
        and {item.metadata.get("workflow_key") for item in identities} == TUTORIAL_AGENT_KEYS
        and {item.metadata.get("runtime_release_uid") for item in identities}
        == {item.uid for item in agents},
        "Every Agent key must have one independently discoverable durable identity and bound release.",
    ))

    expected_identifiers = {
        str(model.__metatable_identifier__) for model in migration.metatable_models
    }
    expected_identifiers.add(str(migration.alembic_registry.__metatable_identifier__))
    actual_identifiers = {
        str(resource.metadata.get("identifier"))
        for resource in resources
        if resource.kind is ResourceKind.META_TABLE
    }
    provider_tables = [
        resource for resource in resources if resource.kind is ResourceKind.META_TABLE
    ]
    checks.append(
        _check(
            "migration-provider-complete",
            actual_identifiers == expected_identifiers
            and all(
                table.metadata.get("migration_provider_key") == migration.migration_provider_key
                and table.metadata.get("data_source_uid")
                and table.metadata.get("api_endpoint")
                and table.metadata.get("physical_table_name")
                and table.metadata.get("provisioning_status") == "active"
                for table in provider_tables
            ),
            "The complete provider must have active physical bindings in its confirmed API/DataSource.",
        )
    )

    images = [
        resource for resource in resources if resource.kind is ResourceKind.CODE_REPOSITORY_IMAGE
    ]
    current_image_roles = {
        str(image.metadata.get("image_role"))
        for image in images
        if image.metadata.get("commit") == inventory.git_commit
        and image.metadata.get("is_ready") is True
    }
    checks.append(
        _check(
            "current-images-ready-with-retained-history",
            bool(images)
            and all(image.metadata.get("is_ready") is True for image in images)
            and "project" in current_image_roles,
            "The current project image must be ready at the synchronized commit; retained historical images must remain ready.",
        )
    )
    return tuple(checks)


def acceptance_report(inventory: Inventory) -> dict[str, Any]:
    checks = evaluate_rebuilt_inventory(inventory)
    return {
        "status": "passed" if all(check.passed for check in checks) else "failed",
        "evidence_source": "live_backend_snapshot",
        "backend_origin": inventory.backend_origin,
        "inventory_created_at": inventory.created_at,
        "inventory_hash": inventory.inventory_hash,
        "code_repository_uid": inventory.code_repository_uid,
        "branch": inventory.repository_branch,
        "git_commit": inventory.git_commit,
        "checks": [check.to_dict() for check in checks],
    }
