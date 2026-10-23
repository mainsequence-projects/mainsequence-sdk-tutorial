"""Source regression checks for operator setup; not live integration receipts."""

from __future__ import annotations

from types import SimpleNamespace as Object
from uuid import UUID

import pytest
from scripts import prepare_metatables_access as setup


def uid(number: int) -> str:
    return str(UUID(int=number))


@pytest.fixture
def access_world(monkeypatch):
    world = Object(
        mutations=[], members=set(), team_exists=False, bindings={},
        extra_api_role=None, namespace_exists=True, can_manage=True,
    )
    operator = Object(uid=uid(1), identity_type="human")
    context = Object(
        repository_branch="development", code_repository_branch_uid=uid(2),
        organization_environment_uid=uid(3),
    )
    jobs = [
        Object(uid=uid(4), workload_user_uid=uid(5), execution_path=setup.MIGRATION_JOB_ENTRYPOINT),
        Object(uid=uid(6), workload_user_uid=uid(7), execution_path=setup.JOB_ENTRYPOINT),
    ]
    api = Object(uid=uid(8), workload_user_uid=uid(9), release_kind="fastapi")
    for workload in [*jobs, api]:
        workload.code_repository_branch_uid = context.code_repository_branch_uid
    state = {
        "local_mode": False, "hosted_environment": {"uid": uid(3), "status": "verified",
        "name": "development"}, "bootstrap": {"status": "ready", "active": True},
        "data_source": {"uid": uid(10)}, "user_uid": uid(1), "is_admin": False,
        "api_endpoint": "https://fixture.invalid", "data_source_error": None,
    }

    class Team:
        uid = uid(11)
        name = f"{setup.CODE_REPOSITORY_NAME}-development"
        is_active = True

        def list_members(self):
            return [Object(uid=value) for value in sorted(world.members)]

        def add_member(self, value):
            world.mutations.append(("add_member", value))
            world.members.add(value)

        def remove_member(self, value):
            world.mutations.append(("remove_member", value))
            world.members.remove(value)

    team = Team()

    class Namespace:
        uid = uid(12)
        name = setup.METATABLE_NAMESPACE

        def get_access(self):
            return {"can_manage": world.can_manage, "bindings": [
                {"principal_kind": kind, "principal_uid": value, "role": role}
                for (kind, value), role in world.bindings.items()
            ]}

        def grant_role(self, value, role, *, principal_kind="user"):
            world.mutations.append(("grant_role", principal_kind, value, role))
            world.bindings[principal_kind, value] = role

        def explain(self, action, *, user_uid):
            assert action == "tables.create"
            roles = [world.bindings.get(("user", user_uid))]
            if user_uid in world.members:
                roles.append(world.bindings.get(("team", team.uid)))
            if user_uid == api.workload_user_uid:
                roles.append(world.extra_api_role)
            rank = {None: 0, "metadata_viewer": 1, "data_viewer": 2,
                    "data_writer": 3, "editor": 4, "owner": 5}
            role = max(roles, key=rank.__getitem__)
            return {"role": role, "allowed": role in {"editor", "owner"},
                    "unreadable_team_uids": []}

    namespace = Namespace()

    def create_team(**kwargs):
        assert kwargs["name"] == team.name
        world.mutations.append(("create_team", team.name))
        world.team_exists = True
        world.members.add(operator.uid)
        return team

    def branch_objects(**filters):
        assert filters == {"code_repository_branch_uid": context.code_repository_branch_uid}
        return jobs

    monkeypatch.setattr(setup.SDKIntegrationAdapter, "_context", lambda _: context)
    monkeypatch.setattr(setup, "get_runtime_status", lambda: state)
    monkeypatch.setattr(setup.User, "get_authenticated_user_details", lambda: operator)
    monkeypatch.setattr(setup.Job, "filter", branch_objects)
    monkeypatch.setattr(setup.ResourceRelease, "filter",
                        lambda **kw: (branch_objects(**kw), [api])[1])
    monkeypatch.setattr(setup.Team, "filter", lambda **_: [team] if world.team_exists else [])
    monkeypatch.setattr(setup.Team, "create", create_team)
    monkeypatch.setattr(setup.Namespace, "filter",
                        lambda **_: [namespace] if world.namespace_exists else [])
    world.operator, world.context, world.jobs = operator, context, jobs
    world.api, world.state, world.team, world.namespace = api, state, team, namespace
    return world


def test_preview_is_read_only_and_scopes_api_separately(access_world):
    report = setup.prepare_access()
    assert not access_world.mutations
    assert report["api"]["role"] == "data_writer"
    assert all(job["role"] == "editor" for job in report["jobs"])
    assert report["maintainer_role"] == "owner"
    assert report["blockers"] == []


def test_non_admin_manager_can_prepare_and_repeat_without_changes(access_world):
    world = access_world
    assert setup.prepare_access(apply=True)["effective_workload_roles_verified"]
    assert world.bindings["user", world.operator.uid] == "owner"
    assert world.bindings["team", world.team.uid] == "editor"
    assert world.bindings["user", world.api.workload_user_uid] == "data_writer"
    assert world.api.workload_user_uid not in world.members
    assert all(job.workload_user_uid in world.members for job in world.jobs)
    world.mutations.clear()
    setup.prepare_access(apply=True)
    assert world.mutations == []


