"""Read-only presentation of backend-injected ProjectBranch runtime context."""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from typing import Any

from mainsequence.client.models_foundry import ProjectBranch

RUNTIME_CONTEXT_ENVIRONMENT = {
    "project_uid": "MAIN_SEQUENCE_PROJECT_UID",
    "project_branch_uid": "MAIN_SEQUENCE_PROJECT_BRANCH_UID",
    "repository_branch": "MAINSEQUENCE_REPOSITORY_BRANCH",
    "organization_project_environment_uid": (
        "MAIN_SEQUENCE_ORGANIZATION_PROJECT_ENVIRONMENT_UID"
    ),
}

BRANCH_EXPERIENCES = {
    "main": {
        "key": "production",
        "label": "PRODUCTION",
        "message": "Stable main-branch experience.",
    },
    "development": {
        "key": "development-preview",
        "label": "DEVELOPMENT PREVIEW",
        "message": "Preview lane: validate changes here before promoting code to main.",
    },
}
LOCAL_EXPERIENCE = {
    "key": "local",
    "label": "LOCAL DEVELOPMENT",
    "message": "No deployed ProjectBranch runtime context is installed in this process.",
}

ProjectBranchResolver = Callable[[str], Any]


def _value(source: Any, field: str) -> str:
    if isinstance(source, Mapping):
        value = source.get(field)
    else:
        value = getattr(source, field, None)
    return str(value or "").strip()


def _resolve_project_branch(project_branch_uid: str) -> ProjectBranch:
    """Read the branch record selected by backend-injected runtime context."""

    return ProjectBranch.get_by_uid(project_branch_uid)


def runtime_project_branch_uid(
    environ: Mapping[str, str] | None = None,
) -> str | None:
    """Read the backend-written branch UID without treating it as caller input.

    The SDK session receives its actual branch authority from authenticated runtime
    context. This value is used only to reject a Job returned for another branch.
    """

    source = os.environ if environ is None else environ
    value = str(source.get(RUNTIME_CONTEXT_ENVIRONMENT["project_branch_uid"]) or "").strip()
    return value or None


def deployment_context(
    environ: Mapping[str, str] | None = None,
    *,
    project_branch_resolver: ProjectBranchResolver = _resolve_project_branch,
) -> dict[str, Any]:
    """Return teaching context without selecting or authorizing an environment.

    The backend writes these reserved values into deployed Project runtimes. They
    are used here only to show which ProjectBranch and Organization Environment are
    answering. They are never accepted from an API request and are not used as
    authorization.
    """

    source = os.environ if environ is None else environ
    values = {
        field: str(source.get(environment_name) or "").strip()
        for field, environment_name in RUNTIME_CONTEXT_ENVIRONMENT.items()
    }
    if not any(values.values()):
        return {
            "context_source": "local-unassigned",
            "repository_branch": "local",
            "project": None,
            "project_branch": None,
            "organization_environment": None,
            "experience": dict(LOCAL_EXPERIENCE),
            "learning": {
                "who_is_calling": "/me/",
                "where_is_running": "/deployment-context",
                "data_scope": (
                    "No deployed Organization Environment is assigned to this local process."
                ),
                "selection": (
                    "The API accepts no ProjectBranch or Organization Environment selector."
                ),
            },
            "note": (
                "Run the released API to see backend-derived ProjectBranch and "
                "Organization Environment context."
            ),
        }

    missing_fields = sorted(field for field, value in values.items() if not value)
    if missing_fields:
        return {
            "context_source": "incomplete-runtime-context",
            "repository_branch": "unknown",
            "project": None,
            "project_branch": None,
            "organization_environment": None,
            "experience": dict(LOCAL_EXPERIENCE),
            "learning": {
                "who_is_calling": "/me/",
                "where_is_running": "/deployment-context",
                "data_scope": "Runtime data scope cannot be explained from partial context.",
                "selection": (
                    "The API accepts no ProjectBranch or Organization Environment selector."
                ),
            },
            "note": (
                "The platform runtime context is incomplete; missing fields: "
                + ", ".join(missing_fields)
                + "."
            ),
        }

    repository_branch = values["repository_branch"]
    experience = BRANCH_EXPERIENCES.get(repository_branch, LOCAL_EXPERIENCE)
    environment_name: str | None = None
    resolution_status = "resolved"
    resolution_message = (
        "The backend assigned this ProjectBranch to the exact compatible "
        "Organization Environment."
    )

    try:
        project_branch = project_branch_resolver(values["project_branch_uid"])
        observed = {
            "project_uid": _value(project_branch, "project_uid"),
            "project_branch_uid": _value(project_branch, "uid"),
            "repository_branch": _value(project_branch, "repository_branch"),
            "organization_project_environment_uid": _value(
                project_branch,
                "organization_project_environment_uid",
            ),
        }
        if observed != values:
            resolution_status = "mismatch"
            resolution_message = (
                "The injected runtime context does not match the current ProjectBranch record."
            )
        else:
            environment_name = (
                _value(project_branch, "organization_project_environment_name") or None
            )
    except Exception:
        resolution_status = "unavailable"
        resolution_message = (
            "The injected context is complete, but ProjectBranch details are temporarily "
            "unavailable."
        )

    return {
        "context_source": "backend-derived",
        "repository_branch": repository_branch,
        "project": {
            "uid": values["project_uid"],
        },
        "project_branch": {
            "uid": values["project_branch_uid"],
            "repository_branch": repository_branch,
        },
        "organization_environment": {
            "uid": values["organization_project_environment_uid"],
            "name": environment_name,
            "required_repository_branch": repository_branch,
            "is_production": repository_branch == "main",
            "assignment": "backend-derived",
            "resolution_status": resolution_status,
            "resolution_message": resolution_message,
        },
        "experience": dict(experience),
        "learning": {
            "who_is_calling": "/me/",
            "where_is_running": "/deployment-context",
            "data_scope": (
                "MetaTables and other operational resources resolve inside this exact "
                "Organization Environment."
            ),
            "selection": (
                "The API accepts no ProjectBranch or Organization Environment selector."
            ),
        },
        "note": (
            "This is a read-only explanation of platform context. Displayed UIDs are "
            "diagnostic identities, not authorization or selection inputs."
        ),
    }
