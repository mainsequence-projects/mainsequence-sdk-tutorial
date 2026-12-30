"""Verify the learner's registered checkout and align the four resource labels locally."""

import argparse
import json
from pathlib import Path

import yaml
from mainsequence.client.models_foundry import CodeRepository
from mainsequence.code_repository_context import require_code_repository_branch_context

from mainsequence_sdk_tutorial import contracts

WORKFLOW_PATH = Path(".mainsequence/workflows/tutorial-releases.yaml")
CARD_PATH = Path(".agents/agent_card.json")


def check_repository():
    context = require_code_repository_branch_context("Tutorial setup")
    repository = CodeRepository.get(uid=context.code_repository_uid)
    if repository.code_repository_name != contracts.CODE_REPOSITORY_NAME:
        raise SystemExit(
            f"Registered repository: {repository.code_repository_name!r}. "
            "Check your checkout. For a new copy, set CODE_REPOSITORY_NAME in "
            "src/mainsequence_sdk_tutorial/contracts.py before the first migration."
        )
    return context


def _field(node, key):
    matches = [value for label, value in node.value if label.value == key]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {key} in the tutorial workflow.")
    return matches[0]


def render_workflow(source: str, branch: str) -> str:
    """Replace only name scalars. Keep resource keys, comments and branch settings intact."""
    root = yaml.compose(source, Loader=yaml.SafeLoader)
    items = _field(root, "resources").value
    by_key = {_field(item, "key").value: _field(item, "spec") for item in items}
    if len(by_key) != len(items):
        raise ValueError("Duplicate tutorial workflow resource key.")
    briefing = _field(by_key[contracts.MARKET_BRIEFING_AGENT_KEY], "agent_card")
    labels = [
        (_field(root, "name"), f"{contracts.METATABLE_NAMESPACE}-{branch}"),
        (_field(by_key["tutorial-market-pipeline-job"], "name"), contracts.JOB_NAME),
        (_field(by_key["tutorial-migration-job"], "name"), contracts.MIGRATION_JOB_NAME),
        (
            _field(by_key["tutorial-artifact-check-job"], "name"),
            contracts.ARTIFACT_CHECK_JOB_NAME,
        ),
        (_field(briefing, "name"), contracts.MARKET_BRIEFING_AGENT_NAME),
    ]
    for node, name in sorted(labels, key=lambda pair: pair[0].start_mark.index, reverse=True):
        if not isinstance(node, yaml.ScalarNode):
            raise ValueError("Expected a text name in the tutorial workflow.")
        if node.value != name:
            quoted = json.dumps(name, ensure_ascii=False)
            source = source[: node.start_mark.index] + quoted + source[node.end_mark.index :]
    return source


def configure(root: Path, branch: str, *, write: bool) -> None:
    workflow = root / WORKFLOW_PATH
    card = root / CARD_PATH
    source = workflow.read_text(encoding="utf-8")
    updated = render_workflow(source, branch)
    helper = json.loads(card.read_text(encoding="utf-8"))
    rename_helper = helper["name"] != contracts.CODE_REPOSITORY_AGENT_NAME
    if not write and (source != updated or rename_helper):
        raise SystemExit(
            "Run uv run python -m mainsequence_sdk_tutorial.repository_setup --write "
            "and review git diff."
        )
    if source != updated:
        workflow.write_text(updated, encoding="utf-8")
    if rename_helper:
        helper["name"] = contracts.CODE_REPOSITORY_AGENT_NAME
        card.write_text(json.dumps(helper, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Update the workflow and Helper card.")
    args = parser.parse_args()
    context = check_repository()
    if context.repository_branch not in {"main", "development"}:
        raise SystemExit("Select the tutorial's main or development branch.")
    configure(context.repository_root, context.repository_branch, write=args.write)
    print(f"Repository: {contracts.CODE_REPOSITORY_NAME} ({context.code_repository_uid})")
    print(f"Git: {context.canonical_repository_identity} · {context.repository_branch}")
    print(f"Namespace: {contracts.METATABLE_NAMESPACE}")
    for identifier in (
        contracts.ASSET_TABLE_IDENTIFIER,
        contracts.DAILY_MARKET_BAR_TABLE_IDENTIFIER,
        contracts.DAILY_MARKET_METRIC_TABLE_IDENTIFIER,
        contracts.USER_PROFILE_TABLE_IDENTIFIER,
    ):
        print(f"Table: {identifier}")


if __name__ == "__main__":
    main()
