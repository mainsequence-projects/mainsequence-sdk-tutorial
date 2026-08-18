"""Read-only presentation of backend-injected ProjectBranch runtime context."""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any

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


def deployment_context(environ: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Return diagnostic context without selecting or authorizing an environment.

    The backend writes these reserved values into deployed Project runtimes. They
    are used here only to show which branch is answering. They are never accepted
    from an API request and are not used as authorization.
    """

    source = os.environ if environ is None else environ
    values = {
        field: str(source.get(environment_name) or "").strip()
        for field, environment_name in RUNTIME_CONTEXT_ENVIRONMENT.items()
    }
    complete = all(values.values())
    repository_branch = values["repository_branch"] if complete else "local"
    experience = BRANCH_EXPERIENCES.get(repository_branch, LOCAL_EXPERIENCE)

    return {
        "context_source": "backend-derived" if complete else "local-unassigned",
        "repository_branch": repository_branch,
        "experience": dict(experience),
        "note": (
            "This is a read-only diagnostic injected by the platform; "
            "this API does not choose an Organization Environment."
        ),
    }