def test_existing_api_editor_membership_requires_explicit_confirmation(access_world):
    world = access_world
    world.team_exists = True
    world.members.add(world.api.workload_user_uid)
    world.bindings["team", world.team.uid] = "editor"
    assert setup.prepare_access()["remove_api_from_editor_team"]
    with pytest.raises(RuntimeError, match="blocked"):
        setup.prepare_access(apply=True)
    assert world.mutations == []


def test_explicit_separation_preserves_other_members_and_bindings(access_world):
    world = access_world
    other = uid(20)
    world.team_exists = True
    world.members.update([world.api.workload_user_uid, other])
    world.bindings["team", world.team.uid] = "editor"
    world.bindings["user", world.api.workload_user_uid] = "editor"
    world.bindings["user", other] = "data_viewer"
    setup.prepare_access(apply=True, separate_api_access=True)
    assert other in world.members
    assert world.bindings["user", other] == "data_viewer"
    assert world.api.workload_user_uid not in world.members
    assert world.bindings["user", world.api.workload_user_uid] == "data_writer"


@pytest.mark.parametrize("team_role", ["owner", "data_writer", "metadata_viewer"])
def test_unexpected_team_role_is_not_overwritten(access_world, team_role):
    world = access_world
    world.team_exists = True
    world.bindings["team", world.team.uid] = team_role
    with pytest.raises(RuntimeError, match="blocked"):
        setup.prepare_access(apply=True)
    assert world.mutations == []


def test_missing_namespace_is_not_created_by_setup(access_world):
    world = access_world
    world.namespace_exists = False
    assert setup.prepare_access()["namespace_uid"] is None
    with pytest.raises(RuntimeError, match="blocked"):
        setup.prepare_access(apply=True)
    assert world.mutations == []


def test_unbound_team_with_other_members_is_not_given_editor(access_world):
    world = access_world
    world.team_exists = True
    world.members.add(uid(21))
    with pytest.raises(RuntimeError, match="blocked"):
        setup.prepare_access(apply=True)
    assert world.mutations == []


def test_namespace_manager_authority_is_required(access_world):
    access_world.can_manage = False
    with pytest.raises(RuntimeError, match="blocked"):
        setup.prepare_access(apply=True)
    assert access_world.mutations == []


@pytest.mark.parametrize("identity_type", ["workload", "service_account", None])
def test_only_a_verified_person_may_apply(access_world, identity_type):
    access_world.operator.identity_type = identity_type
    with pytest.raises(RuntimeError, match="person"):
        setup.prepare_access(apply=True)
    assert access_world.mutations == []


@pytest.mark.parametrize("wrong", ["environment", "source", "inactive", "local", "operator"])
def test_wrong_runtime_or_principal_fails_before_mutation(access_world, wrong):
    world = access_world
    if wrong == "environment":
        world.state["hosted_environment"]["uid"] = uid(40)
    elif wrong == "source":
        world.state["data_source_error"] = "runtime_not_initialized"
    elif wrong == "inactive":
        world.state["bootstrap"]["active"] = False
    elif wrong == "local":
        world.state["local_mode"] = True
    else:
        world.state["user_uid"] = uid(41)
    with pytest.raises(RuntimeError):
        setup.prepare_access(apply=True)
    assert world.mutations == []


def test_effective_api_editor_from_another_team_is_not_reported_as_least_privilege(access_world):
    access_world.extra_api_role = "editor"
    with pytest.raises(RuntimeError, match="Effective workload access"):
        setup.prepare_access(apply=True)
    assert all(action[0] != "revoke_role" for action in access_world.mutations)


@pytest.mark.parametrize("target", ["migration", "market", "api"])
def test_other_branch_workload_is_refused_before_mutation(access_world, target):
    world = access_world
    workload = {"migration": world.jobs[0], "market": world.jobs[1], "api": world.api}[target]
    workload.code_repository_branch_uid = uid(50)
    with pytest.raises(RuntimeError, match="workload User"):
        setup.prepare_access(apply=True)
    assert world.mutations == []


@pytest.mark.parametrize("collision", ["jobs", "api", "operator"])
def test_shared_workload_identity_is_refused_before_mutation(access_world, collision):
    world = access_world
    if collision == "jobs":
        world.jobs[1].workload_user_uid = world.jobs[0].workload_user_uid
    elif collision == "api":
        world.api.workload_user_uid = world.jobs[0].workload_user_uid
    else:
        world.jobs[0].workload_user_uid = world.operator.uid
    with pytest.raises(RuntimeError, match="distinct identities"):
        setup.prepare_access(apply=True)
    assert world.mutations == []


def test_cli_reports_partial_failure_without_echoing_sdk_errors(monkeypatch, capsys):
    def fail(**_):
        raise PermissionError("fixture-secret-must-not-be-printed")
    monkeypatch.setattr(setup, "prepare_access", fail)
    assert setup.main(["--apply"]) == 1
    output = capsys.readouterr().out
    assert '"status": "incomplete"' in output
    assert "fixture-secret-must-not-be-printed" not in output
