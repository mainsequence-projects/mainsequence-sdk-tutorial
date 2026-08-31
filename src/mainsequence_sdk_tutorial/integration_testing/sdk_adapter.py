"""Current-SDK adapter for one Git-resolved tutorial CodeRepositoryBranch."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml
from mainsequence.client.agent_runtime_models import Agent
from mainsequence.client.exceptions import NotFoundError
from mainsequence.client.metatables.core import MetaTable
from mainsequence.client.models_foundry import CodeRepository, CodeRepositoryImage
from mainsequence.client.models_helpers import (
    CodeRepositoryResource,
    DeploymentRun,
    Job,
    JobRun,
    ResourceRelease,
)
from mainsequence.client.utils import API_ENDPOINT
from mainsequence.code_repository_context import get_code_repository_context

from mainsequence_sdk_tutorial.contracts import (
    CODE_REPOSITORY_AGENT_NAME,
    CODE_REPOSITORY_NAME,
    EXPECTED_CODE_REPOSITORY_UID,
    EXPECTED_REPOSITORY,
    JOB_ENTRYPOINT,
    JOB_NAME,
)
from mainsequence_sdk_tutorial.migrations import migration

from .models import Component, Inventory, InventoryResource, ResourceKind
from .runner import normalized_origin

ACTIVE_JOB_RUN_STATUSES = frozenset({"PENDING", "RUNNING"})
ACTIVE_DEPLOYMENT_STATES = frozenset({"queued", "running"})
WORKFLOW_PATH = Path(".mainsequence/workflows/tutorial-releases.yaml")


def _required_uid(value: Any, label: str) -> str:
    uid = str(getattr(value, "uid", "") or "").strip()
    if not uid:
        raise RuntimeError(f"{label} has no public UID.")
    return uid


def _optional_uid(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, dict):
        raw = value.get("uid")
    else:
        raw = getattr(value, "uid", None)
    uid = str(raw or "").strip()
    return uid or None


def _string_value(value: Any) -> str:
    """Serialize SDK string enums by their wire value, never their Python label."""

    return str(getattr(value, "value", value) or "")


def _api_origin(endpoint: str) -> str:
    parsed = urlsplit(endpoint)
    return normalized_origin(f"{parsed.scheme}://{parsed.netloc}")


def _workflow_release_sources(code_repository_root: Path) -> dict[tuple[str, str], str]:
    document = yaml.safe_load((code_repository_root / WORKFLOW_PATH).read_text(encoding="utf-8"))
    sources: dict[tuple[str, str], str] = {}
    for resource in document.get("resources", []):
        if resource.get("kind") != "resource_release":
            continue
        spec = resource.get("spec") or {}
        release_kind = str(spec.get("release_kind") or "")
        resource_uid = str(spec.get("resource_uid") or "")
        key = str(resource.get("key") or "")
        if not release_kind or not resource_uid or not key:
            raise RuntimeError("Every tutorial ResourceRelease workflow entry needs key and UID.")
        if (release_kind, resource_uid) in sources:
            raise RuntimeError(
                "The tutorial workflow declares the same ResourceRelease source more than once."
            )
        sources[(release_kind, resource_uid)] = key
    return sources


def _provider_table_contract() -> tuple[set[str], dict[str, set[str]], dict[str, int]]:
    identifiers: set[str] = set()
    dependencies: dict[str, set[str]] = {}
    ranks: dict[str, int] = {}
    identifier_by_table_name: dict[str, str] = {}
    models = list(migration.metatable_models)
    for index, model in enumerate(models):
        identifier = str(model.__metatable_identifier__)
        identifiers.add(identifier)
        identifier_by_table_name[str(model.__table__.name)] = identifier
        # Later provider entries are removed first. The registry remains last.
        ranks[identifier] = len(models) - index

    registry_identifier = str(migration.alembic_registry.__metatable_identifier__)
    identifiers.add(registry_identifier)
    ranks[registry_identifier] = 10_000
    dependencies[registry_identifier] = set()

    for model in models:
        identifier = str(model.__metatable_identifier__)
        model_dependencies = {registry_identifier}
        for foreign_key in model.__table__.foreign_keys:
            target_identifier = identifier_by_table_name.get(str(foreign_key.column.table.name))
            if target_identifier:
                model_dependencies.add(target_identifier)
        dependencies[identifier] = model_dependencies
    return identifiers, dependencies, ranks


class SDKIntegrationAdapter:
    """Inventory and delete tutorial-owned resources for the current Git branch."""

    def __init__(self, code_repository_root: Path) -> None:
        self.code_repository_root = code_repository_root.resolve()

    def _context(self):
        context = get_code_repository_context(code_repository_dir=self.code_repository_root)
        if context.status != "resolved":
            raise RuntimeError(f"CodeRepository context is not resolved: {context.detail}")
        if context.code_repository_uid != EXPECTED_CODE_REPOSITORY_UID:
            raise RuntimeError(
                f"Unexpected CodeRepository UID {context.code_repository_uid}."
            )
        if context.canonical_repository_identity != EXPECTED_REPOSITORY:
            raise RuntimeError(
                f"Unexpected repository {context.canonical_repository_identity}."
            )
        if context.repository_branch not in {"main", "development"}:
            raise RuntimeError(f"Unsupported tutorial branch {context.repository_branch}.")
        if not context.code_repository_branch_uid or not context.organization_environment_uid:
            raise RuntimeError("CodeRepositoryBranch or Organization Environment context is missing.")
        return context

    def snapshot(self) -> Inventory:
        context = self._context()
        branch_uid = str(context.code_repository_branch_uid)
        environment_uid = str(context.organization_environment_uid)
        code_repository = CodeRepository.get(uid=EXPECTED_CODE_REPOSITORY_UID)
        if code_repository.code_repository_name != CODE_REPOSITORY_NAME:
            raise RuntimeError(
                "Unexpected CodeRepository name "
                f"{code_repository.code_repository_name}."
            )

        declared_workflow_sources = _workflow_release_sources(self.code_repository_root)
        workflow_sources: dict[tuple[str, str], str] = {}
        for (release_kind, source_uid), workflow_key in declared_workflow_sources.items():
            source = CodeRepositoryResource.get(pk=source_uid)
            if str(source.code_repository_branch_uid) != branch_uid:
                raise RuntimeError(
                    f"Workflow source {source_uid} belongs to another CodeRepositoryBranch."
                )
            source_path = str(source.path or "").strip()
            if not source_path:
                raise RuntimeError(f"Workflow source {source_uid} has no repository path.")
            source_key = (release_kind, source_path)
            if source_key in workflow_sources:
                raise RuntimeError(
                    "The tutorial workflow declares the same release kind and path more "
                    "than once."
                )
            workflow_sources[source_key] = workflow_key

        releases: list[tuple[ResourceRelease, ResourceRelease, CodeRepositoryResource, bool]] = []
        for release_summary in ResourceRelease.filter(code_repository_branch_uid=branch_uid):
            release_uid = _required_uid(release_summary, "ResourceRelease")
            release_detail = ResourceRelease.get(pk=release_uid)
            current_source = CodeRepositoryResource.get(pk=str(release_detail.resource_uid))
            if str(current_source.code_repository_branch_uid) != branch_uid:
                raise RuntimeError(
                    f"ResourceRelease {release_uid} points to another CodeRepositoryBranch."
                )
            release_source = (
                _string_value(release_detail.release_kind),
                str(current_source.path or ""),
            )
            releases.append(
                (
                    release_summary,
                    release_detail,
                    current_source,
                    release_source in workflow_sources,
                )
            )
        release_job_components: dict[str, Component] = {}
        resources: list[InventoryResource] = []
        for release_summary, release, current_source, is_declared in releases:
            release_uid = _required_uid(release, "ResourceRelease")
            release_kind = _string_value(release.release_kind)
            component = (
                Component.API
                if release_kind == "fastapi" and is_declared
                else Component.UNDECLARED_RELEASE
            )
            related_job_uid = str(release.related_job_uid or "").strip()
            if related_job_uid:
                release_job_components[related_job_uid] = component
            resources.append(
                InventoryResource(
                    uid=release_uid,
                    kind=ResourceKind.RESOURCE_RELEASE,
                    component=component,
                    name=str(release_summary.name or release.name or release_uid),
                    code_repository_branch_uid=branch_uid,
                    organization_environment_uid=environment_uid,
                    depends_on_uids=(related_job_uid,) if related_job_uid else (),
                    metadata={
                        "release_kind": release_kind,
                        "resource_uid": str(release.resource_uid),
                        "resource_path": str(current_source.path or ""),
                        "automatic_deployment": bool(release.automatic_deployment),
                        "automatic_redeployment_tag_regex": (
                            release.automatic_redeployment_policy.tag_regex
                            if release.automatic_redeployment_policy
                            else None
                        ),
                        "cors_allowed_origins": list(release.cors_allowed_origins or []),
                        "workflow_key": workflow_sources.get(
                            (release_kind, str(current_source.path or ""))
                        ),
                    },
                )
            )

        jobs = list(Job.filter(code_repository_branch_uid=branch_uid))
        tutorial_jobs: list[Job] = []
        for job in jobs:
            job_uid = _required_uid(job, "Job")
            if job_uid in release_job_components:
                component = release_job_components[job_uid]
            elif job.name == JOB_NAME and job.execution_path == JOB_ENTRYPOINT:
                component = Component.PIPELINE
            else:
                continue
            tutorial_jobs.append(job)
            resources.append(
                InventoryResource(
                    uid=job_uid,
                    kind=ResourceKind.JOB,
                    component=component,
                    name=str(job.name),
                    code_repository_branch_uid=branch_uid,
                    organization_environment_uid=environment_uid,
                    depends_on_uids=(str(job.related_image_uid),)
                    if job.related_image_uid
                    else (),
                    metadata={
                        "execution_path": job.execution_path,
                        "generated_for_release": job_uid in release_job_components,
                        "automatic_deployment": bool(job.automatic_deployment),
                        "automatic_redeployment_tag_regex": (
                            job.automatic_redeployment_policy.tag_regex
                            if job.automatic_redeployment_policy
                            else None
                        ),
                        "commit": str(job.code_repository_commit_hash or ""),
                    },
                )
            )

        visible_agents = Agent.filter(
            organization_environment_uid=environment_uid,
            agent_type="code-repository-executor",
        )
        for agent in visible_agents:
            if agent.code_repository_branch_uid != branch_uid or agent.name != CODE_REPOSITORY_AGENT_NAME:
                continue
            resources.append(
                InventoryResource(
                    uid=_required_uid(agent, "Agent"),
                    kind=ResourceKind.AGENT,
                    component=Component.AGENT,
                    name=str(agent.name),
                    code_repository_branch_uid=branch_uid,
                    organization_environment_uid=environment_uid,
                    metadata={
                        "agent_type": str(agent.agent_type),
                        "agent_service_uid": agent.agent_service_uid,
                        "automatic_deployment": bool(
                            agent.agent_service_automatic_deployment
                        ),
                        "llm_provider": str(agent.llm_provider),
                        "llm_model": str(agent.llm_model),
                    },
                )
            )

        images = list(CodeRepositoryImage.filter(related_code_repository_branch_uid=branch_uid))
        for image in images:
            base_image_uid = _optional_uid(image.base_image)
            title = str(image.title or image.key)
            base_image_catalog_role = str(
                getattr(image.base_image, "catalog_role", "") or ""
            )
            if base_image_uid and not base_image_catalog_role:
                image_role = "code_repository_executor"
            elif base_image_catalog_role == "code_repository_base":
                image_role = "code_repository_runtime"
            else:
                image_role = "other"
            resources.append(
                InventoryResource(
                    uid=_required_uid(image, "CodeRepositoryImage"),
                    kind=ResourceKind.CODE_REPOSITORY_IMAGE,
                    component=Component.IMAGE,
                    name=title,
                    code_repository_branch_uid=branch_uid,
                    organization_environment_uid=environment_uid,
                    depends_on_uids=(base_image_uid,) if base_image_uid else (),
                    metadata={
                        "commit": str(image.code_repository_commit_hash or ""),
                        "is_ready": bool(image.is_ready),
                        "image_role": image_role,
                    },
                )
            )

        identifiers, table_dependencies, table_ranks = _provider_table_contract()
        meta_tables = list(MetaTable.filter(identifier__in=sorted(identifiers)))
        metatable_uid_by_identifier = {
            str(table.identifier): _required_uid(table, "MetaTable") for table in meta_tables
        }
        for table in meta_tables:
            identifier = str(table.identifier)
            provider_key = str(table.migration_provider_key or "")
            if provider_key != migration.migration_provider_key:
                raise RuntimeError(
                    f"MetaTable {identifier} is not owned by the tutorial migration provider."
                )
            dependency_uids = tuple(
                sorted(
                    metatable_uid_by_identifier[dependency]
                    for dependency in table_dependencies.get(identifier, set())
                    if dependency in metatable_uid_by_identifier
                )
            )
            resources.append(
                InventoryResource(
                    uid=_required_uid(table, "MetaTable"),
                    kind=ResourceKind.META_TABLE,
                    component=Component.DATA,
                    name=identifier,
                    code_repository_branch_uid=branch_uid,
                    organization_environment_uid=environment_uid,
                    depends_on_uids=dependency_uids,
                    metadata={
                        "identifier": identifier,
                        "migration_provider_key": provider_key,
                        "physical_table_name": table.physical_table_name,
                        "delete_rank": table_ranks[identifier],
                    },
                )
            )

        active_job_runs: list[str] = []
        for job in tutorial_jobs:
            for run in JobRun.filter(job__uid=_required_uid(job, "Job")):
                if str(run.status or "").upper() in ACTIVE_JOB_RUN_STATUSES:
                    active_job_runs.append(_required_uid(run, "JobRun"))

        active_deployment_runs = [
            _required_uid(run, "DeploymentRun")
            for run in DeploymentRun.filter(code_repository_branch_uid=branch_uid)
            if str(run.state or "").lower() in ACTIVE_DEPLOYMENT_STATES
        ]
        git_status = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=self.code_repository_root,
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        return Inventory(
            code_repository_uid=EXPECTED_CODE_REPOSITORY_UID,
            code_repository_name=CODE_REPOSITORY_NAME,
            repository=EXPECTED_REPOSITORY,
            repository_branch=context.repository_branch,
            code_repository_branch_uid=branch_uid,
            organization_environment_uid=environment_uid,
            git_commit=context.commit_sha,
            git_dirty=bool(git_status.strip()),
            backend_origin=_api_origin(API_ENDPOINT),
            resources=tuple(resources),
            active_job_run_uids=tuple(sorted(active_job_runs)),
            active_deployment_run_uids=tuple(sorted(active_deployment_runs)),
        )

    def _model_and_kwargs(self, resource: InventoryResource):
        if resource.kind is ResourceKind.RESOURCE_RELEASE:
            return ResourceRelease, {}
        if resource.kind is ResourceKind.AGENT:
            return Agent, {
                "organization_environment_uid": resource.organization_environment_uid
            }
        if resource.kind is ResourceKind.JOB:
            return Job, {}
        if resource.kind is ResourceKind.CODE_REPOSITORY_IMAGE:
            return CodeRepositoryImage, {}
        if resource.kind is ResourceKind.META_TABLE:
            return MetaTable, {}
        raise ValueError(f"Unsupported resource kind {resource.kind}.")

    def exists(self, resource: InventoryResource) -> bool:
        model, kwargs = self._model_and_kwargs(resource)
        try:
            instance = model.get(pk=resource.uid, **kwargs)
        except NotFoundError:
            return False
        code_repository_branch_uid = _optional_uid(
            getattr(instance, "code_repository_branch_uid", None)
            or getattr(instance, "related_code_repository_branch_uid", None)
        )
        if code_repository_branch_uid and code_repository_branch_uid != resource.code_repository_branch_uid:
            raise RuntimeError(f"Resource {resource.uid} moved to another CodeRepositoryBranch.")
        environment_uid = _optional_uid(
            getattr(instance, "organization_environment_uid", None)
        )
        if environment_uid and environment_uid != resource.organization_environment_uid:
            raise RuntimeError(
                f"Resource {resource.uid} moved to another Organization Environment."
            )
        return True

    def delete(self, resource: InventoryResource) -> None:
        model, _ = self._model_and_kwargs(resource)
        if (
            resource.kind is ResourceKind.META_TABLE
            and resource.metadata.get("migration_provider_key")
        ):
            MetaTable.delete_with_cascade_by_uid(
                resource.uid,
                confirm_cascade_delete=True,
                delete_referencing_meta_tables=False,
                delete_referencing_time_index_meta_tables=False,
                override_schema_management_protection=True,
            )
            return

        # Default deletion deliberately keeps every protection check. The
        # generated plan removes dependencies explicitly before their owners.
        model.destroy_by_uid(resource.uid)
