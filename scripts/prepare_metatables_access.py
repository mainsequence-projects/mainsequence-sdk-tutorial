"""Preview or prepare the current branch's tutorial namespace roles.

Run as a person who manages the migration Job or owns the namespace. No hosted
migration or namespace creation happens here. --apply changes only the reported
tutorial roles and Team membership; --separate-api-access additionally permits
moving the API out of the legacy editor Team.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from mainsequence.client import Job, ResourceRelease, Team, User
from metatables import Namespace, get_runtime_status

from mainsequence_sdk_tutorial.contracts import (
    CODE_REPOSITORY_NAME,
    JOB_ENTRYPOINT,
    METATABLE_NAMESPACE,
    MIGRATION_JOB_ENTRYPOINT,
)
from mainsequence_sdk_tutorial.integration_testing.sdk_adapter import SDKIntegrationAdapter


def _role(access: dict[str, Any], kind: str, uid: str) -> str | None:
    bindings = access.get("bindings")
    if not isinstance(bindings, list):
        raise RuntimeError("Namespace access must expose its current role bindings.")
    matches = [
        binding["role"]
        for binding in bindings
        if binding.get("principal_kind") == kind
        and str(binding.get("principal_uid")) == uid
    ]
    if len(matches) > 1:
        raise RuntimeError("A namespace principal has ambiguous role bindings.")
    return matches[0] if matches else None


def prepare_access(*, apply: bool = False, separate_api_access: bool = False) -> dict:
    """Inspect current identities first, then optionally reconcile this one namespace."""

    context = SDKIntegrationAdapter(Path.cwd())._context()
    state = get_runtime_status()
    environment = state.get("hosted_environment") or {}
    bootstrap = state.get("bootstrap") or {}
    source = state.get("data_source") or {}
    if (
        state.get("local_mode") is not False
        or environment.get("status") != "verified"
        or str(environment.get("uid")) != str(context.organization_environment_uid)
        or bootstrap.get("status") != "ready"
        or bootstrap.get("active") is not True
        or state.get("data_source_error")
        or not source.get("uid")
    ):
        raise RuntimeError("Requires this branch's verified, ready hosted MetaTables API.")

    operator = User.get_authenticated_user_details()
    if operator.identity_type != "human":
        raise RuntimeError("A person must run access setup; workloads never grant roles.")
    if not operator.uid or str(operator.uid) != str(state.get("user_uid")):
        raise RuntimeError("Platform and MetaTables operator identities differ.")

    branch_uid = str(context.code_repository_branch_uid)
    jobs = list(Job.filter(code_repository_branch_uid=branch_uid))
    targets = []
    for path in (MIGRATION_JOB_ENTRYPOINT, JOB_ENTRYPOINT):
        matches = [job for job in jobs if job.execution_path == path]
        if (
            len(matches) != 1
            or not matches[0].workload_user_uid
            or str(matches[0].code_repository_branch_uid) != branch_uid
        ):
            raise RuntimeError(f"Expected one declared Job with a workload User: {path}")
        targets.append(matches[0])
    releases = [
        release
        for release in ResourceRelease.filter(code_repository_branch_uid=branch_uid)
        if release.release_kind == "fastapi"
    ]
    if (
        len(releases) != 1
        or not releases[0].workload_user_uid
        or str(releases[0].code_repository_branch_uid) != branch_uid
    ):
        raise RuntimeError("Expected one tutorial FastAPI release with a workload User.")
    api = releases[0]
    editor_members = {str(operator.uid), *(str(job.workload_user_uid) for job in targets)}
    api_user_uid = str(api.workload_user_uid)
    if len(editor_members) != len(targets) + 1 or api_user_uid in editor_members:
        raise RuntimeError("The API and editor workloads must have distinct identities.")

    team_name = f"{CODE_REPOSITORY_NAME}-{environment['name']}"
    teams = [team for team in Team.filter(search=team_name) if team.name == team_name]
    if len(teams) > 1:
        raise RuntimeError("Ambiguous tutorial editor Team; resolve it before granting access.")
    team = teams[0] if teams else None
    if team is not None and (not team.uid or team.is_active is False):
        raise RuntimeError("The existing tutorial editor Team is inactive or has no UID.")
    members = {str(member.uid) for member in team.list_members()} if team else set()

    namespaces = [
        namespace
        for namespace in Namespace.filter(search=METATABLE_NAMESPACE)
        if namespace.name == METATABLE_NAMESPACE
    ]
    if len(namespaces) > 1:
        raise RuntimeError("Ambiguous tutorial namespace.")
    namespace = namespaces[0] if namespaces else None
    access = namespace.get_access() if namespace else None
    team_role = _role(access, "team", str(team.uid)) if access and team else None
    api_role = _role(access, "user", api_user_uid) if access else None
    separate_api = api_user_uid in members or api_role == "editor"
    blockers = []
    if namespace is None:
        blockers.append(
            "The first workflow migration must register the namespace before access setup."
        )
    elif access.get("can_manage") is not True:
        blockers.append("The namespace owner or its creating workload's manager must grant roles.")
    if team_role not in (None, "editor"):
        blockers.append("The Team holds another role; review it rather than replacing it.")
    if api_role not in (None, "metadata_viewer", "data_viewer", "data_writer", "editor"):
        blockers.append("The API holds an unexpected role; review it before changing access.")
    if team and team_role is None and members - editor_members - {api_user_uid}:
        blockers.append("An unbound existing Team has other members; review before granting editor.")
    if separate_api and not separate_api_access:
        blockers.append(
            "Legacy API editor access needs an explicit --separate-api-access confirmation."
        )

    report = {
        "apply": apply,
        "operator_user_uid": str(operator.uid),
        "branch": context.repository_branch,
        "environment": environment["name"],
        "metatables_api": state.get("api_endpoint"),
        "data_source_uid": source["uid"],
        "namespace": METATABLE_NAMESPACE,
        "namespace_uid": str(namespace.uid) if namespace else None,
        "team": team_name,
        "team_role": "editor",
        "jobs": [
            {"uid": str(job.uid), "workload_user_uid": str(job.workload_user_uid), "role": "editor"}
            for job in targets
        ],
        "api": {"uid": str(api.uid), "workload_user_uid": api_user_uid, "role": "data_writer"},
        "maintainer_role": "owner",
        "remove_api_from_editor_team": api_user_uid in members,
        "replace_api_editor_binding": api_role == "editor",
        "blockers": blockers,
    }
    print(json.dumps(report, indent=2), flush=True)
    if not apply:
        return report
    if blockers:
        raise RuntimeError("Access setup is blocked; resolve the previewed blockers before applying.")

    # A manager may bootstrap durable human ownership without an admin-only gate.
    if _role(access, "user", str(operator.uid)) != "owner":
        namespace.grant_role(str(operator.uid), "owner")
    if team is None:
        team = Team.create(
            name=team_name,
            description=f"Tutorial migration and updater editors in {environment['name']}.",
        )
    for uid in sorted(editor_members - members):
        team.add_member(uid)
    if api_role != "data_writer":
        namespace.grant_role(api_user_uid, "data_writer")
    # Do not silently remove a legacy membership or replace the API's editor role.
    if api_user_uid in members:
        team.remove_member(api_user_uid)
    if team_role != "editor":
        namespace.grant_role(str(team.uid), "editor", principal_kind="team")

    confirmed_members = {str(member.uid) for member in team.list_members()}
    if not editor_members.issubset(confirmed_members) or api_user_uid in confirmed_members:
        raise RuntimeError("Tutorial editor Team membership verification failed.")
    confirmed = namespace.get_access()
    expected = [
        ("user", str(operator.uid), "owner"),
        ("user", api_user_uid, "data_writer"),
        ("team", str(team.uid), "editor"),
    ]
    if any(_role(confirmed, kind, uid) != role for kind, uid, role in expected):
        raise RuntimeError("Namespace role read-back failed.")

    # Stronger access through another Team is not silently removed or treated as least privilege.
    for uid, role, allowed in [
        (api_user_uid, "data_writer", False),
        *((str(job.workload_user_uid), "editor", True) for job in targets),
    ]:
        explanation = namespace.explain("tables.create", user_uid=uid)
        if (
            explanation.get("role") != role
            or explanation.get("allowed") is not allowed
            or explanation.get("unreadable_team_uids")
        ):
            raise RuntimeError("Effective workload access is unexpected or cannot be fully verified.")

    receipt = {
        "namespace_uid": str(namespace.uid),
        "team_uid": str(team.uid),
        "membership_verified": True,
        "namespace_roles_verified": True,
        "effective_workload_roles_verified": True,
    }
    print(json.dumps(receipt), flush=True)
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Apply the previewed tutorial setup.")
    parser.add_argument(
        "--separate-api-access",
        action="store_true",
        help="Confirm removal of the API's legacy editor membership/binding in this namespace.",
    )
    args = parser.parse_args(argv)
    try:
        prepare_access(apply=args.apply, separate_api_access=args.separate_api_access)
    except Exception as error:
        detail = str(error) if isinstance(error, RuntimeError) else "A supported operation was refused."
        print(json.dumps({
            "status": "incomplete",
            "error_type": type(error).__name__,
            "detail": detail,
            "recovery": "Rerun the read-only preview; earlier confirmed operations may have succeeded.",
        }), flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
