"""Beginner-facing explanation of the SDK's Git-native project context."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from mainsequence.project_context import (
    ProjectRuntimeContextError,
    get_project_runtime_context,
)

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
    "message": "No registered Git-native ProjectBranch context is available.",
}

ProjectContextResolver = Callable[[], Any]


def _value(source: Any, field: str) -> str:
    if isinstance(source, Mapping):
        value = source.get(field)
    else:
        value = getattr(source, field, None)
    return str(value or "").strip()


def _source_details(context: Any) -> dict[str, str | None]:
    return {
        "repository_identity": _value(context, "canonical_repository_identity") or None,
        "repository_ref": _value(context, "repository_ref") or None,
        "commit_sha": _value(context, "commit_sha") or None,
    }


def _unassigned_context() -> dict[str, Any]:
    return {
        "context_source": "local-unassigned",
        "repository_branch": "local",
        "source": None,
        "project": None,
        "project_branch": None,
        "organization_environment": None,
        "experience": dict(LOCAL_EXPERIENCE),
        "learning": {
            "who_is_calling": "/me/",
            "where_is_running": "/deployment-context",
            "data_scope": "No registered ProjectBranch is available to scope platform data.",
            "selection": (
                "The API accepts no ProjectBranch or Organization Environment selector."
            ),
        },
        "note": (
            "Run from a registered Main Sequence Git worktree to resolve its ProjectBranch "
            "and the Organization Environment owned by that branch."
        ),
    }


def runtime_project_branch_uid(
    *,
    context_resolver: ProjectContextResolver = get_project_runtime_context,
) -> str | None:
    """Resolve the branch from Git; never accept a caller-supplied branch UID."""

    try:
        context = context_resolver()
    except ProjectRuntimeContextError:
        return None
    if _value(context, "status") != "resolved":
        return None
    return _value(context, "project_branch_uid") or None


def deployment_context(
    *,
    context_resolver: ProjectContextResolver = get_project_runtime_context,
) -> dict[str, Any]:
    """Explain the Git-resolved ProjectBranch and its owned Environment.

    Git repository identity, attached branch, and exact commit are the source
    identity. The backend resolves that source to one registered ProjectBranch;
    the ProjectBranch then determines the Organization Environment. Request
    parameters and environment variables select neither object.
    """

    try:
        context = context_resolver()
    except ProjectRuntimeContextError:
        return _unassigned_context()

    repository_branch = _value(context, "repository_branch") or "unknown"
    experience = BRANCH_EXPERIENCES.get(repository_branch, LOCAL_EXPERIENCE)
    if _value(context, "status") != "resolved" or not _value(
        context, "project_branch_uid"
    ):
        return {
            "context_source": "git-unregistered",
            "repository_branch": repository_branch,
            "source": _source_details(context),
            "project": None,
            "project_branch": None,
            "organization_environment": None,
            "experience": dict(experience),
            "learning": {
                "who_is_calling": "/me/",
                "where_is_running": "/deployment-context",
                "data_scope": "This Git branch is not registered as a visible ProjectBranch.",
                "selection": (
                    "The API accepts no ProjectBranch or Organization Environment selector."
                ),
            },
            "note": _value(context, "detail")
            or "No visible ProjectBranch matches this Git source.",
        }

    project_branch = getattr(context, "project_branch", None)
    environment_uid = _value(context, "organization_project_environment_uid")
    environment_name = _value(
        project_branch, "organization_project_environment_name"
    )
    environment_resolved = bool(environment_uid)

    return {
        "context_source": "git-native",
        "repository_branch": repository_branch,
        "source": _source_details(context),
        "project": {
            "uid": _value(context, "project_uid"),
        },
        "project_branch": {
            "uid": _value(context, "project_branch_uid"),
            "repository_branch": repository_branch,
        },
        "organization_environment": {
            "uid": environment_uid or None,
            "name": environment_name or None,
            "required_repository_branch": repository_branch,
            "is_production": repository_branch == "main",
            "assignment": "derived-from-project-branch",
            "resolution_status": "resolved" if environment_resolved else "unavailable",
            "resolution_message": (
                "Git resolved the registered ProjectBranch, and that ProjectBranch owns "
                "this Organization Environment."
                if environment_resolved
                else "The Git-resolved ProjectBranch has no Organization Environment."
            ),
        },
        "experience": dict(experience),
        "learning": {
            "who_is_calling": "/me/",
            "where_is_running": "/deployment-context",
            "data_scope": (
                "MetaTables and operational resources resolve inside the Organization "
                "Environment owned by this Git-resolved ProjectBranch."
            ),
            "selection": (
                "Git selects the ProjectBranch; the ProjectBranch owns the Environment. "
                "The API accepts neither UID as input."
            ),
        },
        "note": (
            "Displayed UIDs and Git provenance are diagnostics, not authorization or "
            "selection inputs."
        ),
    }
