from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
AGENT_CARD_PATH = PROJECT_ROOT / ".agents" / "agent_card.json"


def test_project_agent_card_references_only_project_owned_skills() -> None:
    card = json.loads(AGENT_CARD_PATH.read_text(encoding="utf-8"))

    assert card["name"] == "MainSequence Tutorial Helper"
    assert card["description"]
    assert card["version"]
    assert card["skills"]
    skill_ids = [skill["id"] for skill in card["skills"]]
    assert len(skill_ids) == len(set(skill_ids))
    for skill in card["skills"]:
        assert skill["name"]
        assert skill["description"]
        assert skill["tags"]
        assert skill["examples"]
        assert ".agents/skills/mainsequence/" not in skill["path"]
        assert (PROJECT_ROOT / skill["path"]).is_file()

    runtime_owned_fields = {
        "supportedInterfaces",
        "securitySchemes",
        "security",
        "capabilities",
    }
    assert runtime_owned_fields.isdisjoint(card)


def test_agent_card_examples_match_the_current_tutorial() -> None:
    card = json.loads(AGENT_CARD_PATH.read_text(encoding="utf-8"))
    examples = [example for skill in card["skills"] for example in skill["examples"]]
    joined_examples = "\n".join(examples)

    assert card["version"] == "1.0.1"
    assert "two updaters" in joined_examples
    assert "development deploys only its API" in joined_examples
    assert "DataNode" not in joined_examples
    assert "dashboard stays manual" not in joined_examples


def test_agent_instructions_skill_cli_and_tutorial_stay_connected() -> None:
    agents = (PROJECT_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    skill = (
        PROJECT_ROOT / ".agents" / "skills" / "tutorial-guidance" / "SKILL.md"
    ).read_text(encoding="utf-8")
    tutorial = (PROJECT_ROOT / "docs" / "index.md").read_text(encoding="utf-8")
    pyproject = (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")

    for text in (agents, skill, tutorial, pyproject):
        assert "mainsequence-tutorial-helper" in text
    assert "## Checkpoint 11 — turn the Project into your helper" in tutorial
    assert "kind: project_coding_agent" in tutorial
    assert "https://main-sequence.app" in tutorial
    assert "repository workflow remains the durable deployment instruction" in tutorial
    assert "project_branch_uid" in skill
    assert "Never choose the first same-named" in skill
    assert "successful DeploymentRun" in skill
