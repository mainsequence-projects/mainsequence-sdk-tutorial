"""Safely execute and resume an exact teardown plan."""

from __future__ import annotations

import fcntl
import json
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Protocol
from urllib.parse import urlsplit

from .models import (
    ActionResult,
    ActionStatus,
    Inventory,
    InventoryResource,
    InventoryScope,
    ResourceKind,
    TeardownPlan,
    read_json,
    utc_now,
    write_json,
)
from .planner import build_teardown_plan

SUCCESS_STATUSES = frozenset({ActionStatus.DELETED, ActionStatus.ALREADY_ABSENT})


class TeardownAdapter(Protocol):
    def snapshot(self) -> Inventory: ...

    def exists(self, resource: InventoryResource) -> bool: ...

    def delete(self, resource: InventoryResource) -> None: ...


def normalized_origin(value: str) -> str:
    parsed = urlsplit(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Backend confirmation must be an exact HTTP(S) origin.")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise ValueError("Backend confirmation must not contain a path, query, or fragment.")
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"


def sanitized_error(exc: Exception) -> str:
    message = " ".join(str(exc).split())
    message = re.sub(r"(?i)bearer\s+[a-z0-9._~-]+", "Bearer [REDACTED]", message)
    message = re.sub(
        r"(?i)(access[_-]?token|refresh[_-]?token|authorization)=([^\s&]+)",
        r"\1=[REDACTED]",
        message,
    )
    return message[:1200]


def _load_results(path: Path) -> dict[str, ActionResult]:
    if not path.exists():
        return {}
    results: dict[str, ActionResult] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        result = ActionResult.from_dict(json.loads(line))
        results[result.action_id] = result
    return results


def _append_result(path: Path, result: ActionResult) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(result.to_dict(), sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


@contextmanager
def _run_lock(path: Path) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+", encoding="utf-8") as stream:
        try:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError(f"Another integration teardown holds {path}.") from exc
        stream.seek(0)
        stream.truncate()
        stream.write(f"pid={os.getpid()}\n")
        stream.flush()
        try:
            yield
        finally:
            fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def _validate_confirmation(
    plan: TeardownPlan,
    *,
    confirm_code_repository_uid: str,
    confirm_backend_origin: str,
    confirm_plan_hash: str,
    confirm_metatables_api: str | None = None,
    confirm_data_source_uid: str | None = None,
) -> None:
    inventory = plan.inventory
    canonical_plan = build_teardown_plan(inventory, plan.profile)
    if plan.stable_dict() != canonical_plan.stable_dict():
        raise ValueError("Teardown actions do not match the canonical profile and inventory.")
    for action in plan.actions:
        if action.resource.kind is ResourceKind.META_TABLE and (
            confirm_metatables_api != action.resource.metadata.get("api_endpoint")
            or confirm_data_source_uid != action.resource.metadata.get("data_source_uid")
        ):
            raise ValueError(
                "Table teardown requires confirmation of its exact MetaTables API and DataSource UID."
            )
    if confirm_code_repository_uid != inventory.code_repository_uid:
        raise ValueError("Confirmed CodeRepository UID does not match the teardown plan.")
    if normalized_origin(confirm_backend_origin) != normalized_origin(inventory.backend_origin):
        raise ValueError("Confirmed backend origin does not match the teardown plan.")
    if confirm_plan_hash != plan.plan_hash:
        raise ValueError("Confirmed plan hash does not match the teardown plan.")
    if inventory.git_dirty:
        raise RuntimeError("Destructive integration work requires a clean Git worktree.")
    if inventory.repository_branch not in {"main", "development"}:
        raise RuntimeError(
            "Teardown is supported only from the canonical main or development branch."
        )


def _validate_live_state(
    plan: TeardownPlan,
    current: Inventory,
    completed: dict[str, ActionResult],
) -> None:
    original = plan.inventory
    identity_fields = (
        "code_repository_uid",
        "code_repository_name",
        "repository",
        "repository_branch",
        "code_repository_branch_uid",
        "organization_environment_uid",
        "git_commit",
        "backend_origin",
        "scope",
    )
    for field in identity_fields:
        if getattr(current, field) != getattr(original, field):
            raise RuntimeError(f"Live integration identity changed at {field}.")
    if current.git_dirty:
        raise RuntimeError("Destructive integration work requires a clean Git worktree.")
    if current.active_job_run_uids or current.active_deployment_run_uids:
        raise RuntimeError(
            "Teardown cannot start while tutorial JobRuns or DeploymentRuns are active."
        )

    original_uids = {resource.uid for resource in original.resources}
    current_uids = {resource.uid for resource in current.resources}
    new_uids = current_uids - original_uids
    if new_uids:
        raise RuntimeError(
            "Tutorial resources changed after planning; create a new inventory and plan: "
            + ", ".join(sorted(new_uids))
        )

    if not completed and current.inventory_hash != original.inventory_hash:
        raise RuntimeError("Live inventory changed after planning; create a new teardown plan.")

    completed_uids = {
        result.resource_uid for result in completed.values() if result.status in SUCCESS_STATUSES
    }
    reappeared = completed_uids & current_uids
    if reappeared:
        raise RuntimeError(
            "Previously removed tutorial resources reappeared; create a new plan: "
            + ", ".join(sorted(reappeared))
        )

    actions_by_id = {action.action_id: action for action in plan.actions}
    allowed_missing = set(completed_uids)
    for action_id, result in completed.items():
        action = actions_by_id.get(action_id)
        if action is None:
            raise RuntimeError("The action journal contains an action outside this plan.")
        if result.resource_uid != action.resource.uid:
            raise RuntimeError("The action journal resource does not match this plan.")
        if result.status in SUCCESS_STATUSES:
            allowed_missing.update(action.resource.depends_on_uids)
        elif result.status is ActionStatus.FAILED:
            # A transport error may arrive after the backend committed the exact delete.
            allowed_missing.add(result.resource_uid)
    unexpectedly_missing = (original_uids - current_uids) - allowed_missing
    if unexpectedly_missing:
        raise RuntimeError(
            "Tutorial resources disappeared outside the resumable plan: "
            + ", ".join(sorted(unexpectedly_missing))
        )


def _verify_final_state(plan: TeardownPlan, after: Inventory) -> None:
    selected_uids = {action.resource.uid for action in plan.actions}
    after_uids = {resource.uid for resource in after.resources}
    remaining = selected_uids & after_uids
    if remaining:
        raise RuntimeError(
            "Teardown left selected resources present: " + ", ".join(sorted(remaining))
        )

    preserved_uids = {resource.uid for resource in plan.inventory.resources} - selected_uids
    missing_preserved = preserved_uids - after_uids
    if missing_preserved:
        raise RuntimeError(
            "Teardown removed resources outside its selected profile: "
            + ", ".join(sorted(missing_preserved))
        )


def execute_teardown_plan(
    plan: TeardownPlan,
    adapter: TeardownAdapter,
    output_dir: Path,
    *,
    confirm_code_repository_uid: str,
    confirm_backend_origin: str,
    confirm_plan_hash: str,
    confirm_metatables_api: str | None = None,
    confirm_data_source_uid: str | None = None,
) -> Inventory:
    """Execute or resume one exact plan and return the verified post-teardown inventory."""

    _validate_confirmation(
        plan,
        confirm_code_repository_uid=confirm_code_repository_uid,
        confirm_backend_origin=confirm_backend_origin,
        confirm_plan_hash=confirm_plan_hash,
        confirm_metatables_api=confirm_metatables_api,
        confirm_data_source_uid=confirm_data_source_uid,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    plan_path = output_dir / "teardown-plan.json"
    if plan_path.exists():
        persisted = TeardownPlan.from_dict(read_json(plan_path))
        if persisted.plan_hash != plan.plan_hash:
            raise RuntimeError("The run directory belongs to a different teardown plan.")
    else:
        write_json(plan_path, plan.to_dict())

    journal_path = output_dir / "actions.jsonl"
    with _run_lock(output_dir / "run.lock"):
        completed = _load_results(journal_path)
        current = adapter.snapshot()
        _validate_live_state(plan, current, completed)

        for action in plan.actions:
            previous = completed.get(action.action_id)
            if previous is not None and previous.status in SUCCESS_STATUSES:
                continue

            started_at = utc_now()
            try:
                if not adapter.exists(action.resource):
                    status = ActionStatus.ALREADY_ABSENT
                else:
                    adapter.delete(action.resource)
                    if adapter.exists(action.resource):
                        raise RuntimeError(
                            f"Delete returned but {action.resource.uid} is still visible."
                        )
                    status = ActionStatus.DELETED
                result = ActionResult(
                    action_id=action.action_id,
                    resource_uid=action.resource.uid,
                    status=status,
                    started_at=started_at,
                    finished_at=utc_now(),
                )
                _append_result(journal_path, result)
                completed[action.action_id] = result
            except Exception as exc:
                result = ActionResult(
                    action_id=action.action_id,
                    resource_uid=action.resource.uid,
                    status=ActionStatus.FAILED,
                    started_at=started_at,
                    finished_at=utc_now(),
                    error=sanitized_error(exc),
                )
                _append_result(journal_path, result)
                write_json(
                    output_dir / "run.json",
                    {
                        "status": "blocked",
                        "inventory_scope": plan.inventory.scope.value,
                        "plan_hash": plan.plan_hash,
                        "failed_action": result.to_dict(),
                    },
                )
                raise

        after = adapter.snapshot()
        _validate_live_state(plan, after, completed)
        _verify_final_state(plan, after)
        write_json(output_dir / "inventory-after.json", after.to_dict())
        write_json(
            output_dir / "run.json",
            {
                "status": "teardown_complete",
                "profile": plan.profile.value,
                "inventory_scope": after.scope.value,
                "data_inventory_status": (
                    "checked" if after.scope is not InventoryScope.DEPLOYMENTS else "not_checked"
                ),
                "plan_hash": plan.plan_hash,
                "inventory_before_hash": plan.inventory.inventory_hash,
                "inventory_after_hash": after.inventory_hash,
                "action_count": len(plan.actions),
                "finished_at": utc_now(),
            },
        )
        return after
