from __future__ import annotations

import json
from pathlib import Path

CODE_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
AGENT_CARD_PATH = CODE_REPOSITORY_ROOT / ".agents" / "agent_card.json"


def test_code_repository_agent_card_references_only_owned_skills() -> None:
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
        assert (CODE_REPOSITORY_ROOT / skill["path"]).is_file()

    response_kind = card["capabilities"]["extensions"]
    assert response_kind == [
        {
            "uri": "https://mainsequence.ai/a2a/extensions/response-kind/v1",
            "description": (
                "Select whether message:send returns a completed message or an "
                "asynchronous task."
            ),
            "required": False,
            "params": {
                "supportedResponseKinds": ["message"],
                "defaultResponseKind": "message",
            },
        }
    ]

    runtime_owned_fields = {"supportedInterfaces", "securitySchemes", "security"}
    assert runtime_owned_fields.isdisjoint(card)


def test_agent_card_examples_match_the_current_tutorial() -> None:
    card = json.loads(AGENT_CARD_PATH.read_text(encoding="utf-8"))
    examples = [example for skill in card["skills"] for example in skill["examples"]]
    joined_examples = "\n".join(examples)

    assert card["version"] == "1.0.4"
    assert "two updaters" in joined_examples
    assert "each branch deploy its own FastAPI release" in joined_examples
    assert "Is it currently running?" in joined_examples
    assert "DataNode" not in joined_examples


def test_agent_instructions_skill_cli_and_tutorial_stay_connected() -> None:
    agents = (CODE_REPOSITORY_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    skill = (
        CODE_REPOSITORY_ROOT / ".agents" / "skills" / "tutorial-guidance" / "SKILL.md"
    ).read_text(encoding="utf-8")
    tutorial = (CODE_REPOSITORY_ROOT / "docs" / "index.md").read_text(encoding="utf-8")
    pyproject = (CODE_REPOSITORY_ROOT / "pyproject.toml").read_text(encoding="utf-8")

    for text in (agents, skill, tutorial, pyproject):
        assert "mainsequence-tutorial-helper" in text
    assert "## Checkpoint 10 — turn the CodeRepository into your helper" in tutorial
    assert "kind: code_repository_coding_agent" in tutorial
    assert "key: tutorial-code-repository-agent" in tutorial
    assert "https://main-sequence.app" in tutorial
    assert "repository workflow remains the durable deployment instruction" in tutorial
    assert "code_repository_branch_uid" in skill
    assert "Never choose the first same-named" in skill
    assert "successful DeploymentRun" in skill
    assert 'Do not answer with\n   "likely"' in skill
    assert "observed branch-owned state" in agents
