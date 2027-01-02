"""Build exact, deterministic, dependency-ordered teardown plans."""

from __future__ import annotations

from collections.abc import Iterable

from mainsequence_sdk_tutorial.contracts import MARKET_BRIEFING_AGENT_KEY, TUTORIAL_HELPER_KEY

from .models import (
    SCHEMA_VERSION,
    Component,
    Inventory,
    InventoryResource,
    InventoryScope,
    PlanAction,
    ResourceKind,
    TeardownPlan,
    TeardownProfile,
    sha256_json,
)

PROFILE_COMPONENTS: dict[TeardownProfile, frozenset[Component]] = {
    TeardownProfile.HELPER: frozenset({Component.AGENT}),
    TeardownProfile.BRIEFING: frozenset({Component.AGENT}),
    TeardownProfile.API: frozenset({Component.API}),
    TeardownProfile.UNDECLARED_RELEASES: frozenset({Component.UNDECLARED_RELEASE}),
    TeardownProfile.PIPELINE: frozenset({Component.PIPELINE}),
    TeardownProfile.AGENT: frozenset({Component.AGENT}),
    TeardownProfile.DEPLOYMENTS: frozenset(
        {
            Component.API,
            Component.UNDECLARED_RELEASE,
            Component.PIPELINE,
            Component.MIGRATION,
            Component.ARTIFACT_CHECK,
            Component.AGENT,
            Component.IMAGE,
        }
    ),
    TeardownProfile.DATA: frozenset({Component.DATA}),
    TeardownProfile.BRANCH: frozenset(Component),
    TeardownProfile.FULL: frozenset(Component),
}

KIND_PRIORITY = {
    ResourceKind.RESOURCE_RELEASE: 0,
    ResourceKind.AGENT: 10,
    ResourceKind.JOB: 20,
    ResourceKind.CODE_REPOSITORY_IMAGE: 30,
    ResourceKind.META_TABLE: 40,
}


def _resource_sort_key(resource: InventoryResource) -> tuple[int, int, str, str]:
    return (
        KIND_PRIORITY[resource.kind],
        int(resource.metadata.get("delete_rank", 0)),
        resource.name,
        resource.uid,
    )


def _validate_inventory(inventory: Inventory) -> None:
    if inventory.schema_version != SCHEMA_VERSION:
        raise ValueError(f"Unsupported inventory schema version {inventory.schema_version}.")
    seen: set[str] = set()
    for resource in inventory.resources:
        if resource.uid in seen:
            raise ValueError(f"Inventory contains duplicate resource UID {resource.uid}.")
        seen.add(resource.uid)
        if resource.kind is ResourceKind.AGENT and (
            not resource.metadata.get("runtime_release_uid")
            or resource.metadata.get("workflow_key")
            not in {TUTORIAL_HELPER_KEY, MARKET_BRIEFING_AGENT_KEY}
        ):
            raise ValueError("Agent cleanup requires an exact declared role and runtime binding.")
        if resource.kind is ResourceKind.META_TABLE:
            if inventory.scope is InventoryScope.DEPLOYMENTS:
                raise ValueError("Deployment-only inventory cannot contain table resources.")
            if resource.code_repository_branch_uid or resource.organization_environment_uid:
                raise ValueError(
                    "MetaTables catalog resources do not have platform branch ownership."
                )
            if not resource.metadata.get("data_source_uid") or not resource.metadata.get(
                "api_endpoint"
            ):
                raise ValueError(
                    "MetaTables resources require an exact API and DataSource binding."
                )
            continue
        if resource.code_repository_branch_uid != inventory.code_repository_branch_uid:
            raise ValueError(
                f"Resource {resource.uid} belongs to another CodeRepositoryBranch: "
                f"{resource.code_repository_branch_uid}."
            )
        if resource.organization_environment_uid != inventory.organization_environment_uid:
            raise ValueError(
                f"Resource {resource.uid} belongs to another Organization Environment: "
                f"{resource.organization_environment_uid}."
            )


def _ordered(resources: Iterable[InventoryResource]) -> list[InventoryResource]:
    selected = {resource.uid: resource for resource in resources}
    indegree = {uid: 0 for uid in selected}
    outgoing: dict[str, list[str]] = {uid: [] for uid in selected}
    for resource in selected.values():
        for dependency_uid in resource.depends_on_uids:
            if dependency_uid not in selected:
                continue
            outgoing[resource.uid].append(dependency_uid)
            indegree[dependency_uid] += 1

    ordered: list[InventoryResource] = []
    ready = sorted(
        (resource for resource in selected.values() if indegree[resource.uid] == 0),
        key=_resource_sort_key,
    )
    while ready:
        resource = ready.pop(0)
        ordered.append(resource)
        for dependency_uid in outgoing[resource.uid]:
            indegree[dependency_uid] -= 1
            if indegree[dependency_uid] == 0:
                ready.append(selected[dependency_uid])
        ready.sort(key=_resource_sort_key)

    if len(ordered) != len(selected):
        cyclic = sorted(uid for uid, degree in indegree.items() if degree > 0)
        raise ValueError(f"Resource dependency cycle contains: {', '.join(cyclic)}.")
    return ordered


def build_teardown_plan(inventory: Inventory, profile: TeardownProfile) -> TeardownPlan:
    """Select one exact profile and order its deletes without expanding its scope."""

    _validate_inventory(inventory)
    if inventory.scope is InventoryScope.LEGACY_PUBLIC and profile is not TeardownProfile.DATA:
        raise ValueError("A legacy-public inventory only permits the data profile.")
    selected_components = PROFILE_COMPONENTS[profile]
    if inventory.scope is InventoryScope.DEPLOYMENTS and Component.DATA in selected_components:
        raise ValueError(
            "This profile requires a full inventory including the live MetaTables API. "
            "Deployment-only inventory cannot authorize data, branch, or full teardown."
        )
    selected = [
        resource for resource in inventory.resources if resource.component in selected_components
    ]
    agent_key = {
        TeardownProfile.HELPER: TUTORIAL_HELPER_KEY,
        TeardownProfile.BRIEFING: MARKET_BRIEFING_AGENT_KEY,
    }.get(profile)
    if agent_key:
        selected = [item for item in selected if item.metadata.get("workflow_key") == agent_key]
    ordered = _ordered(selected)
    actions = tuple(
        PlanAction(
            action_id=sha256_json(
                {
                    "operation": "delete",
                    "inventory_hash": inventory.inventory_hash,
                    "profile": profile.value,
                    "resource_uid": resource.uid,
                }
            ),
            sequence=sequence,
            resource=resource,
        )
        for sequence, resource in enumerate(ordered, start=1)
    )
    return TeardownPlan(profile=profile, inventory=inventory, actions=actions)
