from __future__ import annotations

import json
from pathlib import Path

from mainsequence_sdk_tutorial.tutorial_helper_cli import main
from mainsequence_sdk_tutorial.tutorial_lookup import (
    checkpoint_section,
    list_checkpoints,
    load_sections,
    parse_sections,
    search_sections,
)

CODE_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
TUTORIAL_PATH = CODE_REPOSITORY_ROOT / "docs" / "index.md"


def test_parser_keeps_complete_checkpoint_markdown() -> None:
    sections = parse_sections(
        "# Tutorial\n\n## Checkpoint 0 — Start here\n\nFirst.\n\n"
        "## Checkpoint 1 — Continue\n\nSecond.\n"
    )

    assert [item["number"] for item in list_checkpoints(sections)] == [0, 1]
    assert "First." in checkpoint_section(sections, 0).markdown
    assert "Second." not in checkpoint_section(sections, 0).markdown


def test_canonical_tutorial_has_one_contiguous_path_through_agent_checkpoint() -> None:
    _, sections = load_sections(str(TUTORIAL_PATH))

    assert [item["number"] for item in list_checkpoints(sections)] == list(range(12))
    assert checkpoint_section(sections, 10).checkpoint_title == "turn the CodeRepository into your helper"


def test_search_returns_documentation_evidence_without_live_state() -> None:
    _, sections = load_sections(str(TUTORIAL_PATH))

    matches = search_sections(sections, "automatic deployment")

    assert matches
    assert any(match["checkpoint"] in {8, 9} for match in matches)
    assert all("excerpt" in match for match in matches)


def test_cli_emits_machine_readable_checkpoint(capsys) -> None:
    exit_code = main(
        ["--tutorial-path", str(TUTORIAL_PATH), "show", "10", "--json"]
    )

    payload = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert payload["schema_version"] == "1"
    assert payload["source"] == "docs/index.md"
    assert payload["section"]["checkpoint"] == 10
    assert "mainsequence-tutorial-helper" in payload["section"]["markdown"]
