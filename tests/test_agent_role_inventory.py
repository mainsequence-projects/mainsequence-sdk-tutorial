"""Source safety regressions; these are not live integration receipts."""

from dataclasses import replace
from pathlib import Path

import pytest

from mainsequence_sdk_tutorial.contracts import (
    MARKET_BRIEFING_AGENT_KEY,
    TUTORIAL_HELPER_KEY,
)
from mainsequence_sdk_tutorial.integration_testing.models import (
    Component,
    InventoryResource,
    ResourceKind,
    TeardownProfile,
)
from mainsequence_sdk_tutorial.integration_testing.planner import build_teardown_plan
from mainsequence_sdk_tutorial.integration_testing.sdk_adapter import _workflow_release_sources
from test_integration_planner import BRANCH_UID, ENVIRONMENT_UID, _inventory


def test_shared_entrypoint_keeps_two_distinct_workflow_keys():
    declarations = _workflow_release_sources(Path.cwd())
    assert declarations[TUTORIAL_HELPER_KEY] == declarations[MARKET_BRIEFING_AGENT_KEY]
    assert declarations[TUTORIAL_HELPER_KEY] == ("harness_agent", "api/tau/main.py")


def role_resources(key):
    identity = InventoryResource(
        uid=f"{key}-identity", kind=ResourceKind.AGENT, component=Component.AGENT,
        name="same display name", code_repository_branch_uid=BRANCH_UID,
        organization_environment_uid=ENVIRONMENT_UID,
        metadata={"workflow_key": key, "runtime_release_uid": f"{key}-release"},
    )
    release = replace(
        identity, uid=f"{key}-release", kind=ResourceKind.RESOURCE_RELEASE,
        depends_on_uids=(identity.uid,), metadata={"workflow_key": key},
    )
    return identity, release


@pytest.mark.parametrize("profile,key", [
    (TeardownProfile.HELPER, TUTORIAL_HELPER_KEY),
    (TeardownProfile.BRIEFING, MARKET_BRIEFING_AGENT_KEY),
])
def test_role_only_plan_preserves_other_role_and_shared_images(profile, key):
    inventory = _inventory()
    inventory = replace(inventory, resources=(
        *inventory.resources, *role_resources(TUTORIAL_HELPER_KEY),
        *role_resources(MARKET_BRIEFING_AGENT_KEY),
    ))
    plan = build_teardown_plan(inventory, profile)
    assert [item.resource.uid for item in plan.actions] == [f"{key}-release", f"{key}-identity"]
    assert all(item.resource.metadata["workflow_key"] == key for item in plan.actions)


def test_agent_without_declared_identity_cannot_enter_a_destructive_plan():
    agent, _ = role_resources(TUTORIAL_HELPER_KEY)
    inventory = replace(_inventory(), resources=(replace(agent, metadata={}),))
    with pytest.raises(ValueError, match="exact declared role"):
        build_teardown_plan(inventory, TeardownProfile.AGENT)
