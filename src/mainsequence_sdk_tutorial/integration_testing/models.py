"""Serializable integration-run identities, inventory, plans, and results."""

from __future__ import annotations

import dataclasses
import datetime
import hashlib
import json
from enum import StrEnum
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 7


class InventoryScope(StrEnum):
    FULL = "full"
    LEGACY_PUBLIC = "legacy-public"
    DEPLOYMENTS = "deployments"


class ResourceKind(StrEnum):
    AGENT = "agent"
    RESOURCE_RELEASE = "resource_release"
    JOB = "job"
    CODE_REPOSITORY_IMAGE = "code_repository_image"
    META_TABLE = "meta_table"


class Component(StrEnum):
    API = "api"
    UNDECLARED_RELEASE = "undeclared_release"
    PIPELINE = "pipeline"
    MIGRATION = "migration"
    ARTIFACT_CHECK = "artifact_check"
    AGENT = "agent"
    IMAGE = "image"
    DATA = "data"


class TeardownProfile(StrEnum):
    HELPER = "helper"
    BRIEFING = "briefing"
    API = "api"
    UNDECLARED_RELEASES = "undeclared-releases"
    PIPELINE = "pipeline"
    AGENT = "agent"
    DEPLOYMENTS = "deployments"
    DATA = "data"
    BRANCH = "branch"
    FULL = "full"


class ActionStatus(StrEnum):
    DELETED = "deleted"
    ALREADY_ABSENT = "already_absent"
    FAILED = "failed"


def utc_now() -> str:
    return datetime.datetime.now(datetime.UTC).isoformat()


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


@dataclasses.dataclass(frozen=True)
class InventoryResource:
    uid: str
    kind: ResourceKind
    component: Component
    name: str
    code_repository_branch_uid: str | None
    organization_environment_uid: str | None
    depends_on_uids: tuple[str, ...] = ()
    metadata: dict[str, Any] = dataclasses.field(default_factory=dict)

    def stable_dict(self) -> dict[str, Any]:
        return {
            "uid": self.uid,
            "kind": self.kind.value,
            "component": self.component.value,
            "name": self.name,
            "code_repository_branch_uid": self.code_repository_branch_uid,
            "organization_environment_uid": self.organization_environment_uid,
            "depends_on_uids": sorted(self.depends_on_uids),
            "metadata": self.metadata,
        }

    def to_dict(self) -> dict[str, Any]:
        return self.stable_dict()

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> InventoryResource:
        return cls(
            uid=str(value["uid"]),
            kind=ResourceKind(value["kind"]),
            component=Component(value["component"]),
            name=str(value["name"]),
            code_repository_branch_uid=value["code_repository_branch_uid"],
            organization_environment_uid=value["organization_environment_uid"],
            depends_on_uids=tuple(str(uid) for uid in value.get("depends_on_uids", [])),
            metadata=dict(value.get("metadata", {})),
        )


