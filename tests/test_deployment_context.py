from __future__ import annotations

from types import SimpleNamespace

from mainsequence_sdk_tutorial.deployment_context import deployment_context

RUNTIME_ENVIRONMENT = {
    "MAIN_SEQUENCE_PROJECT_UID": "project-uid",
    "MAIN_SEQUENCE_PROJECT_BRANCH_UID": "development-branch-uid",
    "MAINSEQUENCE_REPOSITORY_BRANCH": "development",
    "MAIN_SEQUENCE_ORGANIZATION_PROJECT_ENVIRONMENT_UID": "development-environment-uid",
}


def _development_project_branch(_uid: str) -> SimpleNamespace:
    return SimpleNamespace(
        uid="development-branch-uid",
        project_uid="project-uid",
        repository_branch="development",
        organization_project_environment_uid="development-environment-uid",
        organization_project_environment_name="development",
    )


def test_development_runtime_has_a_visible_preview_experience() -> None:
    context = deployment_context(
        RUNTIME_ENVIRONMENT,
        project_branch_resolver=_development_project_branch,
    )

    assert context["context_source"] == "backend-derived"
    assert context["repository_branch"] == "development"
    assert context["experience"]["key"] == "development-preview"
    assert context["project"] == {"uid": "project-uid"}
    assert context["project_branch"] == {
        "uid": "development-branch-uid",
        "repository_branch": "development",
    }
    assert context["organization_environment"] == {
        "uid": "development-environment-uid",
        "name": "development",
        "required_repository_branch": "development",
        "is_production": False,
        "assignment": "backend-derived",
        "resolution_status": "resolved",
        "resolution_message": (
            "The backend assigned this ProjectBranch to the exact compatible "
            "Organization Environment."
        ),
    }
    assert "selector" not in context


def test_local_process_does_not_claim_a_deployed_environment() -> None:
    context = deployment_context({})

    assert context["context_source"] == "local-unassigned"
    assert context["repository_branch"] == "local"
    assert context["experience"]["key"] == "local"
    assert context["project"] is None
    assert context["project_branch"] is None
    assert context["organization_environment"] is None


def test_runtime_context_reports_resolution_failure_without_accepting_a_selector() -> None:
    def unavailable(_uid: str):
        raise RuntimeError("backend detail lookup failed")

    context = deployment_context(
        RUNTIME_ENVIRONMENT,
        project_branch_resolver=unavailable,
    )

    assert context["context_source"] == "backend-derived"
    assert context["organization_environment"]["uid"] == "development-environment-uid"
    assert context["organization_environment"]["name"] is None
    assert context["organization_environment"]["resolution_status"] == "unavailable"
    assert "backend detail lookup failed" not in str(context)


def test_runtime_context_detects_identity_mismatch() -> None:
    def wrong_branch(_uid: str):
        return SimpleNamespace(
            uid="other-branch-uid",
            project_uid="project-uid",
            repository_branch="main",
            organization_project_environment_uid="production-environment-uid",
            organization_project_environment_name="production",
        )

    context = deployment_context(
        RUNTIME_ENVIRONMENT,
        project_branch_resolver=wrong_branch,
    )

    assert context["organization_environment"]["name"] is None
    assert context["organization_environment"]["resolution_status"] == "mismatch"


def test_partial_runtime_context_is_not_misrepresented_as_local() -> None:
    context = deployment_context(
        {"MAIN_SEQUENCE_PROJECT_UID": "project-uid"},
    )

    assert context["context_source"] == "incomplete-runtime-context"
    assert context["repository_branch"] == "unknown"
    assert "project_branch_uid" in context["note"]
