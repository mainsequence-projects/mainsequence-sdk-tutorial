"""Command-line entry point for tutorial live-integration inventory and teardown."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from mainsequence_sdk_tutorial.table_connection import configure_tutorial_tables

from .acceptance import acceptance_report
from .models import Inventory, InventoryScope, TeardownPlan, TeardownProfile, read_json, write_json
from .planner import build_teardown_plan
from .runner import execute_teardown_plan
from .sdk_adapter import SDKIntegrationAdapter


def _print(value: dict) -> None:
    print(json.dumps(value, indent=2, sort_keys=True))


def _adapter(
    code_repository_root: str, scope: InventoryScope = InventoryScope.FULL
) -> SDKIntegrationAdapter:
    return SDKIntegrationAdapter(Path(code_repository_root), scope=scope)


def _inventory(args: argparse.Namespace) -> int:
    inventory = _adapter(args.code_repository_root, InventoryScope(args.scope)).snapshot()
    output_dir = Path(args.output_dir)
    path = output_dir / "inventory-before.json"
    write_json(path, inventory.to_dict())
    _print(
        {
            "status": "inventory_complete",
            "path": str(path),
            "inventory_hash": inventory.inventory_hash,
            "code_repository_uid": inventory.code_repository_uid,
            "branch": inventory.repository_branch,
            "code_repository_branch_uid": inventory.code_repository_branch_uid,
            "organization_environment_uid": inventory.organization_environment_uid,
            "resource_count": len(inventory.resources),
            "inventory_scope": inventory.scope.value,
            "data_inventory_status": (
                "checked" if inventory.scope is not InventoryScope.DEPLOYMENTS else "not_checked"
            ),
            "active_job_run_uids": list(inventory.active_job_run_uids),
            "active_deployment_run_uids": list(inventory.active_deployment_run_uids),
            "git_dirty": inventory.git_dirty,
        }
    )
    return 0


def _plan(args: argparse.Namespace) -> int:
    inventory = Inventory.from_dict(read_json(Path(args.inventory)))
    plan = build_teardown_plan(inventory, TeardownProfile(args.profile))
    output_dir = Path(args.output_dir)
    path = output_dir / "teardown-plan.json"
    write_json(path, plan.to_dict())
    _print(
        {
            "status": "plan_complete",
            "path": str(path),
            "profile": plan.profile.value,
            "inventory_scope": inventory.scope.value,
            "code_repository_uid": inventory.code_repository_uid,
            "branch": inventory.repository_branch,
            "backend_origin": inventory.backend_origin,
            "inventory_hash": inventory.inventory_hash,
            "plan_hash": plan.plan_hash,
            "action_count": len(plan.actions),
            "actions": [
                {
                    "sequence": action.sequence,
                    "kind": action.resource.kind.value,
                    "component": action.resource.component.value,
                    "uid": action.resource.uid,
                    "name": action.resource.name,
                }
                for action in plan.actions
            ],
        }
    )
    return 0


def _teardown(args: argparse.Namespace) -> int:
    if not args.apply:
        raise SystemExit("Refusing destructive execution without --apply.")
    plan = TeardownPlan.from_dict(read_json(Path(args.plan)))
    after = execute_teardown_plan(
        plan,
        _adapter(args.code_repository_root, plan.inventory.scope),
        Path(args.output_dir),
        confirm_code_repository_uid=args.confirm_code_repository_uid,
        confirm_backend_origin=args.confirm_backend_origin,
        confirm_plan_hash=args.confirm_plan_hash,
        confirm_metatables_api=args.confirm_metatables_api,
        confirm_data_source_uid=args.confirm_data_source_uid,
    )
    _print(
        {
            "status": "teardown_complete",
            "profile": plan.profile.value,
            "inventory_scope": after.scope.value,
            "data_inventory_status": (
                "checked" if after.scope is not InventoryScope.DEPLOYMENTS else "not_checked"
            ),
            "plan_hash": plan.plan_hash,
            "branch": after.repository_branch,
            "remaining_resource_count": len(after.resources),
            "inventory_after_hash": after.inventory_hash,
            "output_dir": str(Path(args.output_dir)),
        }
    )
    return 0


def _status(args: argparse.Namespace) -> int:
    output_dir = Path(args.output_dir)
    run_path = output_dir / "run.json"
    if not run_path.exists():
        _print({"status": "not_started", "output_dir": str(output_dir)})
        return 0
    _print(read_json(run_path))
    return 0


def _verify(args: argparse.Namespace) -> int:
    """Evaluate a fresh live backend snapshot; saved JSON is never an input."""

    inventory = _adapter(args.code_repository_root).snapshot()
    report = acceptance_report(inventory)
    output_dir = Path(args.output_dir)
    write_json(output_dir / "inventory-live.json", inventory.to_dict())
    write_json(output_dir / "acceptance-live.json", report)
    _print(report)
    return 0 if report["status"] == "passed" else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mainsequence-tutorial-test",
        description=(
            "Inventory and safely tear down tutorial-owned live resources for the current "
            "Git-resolved CodeRepositoryBranch."
        ),
    )
    parser.add_argument(
        "--local", action="store_true", help="Use the tutorial's verified local MetaTables API."
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    inventory = subcommands.add_parser("inventory", help="Capture a read-only live inventory.")
    inventory.add_argument("--code-repository-root", default=".")
    inventory.add_argument(
        "--scope",
        choices=[scope.value for scope in InventoryScope],
        default=InventoryScope.FULL.value,
        help="Use legacy-public only for a data reset of pre-schema PostgreSQL tables.",
    )
    inventory.add_argument("--output-dir", required=True)
    inventory.set_defaults(handler=_inventory)

    plan = subcommands.add_parser("plan", help="Create a deterministic dry-run teardown plan.")
    plan.add_argument("--inventory", required=True)
    plan.add_argument(
        "--profile", required=True, choices=[profile.value for profile in TeardownProfile]
    )
    plan.add_argument("--output-dir", required=True)
    plan.set_defaults(handler=_plan)

    teardown = subcommands.add_parser("teardown", help="Apply one confirmed teardown plan.")
    teardown.add_argument("--code-repository-root", default=".")
    teardown.add_argument("--plan", required=True)
    teardown.add_argument("--output-dir", required=True)
    teardown.add_argument("--confirm-code-repository-uid", required=True)
    teardown.add_argument("--confirm-backend-origin", required=True)
    teardown.add_argument("--confirm-plan-hash", required=True)
    teardown.add_argument("--confirm-metatables-api")
    teardown.add_argument("--confirm-data-source-uid")
    teardown.add_argument("--apply", action="store_true")
    teardown.set_defaults(handler=_teardown)

    status = subcommands.add_parser("status", help="Read a persisted run result.")
    status.add_argument("--output-dir", required=True)
    status.set_defaults(handler=_status)

    verify = subcommands.add_parser(
        "verify",
        help="Contact the backend and evaluate one fresh live branch inventory.",
    )
    verify.add_argument("--code-repository-root", default=".")
    verify.add_argument("--output-dir", required=True)
    verify.set_defaults(handler=_verify)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    configure_tutorial_tables(local=args.local)
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
