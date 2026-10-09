"""Prepare this tutorial's hosted namespace access as an Organization admin.

Preview by default. This is operator setup, never a deployment Job or API startup hook.
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from mainsequence.client import Job, ResourceRelease, Team, User
from mainsequence.client.utils import make_request
from metatables import MetaTable, get_runtime_status

from mainsequence_sdk_tutorial.contracts import (
    CODE_REPOSITORY_NAME,
    JOB_ENTRYPOINT,
    METATABLE_NAMESPACE,
    MIGRATION_JOB_ENTRYPOINT,
)
from mainsequence_sdk_tutorial.integration_testing.sdk_adapter import SDKIntegrationAdapter


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Apply the displayed additive setup.")
    args = parser.parse_args()
    context = SDKIntegrationAdapter(Path.cwd())._context()
    state = get_runtime_status()
    environment = state.get("hosted_environment") or {}
    if (
        state.get("local_mode") is not False
        or environment.get("status") != "verified"
        or str(environment.get("uid")) != str(context.organization_environment_uid)
        or (state.get("bootstrap") or {}).get("status") != "ready"
    ):
        raise RuntimeError("Requires the current branch's verified, ready hosted MetaTables API.")
    if not state.get("is_admin"):
        raise RuntimeError("An Organization admin must prepare namespace access.")
    operator = User.get_authenticated_user_details()
    if str(operator.uid) != str(state.get("user_uid")):
        raise RuntimeError("Platform and MetaTables operator identities differ.")

    branch_uid = str(context.code_repository_branch_uid)
    jobs = list(Job.filter(code_repository_branch_uid=branch_uid))
    targets = []
    for path in (MIGRATION_JOB_ENTRYPOINT, JOB_ENTRYPOINT):
        matches = [job for job in jobs if job.execution_path == path]
        if len(matches) != 1 or not matches[0].workload_user_uid:
            raise RuntimeError(f"Expected one declared Job with a workload User: {path}")
        targets.append(matches[0])
    releases = [
        release
        for release in ResourceRelease.filter(code_repository_branch_uid=branch_uid)
        if release.release_kind == "fastapi"
    ]
    if len(releases) != 1 or not releases[0].workload_user_uid:
        raise RuntimeError("Expected one tutorial FastAPI release with a workload User.")
    targets.extend(releases)
    # The maintainer needs a grant too: admin alone does not grant ordinary table reads.
    wanted = {str(operator.uid), *(str(target.workload_user_uid) for target in targets)}
    team_name = f"{CODE_REPOSITORY_NAME}-{environment['name']}"
    teams = [team for team in Team.filter(search=team_name) if team.name == team_name]
    if len(teams) > 1:
        raise RuntimeError("Ambiguous owning Team; resolve it before granting access.")
    team = teams[0] if teams else None
    if team is not None and team.is_active is False:
        raise RuntimeError("The existing owning Team is inactive.")

    base = MetaTable.get_object_url().split("/meta-tables")[0]

    def request(method: str, path: str, body: dict | None = None) -> dict:
        response = make_request(
            MetaTable.build_session(),
            method,
            base + path,
            MetaTable.LOADERS,
            payload={} if body is None else {"json": body},
            time_out=30,
        )
        if response.status_code not in (200, 201):
            raise RuntimeError(f"MetaTables {method} {path}: HTTP {response.status_code}")
        return response.json()

    namespaces = [
        item
        for item in request("GET", f"/security/resources/?search={METATABLE_NAMESPACE}").get(
            "namespaces", []
        )
        if item["name"] == METATABLE_NAMESPACE
    ]
    if len(namespaces) > 1:
        raise RuntimeError("Ambiguous tutorial namespace.")
    namespace = namespaces[0] if namespaces else None
    report = {
        "apply": args.apply,
        "operator": operator.email,
        "branch": context.repository_branch,
        "environment": environment["name"],
        "metatables_api": base,
        "data_source_uid": state["data_source"]["uid"],
        "team": team_name,
        "namespace": METATABLE_NAMESPACE,
        "workloads": [
            {"uid": str(t.uid), "name": t.name, "workload_user_uid": str(t.workload_user_uid)}
            for t in targets
        ],
        "maintainer_user_uid": str(operator.uid),
        "access": "Team Writer on tutorial namespace only",
    }
    print(json.dumps(report, indent=2), flush=True)
    if not args.apply:
        return

    if team is None:
        team = Team.create(
            name=team_name,
            description=f"Owns tutorial tables in {environment['name']}; tutorial workloads and maintainers.",
        )
    members = {str(member.uid) for member in team.list_members()}
    missing = sorted(wanted - members)
    if missing:
        team.add_members(missing)
    if not wanted.issubset({str(member.uid) for member in team.list_members()}):
        raise RuntimeError("Team membership verification failed.")
    if namespace is None:
        namespace = request("POST", "/security/namespaces/", {"name": METATABLE_NAMESPACE})
    path = f"/namespaces/{namespace['uid']}/permissions"
    access = request("GET", path)
    assignments = copy.deepcopy(access["assignments"])
    changed = False
    for level in ("view", "edit"):
        if str(team.uid) not in assignments[level]["teams"]:
            assignments[level]["teams"].append(str(team.uid))
            changed = True
    if changed:
        request("PUT", path, {"revision": access["revision"], "assignments": assignments})
    confirmed = request("GET", path)
    if not all(
        str(team.uid) in confirmed["assignments"][level]["teams"] for level in ("view", "edit")
    ):
        raise RuntimeError("Namespace grant verification failed.")
    print(
        json.dumps(
            {
                "team_uid": str(team.uid),
                "namespace_uid": str(namespace["uid"]),
                "membership_verified": True,
                "namespace_writer_verified": True,
            }
        )
    )


if __name__ == "__main__":
    main()
