from __future__ import annotations

from types import SimpleNamespace

from mainsequence.code_repository_context import CodeRepositoryContextError

from mainsequence_sdk_tutorial.deployment_context import (
    deployment_context,
    runtime_code_repository_branch_uid,
)


def _context(
    *,
    branch: str = "development",
    status: str = "resolved",
    environment_uid: str | None = "development-environment-uid",
) -> SimpleNamespace:
    branch_uid = f"{branch}-branch-uid"
    code_repository_branch = (
        SimpleNamespace(
            uid=branch_uid,
            code_repository_uid="code-repository-uid",
            repository_branch=branch,
            organization_environment_uid=environment_uid,
            organization_environment_name=branch,
        )
        if status == "resolved"
        else None
    )
    return SimpleNamespace(
        status=status,
        code_repository_uid="code-repository-uid" if status == "resolved" else None,
        code_repository_branch_uid=branch_uid if status == "resolved" else None,
        organization_environment_uid=environment_uid,
        code_repository_branch=code_repository_branch,
        repository_branch=branch,
        repository_ref=f"refs/heads/{branch}",
        canonical_repository_identity=(
            "github.com/mainsequence-projects/mainsequence-sdk-tutorial"
        ),
        commit_sha="a" * 40,
        detail="No visible CodeRepositoryBranch matches this Git source.",
    )


def test_development_git_context_has_a_visible_preview_experience() -> None:
    context = deployment_context(context_resolver=_context)

    assert context["context_source"] == "git-native"
    assert context["repository_branch"] == "development"
    assert context["experience"]["key"] == "development-preview"
    assert context["code_repository"] == {"uid": "code-repository-uid"}
    assert context["code_repository_branch"] == {
        "uid": "development-branch-uid",
        "repository_branch": "development",
    }
    assert context["organization_environment"] == {
        "uid": "development-environment-uid",
        "name": "development",
        "required_repository_branch": "development",
        "is_production": False,
        "assignment": "derived-from-code-repository-branch",
        "resolution_status": "resolved",
        "resolution_message": (
            "Git resolved the registered CodeRepositoryBranch, and that CodeRepositoryBranch owns "
            "this Organization Environment."
        ),
    }
    assert context["source"]["repository_ref"] == "refs/heads/development"
    assert "selector" not in context


def test_main_git_context_has_a_production_experience() -> None:
    context = deployment_context(context_resolver=lambda: _context(branch="main"))

    assert context["experience"]["key"] == "production"
    assert context["organization_environment"]["is_production"] is True


def test_process_without_git_context_does_not_claim_an_environment() -> None:
    def unavailable():
        raise CodeRepositoryContextError("not a Git worktree")

    context = deployment_context(context_resolver=unavailable)

    assert context["context_source"] == "local-unassigned"
    assert context["repository_branch"] == "local"
    assert context["code_repository"] is None
    assert context["code_repository_branch"] is None
    assert context["organization_environment"] is None
    assert "not a Git worktree" not in str(context)


def test_unregistered_git_branch_is_not_misrepresented_as_local() -> None:
    context = deployment_context(
        context_resolver=lambda: _context(status="code_repository_branch_not_registered")
    )

    assert context["context_source"] == "git-unregistered"
    assert context["repository_branch"] == "development"
    assert context["code_repository_branch"] is None
    assert context["source"]["commit_sha"] == "a" * 40


def test_resolved_branch_without_environment_is_visible() -> None:
    context = deployment_context(
        context_resolver=lambda: _context(environment_uid=None)
    )

    assert context["context_source"] == "git-native"
    assert context["organization_environment"]["uid"] is None
    assert context["organization_environment"]["resolution_status"] == "unavailable"


def test_runtime_branch_uid_comes_only_from_git_context() -> None:
    assert runtime_code_repository_branch_uid(context_resolver=_context) == "development-branch-uid"

    def unavailable():
        raise CodeRepositoryContextError("not registered")

    assert runtime_code_repository_branch_uid(context_resolver=unavailable) is None
