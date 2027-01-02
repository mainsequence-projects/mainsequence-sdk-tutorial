"""Current-SDK adapter for one Git-resolved tutorial CodeRepositoryBranch."""

from __future__ import annotations

import subprocess
from dataclasses import replace
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml
from mainsequence.client.agent_runtime_models import Agent
from mainsequence.client.exceptions import NotFoundError, raise_for_response
from mainsequence.client.models_foundry import (
    CodeRepository,
    CodeRepositoryBranch,
    CodeRepositoryImage,
)
from mainsequence.client.models_helpers import (
    CodeRepositoryResource,
    DeploymentRun,
    Job,
    JobRun,
    ResourceRelease,
)
from mainsequence.client.utils import API_ENDPOINT, make_request
from mainsequence.code_repository_context import get_code_repository_context
from metatables import MetaTable, get_runtime_context, resolve_api_endpoint

from mainsequence_sdk_tutorial.contracts import (
    ALEMBIC_VERSION_TABLE_NAME,
    ARTIFACT_CHECK_JOB_ENTRYPOINT,
    ARTIFACT_CHECK_JOB_NAME,
    CODE_REPOSITORY_NAME,
    EXPECTED_CODE_REPOSITORY_UID,
    EXPECTED_REPOSITORY,
    JOB_ENTRYPOINT,
    JOB_NAME,
    METATABLE_NAMESPACE,
    MIGRATION_JOB_ENTRYPOINT,
    MIGRATION_JOB_NAME,
    TUTORIAL_AGENT_KEYS,
)
from mainsequence_sdk_tutorial.migrations import migration

from .models import Component, Inventory, InventoryResource, InventoryScope, ResourceKind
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


def _workflow_release_sources(code_repository_root: Path) -> dict[str, tuple[str, str]]:
    document = yaml.safe_load((code_repository_root / WORKFLOW_PATH).read_text(encoding="utf-8"))
    sources: dict[str, tuple[str, str]] = {}
    for resource in document.get("resources", []):
        resource_kind = str(resource.get("kind") or "")
        if resource_kind not in {"fastapi", "static_site", "harness_agent"}:
            continue
        spec = resource.get("spec") or {}
        source_path = str(spec.get("source_path") or "").strip()
        key = str(resource.get("key") or "")
        if not source_path or not key:
            raise RuntimeError("Every tutorial release workflow entry needs a key and source_path.")
        source = (resource_kind, source_path)
        if key in sources:
            raise RuntimeError("The tutorial workflow declares a resource key more than once.")
        sources[key] = source
    return sources


def _workflow_release_keys(branch_uid: str) -> dict[str, str]:
    """Read sealed workflow steps, not names or shared entrypoint paths, as identity evidence."""

    response = make_request(
        s=CodeRepositoryBranch.build_session(),
        loaders=CodeRepositoryBranch.LOADERS,
        r_type="GET",
        url=f"{CodeRepositoryBranch.get_object_url()}/{branch_uid}/",
        payload={"params": {"include": "workflow_runs"}},
        time_out=30,
    )
    raise_for_response(response)
    document = response.json()
    if str(document.get("uid")) != branch_uid or str(
        document.get("code_repository_uid")
    ) != EXPECTED_CODE_REPOSITORY_UID:
        raise RuntimeError("Workflow evidence belongs to another repository branch.")
    if not isinstance(document.get("workflow_runs"), list):
        raise RuntimeError("The backend must expose workflow_runs for exact Agent binding.")
    bindings: dict[str, str] = {}
    visited: set[str] = set()
    for run in document["workflow_runs"]:
        if run.get("workflow_path") != WORKFLOW_PATH.as_posix():
            continue
        for step in run.get("steps", []):
            key = str(step.get("resource_key") or "")
            if key not in {*TUTORIAL_AGENT_KEYS, "tutorial_api"}:
                continue
            if step.get("operation") != "deploy" or key in visited:
                continue
            uid = step.get("deployment_run_uid")
            if not uid:
                continue
            deployment = DeploymentRun.get(pk=str(uid))
            if str(deployment.code_repository_branch_uid) != branch_uid:
                raise RuntimeError("Workflow deployment belongs to another branch.")
            target_uid = str(deployment.target.uid)
            if target_uid in bindings and bindings[target_uid] != key:
                raise RuntimeError("Workflow target has ambiguous resource keys.")
            bindings[target_uid] = key
            visited.add(key)
    return bindings


