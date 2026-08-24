from __future__ import annotations

import json

import pytest

from mainsequence_sdk_tutorial.contracts import EXPECTED_PROJECT_UID
from mainsequence_sdk_tutorial.integration_testing.models import (
    Component,
    ResourceKind,
    TeardownProfile,
)
from mainsequence_sdk_tutorial.integration_testing.planner import build_teardown_plan
from mainsequence_sdk_tutorial.integration_testing.runner import execute_teardown_plan

from .helpers import FakeAdapter, inventory, resource


def _execute(plan, adapter, output_dir):
    return execute_teardown_plan(
        plan,
        adapter,
        output_dir,
        confirm_project_uid=EXPECTED_PROJECT_UID,
        confirm_backend_origin="https://dev.example.test",
        confirm_plan_hash=plan.plan_hash,
    )


def test_runner_preserves_resources_outside_partial_profile(tmp_path) -> None:
    api = resource(1, ResourceKind.RESOURCE_RELEASE, Component.API)
    data = resource(2, ResourceKind.META_TABLE, Component.DATA)
    initial = inventory((api, data))
    adapter = FakeAdapter(initial)
    plan = build_teardown_plan(initial, TeardownProfile.API)

    after = _execute(plan, adapter, tmp_path)

    assert [item.uid for item in after.resources] == [data.uid]
    assert adapter.delete_calls == [api.uid]


def test_runner_treats_release_cascade_as_already_absent(tmp_path) -> None:
    job = resource(1, ResourceKind.JOB, Component.API)
    release = resource(
        2,
        ResourceKind.RESOURCE_RELEASE,
        Component.API,
        depends_on=(job.uid,),
    )
    initial = inventory((job, release))
    adapter = FakeAdapter(initial, cascades={release.uid: {job.uid}})
    plan = build_teardown_plan(initial, TeardownProfile.API)

    _execute(plan, adapter, tmp_path)

    results = [json.loads(line) for line in (tmp_path / "actions.jsonl").read_text().splitlines()]
    assert [result["status"] for result in results] == ["deleted", "already_absent"]


def test_runner_resumes_after_one_failed_action(tmp_path) -> None:
    first = resource(1, ResourceKind.AGENT, Component.AGENT)
    second = resource(2, ResourceKind.AGENT, Component.AGENT)
    initial = inventory((first, second))
    adapter = FakeAdapter(initial, fail_once_uid=second.uid)
    plan = build_teardown_plan(initial, TeardownProfile.AGENT)

    with pytest.raises(RuntimeError, match="sanitized test failure"):
        _execute(plan, adapter, tmp_path)
    assert first.uid not in adapter.resources
    assert second.uid in adapter.resources

    after = _execute(plan, adapter, tmp_path)

    assert after.resources == ()
    assert adapter.delete_calls.count(first.uid) == 1
    assert adapter.delete_calls.count(second.uid) == 2
    assert json.loads((tmp_path / "run.json").read_text())["status"] == "teardown_complete"


def test_runner_second_execution_is_a_safe_noop(tmp_path) -> None:
    target = resource(1, ResourceKind.JOB, Component.PIPELINE)
    initial = inventory((target,))
    adapter = FakeAdapter(initial)
    plan = build_teardown_plan(initial, TeardownProfile.PIPELINE)

    _execute(plan, adapter, tmp_path)
    _execute(plan, adapter, tmp_path)

    assert adapter.delete_calls == [target.uid]


@pytest.mark.parametrize(
    ("argument", "value", "message"),
    [
        ("confirm_project_uid", "wrong", "Project UID"),
        ("confirm_backend_origin", "https://other.example.test", "backend origin"),
        ("confirm_plan_hash", "wrong", "plan hash"),
    ],
)
def test_runner_requires_all_exact_confirmations(tmp_path, argument, value, message) -> None:
    initial = inventory((resource(1, ResourceKind.JOB, Component.PIPELINE),))
    plan = build_teardown_plan(initial, TeardownProfile.PIPELINE)
    confirmations = {
        "confirm_project_uid": EXPECTED_PROJECT_UID,
        "confirm_backend_origin": "https://dev.example.test",
        "confirm_plan_hash": plan.plan_hash,
    }
    confirmations[argument] = value

    with pytest.raises(ValueError, match=message):
        execute_teardown_plan(plan, FakeAdapter(initial), tmp_path, **confirmations)


def test_runner_refuses_dirty_or_active_inventory(tmp_path) -> None:
    target = resource(1, ResourceKind.JOB, Component.PIPELINE)
    dirty = inventory((target,), dirty=True)
    dirty_plan = build_teardown_plan(dirty, TeardownProfile.PIPELINE)
    with pytest.raises(RuntimeError, match="clean Git"):
        _execute(dirty_plan, FakeAdapter(dirty), tmp_path / "dirty")

    active = inventory((target,), active_jobs=("00000000-0000-4000-8000-000000000999",))
    active_plan = build_teardown_plan(active, TeardownProfile.PIPELINE)
    with pytest.raises(RuntimeError, match="active"):
        _execute(active_plan, FakeAdapter(active), tmp_path / "active")


def test_runner_refuses_resources_created_after_planning(tmp_path) -> None:
    target = resource(1, ResourceKind.JOB, Component.PIPELINE)
    initial = inventory((target,))
    plan = build_teardown_plan(initial, TeardownProfile.PIPELINE)
    adapter = FakeAdapter(initial)
    added = resource(2, ResourceKind.JOB, Component.PIPELINE)
    adapter.resources[added.uid] = added

    with pytest.raises(RuntimeError, match="changed after planning"):
        _execute(plan, adapter, tmp_path)


def test_runner_refuses_unexplained_resource_disappearance_during_resume(tmp_path) -> None:
    first = resource(1, ResourceKind.AGENT, Component.AGENT)
    second = resource(2, ResourceKind.AGENT, Component.AGENT)
    initial = inventory((first, second))
    plan = build_teardown_plan(initial, TeardownProfile.AGENT)
    adapter = FakeAdapter(initial)
    adapter.resources.clear()
    completed = {
        "action_id": plan.actions[0].action_id,
        "resource_uid": plan.actions[0].resource.uid,
        "status": "deleted",
        "started_at": "2026-08-24T00:00:00+00:00",
        "finished_at": "2026-08-24T00:00:01+00:00",
        "error": None,
    }
    (tmp_path / "actions.jsonl").write_text(json.dumps(completed) + "\n", encoding="utf-8")

    with pytest.raises(RuntimeError, match="disappeared outside"):
        _execute(plan, adapter, tmp_path)