@dataclasses.dataclass(frozen=True)
class Inventory:
    code_repository_uid: str
    code_repository_name: str
    repository: str
    repository_branch: str
    code_repository_branch_uid: str
    organization_environment_uid: str
    git_commit: str
    git_dirty: bool
    backend_origin: str
    resources: tuple[InventoryResource, ...]
    scope: InventoryScope = InventoryScope.FULL
    active_job_run_uids: tuple[str, ...] = ()
    active_deployment_run_uids: tuple[str, ...] = ()
    created_at: str = dataclasses.field(default_factory=utc_now)
    schema_version: int = SCHEMA_VERSION

    def stable_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "scope": self.scope.value,
            "code_repository_uid": self.code_repository_uid,
            "code_repository_name": self.code_repository_name,
            "repository": self.repository,
            "repository_branch": self.repository_branch,
            "code_repository_branch_uid": self.code_repository_branch_uid,
            "organization_environment_uid": self.organization_environment_uid,
            "git_commit": self.git_commit,
            "git_dirty": self.git_dirty,
            "backend_origin": self.backend_origin,
            "resources": [
                resource.stable_dict()
                for resource in sorted(self.resources, key=lambda resource: resource.uid)
            ],
            "active_job_run_uids": sorted(self.active_job_run_uids),
            "active_deployment_run_uids": sorted(self.active_deployment_run_uids),
        }

    @property
    def inventory_hash(self) -> str:
        return sha256_json(self.stable_dict())

    def to_dict(self) -> dict[str, Any]:
        return {
            **self.stable_dict(),
            "created_at": self.created_at,
            "inventory_hash": self.inventory_hash,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Inventory:
        inventory = cls(
            code_repository_uid=str(value["code_repository_uid"]),
            code_repository_name=str(value["code_repository_name"]),
            repository=str(value["repository"]),
            repository_branch=str(value["repository_branch"]),
            code_repository_branch_uid=str(value["code_repository_branch_uid"]),
            organization_environment_uid=str(value["organization_environment_uid"]),
            git_commit=str(value["git_commit"]),
            git_dirty=bool(value["git_dirty"]),
            backend_origin=str(value["backend_origin"]),
            resources=tuple(
                InventoryResource.from_dict(resource) for resource in value.get("resources", [])
            ),
            scope=InventoryScope(value.get("scope", "full")),
            active_job_run_uids=tuple(str(uid) for uid in value.get("active_job_run_uids", [])),
            active_deployment_run_uids=tuple(
                str(uid) for uid in value.get("active_deployment_run_uids", [])
            ),
            created_at=str(value.get("created_at") or utc_now()),
            schema_version=int(value.get("schema_version", SCHEMA_VERSION)),
        )
        expected = value.get("inventory_hash")
        if expected and expected != inventory.inventory_hash:
            raise ValueError("Inventory hash does not match its contents.")
        return inventory


@dataclasses.dataclass(frozen=True)
class PlanAction:
    action_id: str
    sequence: int
    resource: InventoryResource

    def to_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "sequence": self.sequence,
            "operation": "delete",
            "resource": self.resource.to_dict(),
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> PlanAction:
        if value.get("operation") != "delete":
            raise ValueError("Only exact-UID delete actions are supported.")
        return cls(
            action_id=str(value["action_id"]),
            sequence=int(value["sequence"]),
            resource=InventoryResource.from_dict(value["resource"]),
        )


@dataclasses.dataclass(frozen=True)
class TeardownPlan:
    profile: TeardownProfile
    inventory: Inventory
    actions: tuple[PlanAction, ...]
    created_at: str = dataclasses.field(default_factory=utc_now)
    schema_version: int = SCHEMA_VERSION

    def stable_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "profile": self.profile.value,
            "inventory_hash": self.inventory.inventory_hash,
            "code_repository_uid": self.inventory.code_repository_uid,
            "repository_branch": self.inventory.repository_branch,
            "actions": [action.to_dict() for action in self.actions],
        }

    @property
    def plan_hash(self) -> str:
        return sha256_json(self.stable_dict())

    def to_dict(self) -> dict[str, Any]:
        return {
            **self.stable_dict(),
            "created_at": self.created_at,
            "plan_hash": self.plan_hash,
            "inventory": self.inventory.to_dict(),
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> TeardownPlan:
        plan = cls(
            profile=TeardownProfile(value["profile"]),
            inventory=Inventory.from_dict(value["inventory"]),
            actions=tuple(PlanAction.from_dict(action) for action in value.get("actions", [])),
            created_at=str(value.get("created_at") or utc_now()),
            schema_version=int(value.get("schema_version", SCHEMA_VERSION)),
        )
        if value.get("inventory_hash") != plan.inventory.inventory_hash:
            raise ValueError("Plan inventory hash does not match the embedded inventory.")
        expected = value.get("plan_hash")
        if expected and expected != plan.plan_hash:
            raise ValueError("Plan hash does not match its contents.")
        return plan


@dataclasses.dataclass(frozen=True)
class ActionResult:
    action_id: str
    resource_uid: str
    status: ActionStatus
    started_at: str
    finished_at: str
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "action_id": self.action_id,
            "resource_uid": self.resource_uid,
            "status": self.status.value,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "error": self.error,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> ActionResult:
        return cls(
            action_id=str(value["action_id"]),
            resource_uid=str(value["resource_uid"]),
            status=ActionStatus(value["status"]),
            started_at=str(value["started_at"]),
            finished_at=str(value["finished_at"]),
            error=value.get("error"),
        )


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f"{path.suffix}.tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))