def _provider_table_contract() -> tuple[dict[str, str], dict[str, set[str]], dict[str, int]]:
    dependencies: dict[str, set[str]] = {}
    ranks: dict[str, int] = {}
    identifier_by_table_name: dict[str, str] = {}
    models = list(migration.metatable_models)
    for index, model in enumerate(models):
        identifier = str(model.__metatable_identifier__)
        identifier_by_table_name[str(model.__table__.name)] = identifier
        # Later provider entries are removed first. The registry remains last.
        ranks[identifier] = len(models) - index

    registry_identifier = str(migration.alembic_registry.__metatable_identifier__)
    identifier_by_table_name[ALEMBIC_VERSION_TABLE_NAME] = registry_identifier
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
    return identifier_by_table_name, dependencies, ranks


class SDKIntegrationAdapter:
    """Inventory and delete tutorial-owned resources for the current Git branch."""

    def __init__(
        self, code_repository_root: Path, *, scope: InventoryScope = InventoryScope.FULL
    ) -> None:
        self.code_repository_root = code_repository_root.resolve()
        self.scope = InventoryScope(scope)

    def _context(self):
        context = get_code_repository_context(code_repository_dir=self.code_repository_root)
        if context.status != "resolved":
            raise RuntimeError(f"CodeRepository context is not resolved: {context.detail}")
        if context.code_repository_uid != EXPECTED_CODE_REPOSITORY_UID:
            raise RuntimeError(f"Unexpected CodeRepository UID {context.code_repository_uid}.")
        if context.canonical_repository_identity != EXPECTED_REPOSITORY:
            raise RuntimeError(f"Unexpected repository {context.canonical_repository_identity}.")
        if context.repository_branch not in {"main", "development"}:
            raise RuntimeError(f"Unsupported tutorial branch {context.repository_branch}.")
        if not context.code_repository_branch_uid or not context.organization_environment_uid:
            raise RuntimeError(
                "CodeRepositoryBranch or Organization Environment context is missing."
            )
        return context

    def snapshot(self) -> Inventory:
        context = self._context()
        branch_uid = str(context.code_repository_branch_uid)
        environment_uid = str(context.organization_environment_uid)
        code_repository = CodeRepository.get(uid=EXPECTED_CODE_REPOSITORY_UID)
        if code_repository.code_repository_name != CODE_REPOSITORY_NAME:
            raise RuntimeError(
                f"Unexpected CodeRepository name {code_repository.code_repository_name}."
            )

        workflow_sources = _workflow_release_sources(self.code_repository_root)
        workflow_keys = _workflow_release_keys(branch_uid)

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
                    workflow_sources.get(workflow_keys.get(release_uid, "")) == release_source,
                )
            )
        release_job_components: dict[str, Component] = {}
        release_job_keys: dict[str, str] = {}
        resources: list[InventoryResource] = []
        for release_summary, release, current_source, is_declared in releases:
            release_uid = _required_uid(release, "ResourceRelease")
            release_kind = _string_value(release.release_kind)
            workflow_key = workflow_keys.get(release_uid)
            if release_kind == "harness_agent" and (
                not is_declared or workflow_key not in TUTORIAL_AGENT_KEYS
            ):
                raise RuntimeError(
                    "Cannot prove this Agent's declared workflow-key binding; cleanup is blocked."
                )
            if is_declared and release_kind == "fastapi":
                component = Component.API
            elif is_declared and release_kind == "harness_agent":
                component = Component.AGENT
            else:
                component = Component.UNDECLARED_RELEASE
            related_job_uid = str(getattr(release, "related_job_uid", "") or "").strip()
            if related_job_uid:
                release_job_components[related_job_uid] = component
                release_job_keys[related_job_uid] = workflow_key or ""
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
                        "resource_uid": str(getattr(release, "resource_uid", "") or ""),
                        "resource_path": str(current_source.path or ""),
                        "automatic_deployment": bool(release.automatic_deployment),
                        "automatic_redeployment_tag_regex": (
                            release.automatic_redeployment_policy.tag_regex
                            if release.automatic_redeployment_policy
                            else None
                        ),
                        "cors_allowed_origins": list(
                            getattr(release, "cors_allowed_origins", None) or []
                        ),
                        "workflow_key": workflow_key,
                    },
                )
            )

        agent_releases = {
            item.uid: item for item in resources
            if item.kind is ResourceKind.RESOURCE_RELEASE and item.component is Component.AGENT
        }
        bound_agent_releases: set[str] = set()
        # Agent.filter is scoped by the SDK to this Git-resolved Environment.
        for agent in Agent.filter():
            if str(agent.code_repository_branch_uid or "") != branch_uid:
                continue
            release_uid = str(agent.runtime_release_uid or "")
            if release_uid not in agent_releases or release_uid in bound_agent_releases:
                raise RuntimeError("Agent/release binding is missing or ambiguous; cleanup is blocked.")
            bound_agent_releases.add(release_uid)
            release = agent_releases[release_uid]
            agent_uid = _required_uid(agent, "Agent")
            resources = [
                replace(item, depends_on_uids=(*item.depends_on_uids, agent_uid))
                if item.uid == release_uid else item for item in resources
            ]
            resources.append(InventoryResource(
                uid=agent_uid, kind=ResourceKind.AGENT, component=Component.AGENT,
                name=agent.name, code_repository_branch_uid=branch_uid,
                organization_environment_uid=environment_uid,
                metadata={"workflow_key": release.metadata["workflow_key"],
                          "runtime_release_uid": release_uid},
            ))
        if bound_agent_releases != set(agent_releases):
            raise RuntimeError("A declared Agent release has no discoverable durable Agent.")

        jobs = list(Job.filter(code_repository_branch_uid=branch_uid))
        tutorial_jobs: list[Job] = []
        for job in jobs:
            job_uid = _required_uid(job, "Job")
            if job_uid in release_job_components:
                component = release_job_components[job_uid]
            elif job.name == JOB_NAME and job.execution_path == JOB_ENTRYPOINT:
                component = Component.PIPELINE
            elif (
                job.name == MIGRATION_JOB_NAME
                and job.execution_path == MIGRATION_JOB_ENTRYPOINT
            ):
                component = Component.MIGRATION
            elif (
                job.name == ARTIFACT_CHECK_JOB_NAME
                and job.execution_path == ARTIFACT_CHECK_JOB_ENTRYPOINT
            ):
                component = Component.ARTIFACT_CHECK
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
                    depends_on_uids=(str(job.related_image_uid),) if job.related_image_uid else (),
                    metadata={
                        "execution_path": job.execution_path,
                        "generated_for_release": job_uid in release_job_components,
                        "workflow_key": release_job_keys.get(job_uid),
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

        images = list(CodeRepositoryImage.filter(related_code_repository_branch_uid=branch_uid))
        for image in images:
            base_image_uid = _optional_uid(image.base_image)
            title = str(image.title or image.key)
            base_image_catalog_role = str(getattr(image.base_image, "catalog_role", "") or "")
            if base_image_catalog_role == "code_repository_base":
                image_role = "project"
            elif base_image_uid:
                image_role = "derived"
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

        if self.scope is not InventoryScope.DEPLOYMENTS:
            resources.extend(self._table_resources())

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
            scope=self.scope,
            active_job_run_uids=tuple(sorted(active_job_runs)),
            active_deployment_run_uids=tuple(sorted(active_deployment_runs)),
        )

    def _table_resources(self) -> list[InventoryResource]:
        # No fallback to an empty table set: a failed full inventory stays failed.
        resources: list[InventoryResource] = []
        expected, table_dependencies, table_ranks = _provider_table_contract()
        table_context = get_runtime_context()
        data_source_uid = str((table_context.data_source or {}).get("uid") or "")
        table_api_endpoint = resolve_api_endpoint().url
        if not data_source_uid:
            raise RuntimeError("The MetaTables API has no active DataSource.")
        # The provider key survives a namespace upgrade. Filtering on the new names alone
        # would silently hide the old hosted tables and incorrectly suggest a clean slate.
        meta_tables = list(
            MetaTable.filter(
                migration_provider_key=migration.migration_provider_key,
                data_source__uid=data_source_uid,
            )
        )
        legacy = self.scope is InventoryScope.LEGACY_PUBLIC
        schema_name = METATABLE_NAMESPACE
        if legacy:
            if table_context.dialect != "postgresql":
                raise RuntimeError("Legacy public teardown is only for hosted PostgreSQL.")
            schema_name = "public"
            expected = {f"{METATABLE_NAMESPACE}__{k}": v for k, v in expected.items()}
            scoped = MetaTable.filter(namespace=METATABLE_NAMESPACE, data_source__uid=data_source_uid)
            if {str(t.uid) for t in scoped} != {str(t.uid) for t in meta_tables}:
                raise RuntimeError("Legacy namespace and provider disagree; stop before deletion.")
        for table in meta_tables:
            schema, name = table.relation
            if (
                schema != schema_name
                or name not in expected
                or expected[name] != table.identifier
                or table.namespace != METATABLE_NAMESPACE
            ):
                raise RuntimeError(
                    f"Unexpected tutorial table binding: {schema}.{name}. "
                    "Verify the namespace, name and identifier before proceeding."
                )
        metatable_uid_by_identifier = {
            str(table.identifier): _required_uid(table, "MetaTable") for table in meta_tables
        }
        if len(meta_tables) != len(metatable_uid_by_identifier):
            raise RuntimeError("The tutorial provider returned duplicate table identities.")
        for table in meta_tables:
            identifier = str(table.identifier)
            provider_key = str(table.migration_provider_key or "")
            if str(table.data_source_uid or "") != data_source_uid:
                raise RuntimeError(f"MetaTable {identifier} is outside the active DataSource.")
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
                    code_repository_branch_uid=None,
                    organization_environment_uid=None,
                    depends_on_uids=dependency_uids,
                    metadata={
                        "identifier": identifier,
                        "data_source_uid": data_source_uid,
                        "api_endpoint": table_api_endpoint,
                        "migration_provider_key": provider_key,
                        "physical_table_name": table.physical_table_name,
                        "namespace": table.namespace,
                        "schema": table.relation[0],
                        "table_name": table.relation[1],
                        "concept_name": table.concept_name,
                        "provisioning_status": table.provisioning_status,
                        "delete_rank": table_ranks[identifier],
                    },
                )
            )

        return resources

    def _model_and_kwargs(self, resource: InventoryResource):
        if resource.kind is ResourceKind.AGENT:
            return Agent, {}
        if resource.kind is ResourceKind.RESOURCE_RELEASE:
            return ResourceRelease, {}
        if resource.kind is ResourceKind.JOB:
            return Job, {}
        if resource.kind is ResourceKind.CODE_REPOSITORY_IMAGE:
            return CodeRepositoryImage, {}
        if resource.kind is ResourceKind.META_TABLE:
            return MetaTable, {}
        raise ValueError(f"Unsupported resource kind {resource.kind}.")

    def exists(self, resource: InventoryResource) -> bool:
        if resource.kind is ResourceKind.META_TABLE:
            table_context = get_runtime_context()
            if resolve_api_endpoint().url != resource.metadata.get("api_endpoint") or str(
                (table_context.data_source or {}).get("uid") or ""
            ) != resource.metadata.get("data_source_uid"):
                raise RuntimeError("MetaTables API or DataSource changed since the teardown plan.")
        model, kwargs = self._model_and_kwargs(resource)
        try:
            instance = model.get(pk=resource.uid, **kwargs)
        except NotFoundError:
            return False
        if resource.kind is ResourceKind.AGENT:
            current_release = str(instance.runtime_release_uid or "")
            if current_release and current_release != resource.metadata["runtime_release_uid"]:
                raise RuntimeError("Agent runtime binding changed since the plan.")
            if not current_release:
                try:
                    ResourceRelease.get(pk=resource.metadata["runtime_release_uid"])
                except NotFoundError:
                    return True
                raise RuntimeError("Agent lost its binding while the planned release still exists.")
        if resource.kind is ResourceKind.META_TABLE:
            if str(instance.data_source_uid or "") != resource.metadata.get(
                "data_source_uid"
            ) or instance.migration_provider_key != resource.metadata.get("migration_provider_key"):
                raise RuntimeError("MetaTable binding or provider ownership changed.")
            expected_relation = (resource.metadata.get("schema"), resource.metadata.get("table_name"))
            if (
                instance.relation != expected_relation
                or instance.namespace != resource.metadata.get("namespace")
                or instance.identifier != resource.metadata.get("identifier")
            ):
                raise RuntimeError("MetaTable identity changed; collect a new inventory.")
            return True
        code_repository_branch_uid = _optional_uid(
            getattr(instance, "code_repository_branch_uid", None)
            or getattr(instance, "related_code_repository_branch_uid", None)
        )
        if (
            code_repository_branch_uid
            and code_repository_branch_uid != resource.code_repository_branch_uid
        ):
            raise RuntimeError(f"Resource {resource.uid} moved to another CodeRepositoryBranch.")
        environment_uid = _optional_uid(getattr(instance, "organization_environment_uid", None))
        if environment_uid and environment_uid != resource.organization_environment_uid:
            raise RuntimeError(
                f"Resource {resource.uid} moved to another Organization Environment."
            )
        return True

    def delete(self, resource: InventoryResource) -> None:
        if not self.exists(resource):
            return
        model, _ = self._model_and_kwargs(resource)
        if resource.kind is ResourceKind.META_TABLE and resource.metadata.get(
            "migration_provider_key"
        ):
            options = {
                "delete_referencing_meta_tables": False,
                "delete_referencing_time_index_meta_tables": False,
                "override_schema_management_protection": True,
            }
            table = MetaTable.get(pk=resource.uid)
            impact = table.get_impact(action="drop_table", **options)
            drops = {node.uid for node in impact.nodes if "drop" in node.effects}
            if (
                not impact.allowed
                or impact.blockers
                or impact.root_uid != resource.uid
                or drops != {resource.uid}
                or any(node.type in {"hidden", "relation"} for node in impact.nodes)
            ):
                raise RuntimeError("Table drop impact is blocked or not confined to the planned UID.")
            MetaTable.delete_with_cascade_by_uid(
                resource.uid, confirm_cascade_delete=True, **options
            )
            return

        # Default deletion deliberately keeps every protection check. The
        # generated plan removes dependencies explicitly before their owners.
        model.destroy_by_uid(resource.uid)
