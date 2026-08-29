"""Load and enforce the vendored Command Center SDK wire contracts."""

from __future__ import annotations

import json
from functools import cache, lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from .contracts import COMMAND_CENTER_DISCOVERY_CONTRACT

CODE_REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
CONTRACT_BUNDLE_ROOT = CODE_REPOSITORY_ROOT / "contracts" / "command-center-sdk" / "contracts"
MANIFEST_PATH = CONTRACT_BUNDLE_ROOT / "manifest.json"


@lru_cache(maxsize=1)
def load_contract_manifest() -> dict[str, Any]:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def contract_manifest_entry(contract: str) -> dict[str, Any]:
    entries = [
        entry
        for entry in load_contract_manifest().get("schemas", [])
        if entry.get("contract") == contract
    ]
    if len(entries) != 1:
        raise ValueError(f"Pinned manifest must contain exactly one {contract!r} entry.")
    return entries[0]


@cache
def contract_validator(contract: str) -> Draft202012Validator:
    entry = contract_manifest_entry(contract)
    schema = json.loads((CONTRACT_BUNDLE_ROOT / entry["file"]).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def validate_contract(payload: dict[str, Any], contract: str) -> None:
    contract_validator(contract).validate(payload)
    if contract == COMMAND_CENTER_DISCOVERY_CONTRACT:
        _validate_discovery_semantics(payload)


def _validate_discovery_semantics(payload: dict[str, Any]) -> None:
    operation_ids = [operation["operationId"] for operation in payload["availableOperations"]]
    if len(operation_ids) != len(set(operation_ids)):
        raise ValueError("Command Center discovery operationId values must be unique.")
    health_operation_id = payload["health"]["operationId"]
    if operation_ids.count(health_operation_id) != 1:
        raise ValueError("Command Center health.operationId must resolve to one operation.")
