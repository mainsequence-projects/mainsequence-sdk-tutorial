from __future__ import annotations

from mainsequence_sdk_tutorial.deployment_context import deployment_context


def test_development_runtime_has_a_visible_preview_experience() -> None:
    context = deployment_context(
        {
            "MAIN_SEQUENCE_PROJECT_UID": "project-uid",
            "MAIN_SEQUENCE_PROJECT_BRANCH_UID": "development-branch-uid",
            "MAINSEQUENCE_REPOSITORY_BRANCH": "development",
            "MAIN_SEQUENCE_ORGANIZATION_PROJECT_ENVIRONMENT_UID": "development-environment-uid",
        }
    )

    assert context["context_source"] == "backend-derived"
    assert context["repository_branch"] == "development"
    assert context["experience"]["key"] == "development-preview"
    assert "environment_uid" not in context


def test_local_process_does_not_claim_a_deployed_environment() -> None:
    context = deployment_context({})

    assert context["context_source"] == "local-unassigned"
    assert context["repository_branch"] == "local"
    assert context["experience"]["key"] == "local"
