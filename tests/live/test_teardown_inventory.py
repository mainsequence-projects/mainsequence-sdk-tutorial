"""Read-only cleanup preflight against the real configured platform, without fixtures."""

from __future__ import annotations

import dataclasses
import os
from pathlib import Path

import pytest

from mainsequence_sdk_tutorial.integration_testing.acceptance import evaluate_rebuilt_inventory
from mainsequence_sdk_tutorial.integration_testing.models import (
    Inventory,
    InventoryScope,
    ResourceKind,
    TeardownProfile,
)
from mainsequence_sdk_tutorial.integration_testing.planner import build_teardown_plan
from mainsequence_sdk_tutorial.integration_testing.runner import _validate_confirmation
from mainsequence_sdk_tutorial.integration_testing.sdk_adapter import SDKIntegrationAdapter

pytestmark = [
    pytest.mark.live,
    pytest.mark.external,
    pytest.mark.skipif(
        os.environ.get("TUTORIAL_LIVE_TESTS") != "1",
        reason="Opt in to real backend calls with TUTORIAL_LIVE_TESTS=1.",
    ),
]


def test_live_deployment_snapshot_seals_cleanup_scope() -> None:
    inventory = SDKIntegrationAdapter(Path.cwd(), scope=InventoryScope.DEPLOYMENTS).snapshot()
    assert inventory.scope is InventoryScope.DEPLOYMENTS
    assert all(resource.kind is not ResourceKind.META_TABLE for resource in inventory.resources)
    assert Inventory.from_dict(inventory.to_dict()).inventory_hash == inventory.inventory_hash

    plan = build_teardown_plan(inventory, TeardownProfile.DEPLOYMENTS)
    assert {action.resource.uid for action in plan.actions} == {
        resource.uid for resource in inventory.resources
    }
    for profile in (TeardownProfile.DATA, TeardownProfile.BRANCH, TeardownProfile.FULL):
        with pytest.raises(ValueError, match="requires a full inventory"):
            build_teardown_plan(inventory, profile)

    if os.environ.get("TUTORIAL_LEGACY_PREFLIGHT") == "1":
        legacy = SDKIntegrationAdapter(Path.cwd(), scope=InventoryScope.LEGACY_PUBLIC).snapshot()
        plan_data = build_teardown_plan(legacy, TeardownProfile.DATA)
        assert len(plan_data.actions) == 6
        for action in plan_data.actions:
            assert action.resource.kind is ResourceKind.META_TABLE
            assert action.resource.metadata["schema"] == "public"
        assert plan_data.actions[-1].resource.name.endswith(".alembic_version")
        with pytest.raises(ValueError, match="only permits the data profile"):
            build_teardown_plan(legacy, TeardownProfile.FULL)

    coverage = next(
        check for check in evaluate_rebuilt_inventory(inventory)
        if check.id == "full-inventory-coverage"
    )
    assert not coverage.passed
    if plan.actions:
        tampered = dataclasses.replace(plan, actions=plan.actions[1:])
        with pytest.raises(ValueError, match="canonical profile"):
            _validate_confirmation(
                tampered,
                confirm_code_repository_uid=inventory.code_repository_uid,
                confirm_backend_origin=inventory.backend_origin,
                confirm_plan_hash=tampered.plan_hash,
            )
