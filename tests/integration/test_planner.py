from __future__ import annotations

import pytest

from mainsequence_sdk_tutorial.integration_testing.models import (
    Component,
    Inventory,
    ResourceKind,
    TeardownProfile,
)
from mainsequence_sdk_tutorial.integration_testing.planner import build_teardown_plan

from .helpers import BRANCH_UID, inventory, resource


def test_partial_profile_selects_only_its_component() -> None:
    api = resource(1, ResourceKind.RESOURCE_RELEASE, Component.API)
    dashboard = resource(2, ResourceKind.RESOURCE_RELEASE, Component.DASHBOARD)
    data = resource(3, ResourceKind.META_TABLE, Component.DATA)

    plan = build_teardown_plan(inventory((api, dashboard, data)), TeardownProfile.API)

    assert [action.resource.uid for action in plan.actions] == [api.uid]


def test_full_plan_deletes_consumers_before_dependencies() -> None:
    registry = resource(1, ResourceKind.META_TABLE, Component.DATA, delete_rank=10_000)
    asset = resource(
        2,
        ResourceKind.META_TABLE,
        Component.DATA,
        depends_on=(registry.uid,),
        delete_rank=10,
    )
    metric = resource(
        3,
        ResourceKind.META_TABLE,
        Component.DATA,
        depends_on=(asset.uid, registry.uid),
        delete_rank=1,
    )
    base_image = resource(4, ResourceKind.PROJECT_IMAGE, Component.IMAGE)
    executor_image = resource(
        5,
        ResourceKind.PROJECT_IMAGE,
        Component.IMAGE,
        depends_on=(base_image.uid,),
    )
    job = resource(
        6,
        ResourceKind.JOB,
        Component.API,
        depends_on=(base_image.uid,),
    )
    release = resource(
        7,
        ResourceKind.RESOURCE_RELEASE,
        Component.API,
        depends_on=(job.uid,),
    )
    plan = build_teardown_plan(
        inventory((base_image, registry, job, asset, release, metric, executor_image)),
        TeardownProfile.FULL,
    )
    position = {action.resource.uid: action.sequence for action in plan.actions}

    assert position[release.uid] < position[job.uid] < position[base_image.uid]
    assert position[executor_image.uid] < position[base_image.uid]
    assert position[metric.uid] < position[asset.uid] < position[registry.uid]


def test_inventory_rejects_cross_branch_target() -> None:
    target = resource(1, ResourceKind.JOB, Component.PIPELINE)
    bad = target.__class__(
        **{
            **target.__dict__,
            "project_branch_uid": "00000000-0000-4000-8000-000000000999",
        }
    )

    with pytest.raises(ValueError, match="another ProjectBranch"):
        build_teardown_plan(inventory((bad,)), TeardownProfile.PIPELINE)


def test_inventory_hash_detects_serialized_tampering() -> None:
    original = inventory((resource(1, ResourceKind.JOB, Component.PIPELINE),))
    serialized = original.to_dict()
    serialized["repository_branch"] = "main"

    with pytest.raises(ValueError, match="Inventory hash"):
        Inventory.from_dict(serialized)


def test_plan_rejects_dependency_cycle() -> None:
    first = resource(1, ResourceKind.PROJECT_IMAGE, Component.IMAGE)
    second = resource(
        2,
        ResourceKind.PROJECT_IMAGE,
        Component.IMAGE,
        depends_on=(first.uid,),
    )
    first = first.__class__(**{**first.__dict__, "depends_on_uids": (second.uid,)})

    with pytest.raises(ValueError, match="dependency cycle"):
        build_teardown_plan(inventory((first, second)), TeardownProfile.DEPLOYMENTS)


def test_fixture_branch_uid_matches_inventory_contract() -> None:
    assert inventory(()).project_branch_uid == BRANCH_UID
