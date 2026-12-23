"""Agent-source/resource checks; hosted catalogues and A2A still require live evidence."""

import json
from pathlib import Path

import pytest
import yaml
from ms_tau_sdk.errors import ConfigurationError
from ms_tau_sdk.resources.selection import parse_runtime_resources, resolve_runtime_resources

from mainsequence_sdk_tutorial.contracts import (
    CODE_REPOSITORY_AGENT_NAME,
    MARKET_BRIEFING_AGENT_NAME,
)

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".mainsequence/workflows/tutorial-releases.yaml"


def agents():
    return {item["key"]: item for item in yaml.safe_load(WORKFLOW.read_text())["resources"]
            if item["kind"] == "harness_agent"}


def test_each_role_has_its_own_truthful_card_and_runtime_skill():
    roles = agents()
    assert set(roles) == {"tutorial-harness-agent", "tutorial-market-briefing-agent"}
    default = json.loads((ROOT / ".agents/agent_card.json").read_text())
    assert default["name"] == CODE_REPOSITORY_AGENT_NAME
    for item in roles.values():
        card = item["spec"].get("agent_card", default)
        assert card["name"] and card["description"]
        assert card["skills"]
        for skill in card["skills"]:
            assert skill["path"].startswith(".tau/skills/")
            assert (ROOT / skill["path"]).is_file()
        assert not {"tools", "toolCatalog", "supportedInterfaces", "securitySchemes"} & card.keys()
        profile = card["capabilities"]["extensions"][0]["params"]
        assert profile["supportedResponseKinds"] == ["message"]
    assert roles["tutorial-market-briefing-agent"]["spec"]["agent_card"]["name"] == (
        MARKET_BRIEFING_AGENT_NAME
    )


@pytest.mark.parametrize("key,skill,extension", [
    ("tutorial-harness-agent", "tutorial-guidance", "tutorial_tools"),
    ("tutorial-market-briefing-agent", "market-briefing", "personal_briefing"),
])
def test_installed_tau_resolves_the_exact_role_resources(key, skill, extension):
    spec = agents()[key]["spec"]
    selection = parse_runtime_resources(spec["runtime_resources"])
    resolved = resolve_runtime_resources(selection, cwd=ROOT)
    assert resolved.skill_names == frozenset({skill})
    assert resolved.extension_paths == (ROOT / ".tau/extensions" / extension,)
    assert resolved.custom_system_prompt == (ROOT / selection.system_prompt).read_text()
    assert spec["source_path"] == "api/tau/main.py"
    assert "from ms_tau_sdk import create_app" in (ROOT / spec["source_path"]).read_text()
    assert spec["mcp_applications"] == [{"resource": "tutorial_api"}]
    assert {item["name"]: item["value"] for item in spec["env_vars"]} == {
        "TAU_EXCLUDE_BASE_TOOLS": "true", "TAU_EXCLUDE_MAINSEQUENCE_MCP": "true"
    }


def test_only_briefing_acts_for_requester_and_neither_workload_gets_a_personal_secret():
    for key, item in agents().items():
        assert item["acts_for_requester"] is (key == "tutorial-market-briefing-agent")
        assert "secrets" not in item["access"]
        assert item["spec"]["llm_provider"] == "openai-codex"
        assert item["spec"]["llm_model"] == "gpt-5.6-luna"
        assert item["spec"]["llm_thinking"] == "medium"


def test_bad_selection_fails_before_model_execution():
    with pytest.raises(ConfigurationError):
        parse_runtime_resources({"extensions": ["../personal_briefing"]})
    selected = parse_runtime_resources({
        "system_prompt": ".tau/system_prompts/missing.md", "skills": [], "extensions": []
    })
    with pytest.raises(ConfigurationError):
        resolve_runtime_resources(selected, cwd=ROOT)


def test_runtime_guidance_is_not_a_development_resource():
    assert not (ROOT / ".agents/skills/tutorial-guidance/SKILL.md").exists()
    assert (ROOT / ".tau/AGENTS.md").is_file()
    assert (ROOT / ".tau/skills/tutorial-guidance/SKILL.md").is_file()
    assert (ROOT / ".tau/skills/market-briefing/SKILL.md").is_file()
    assert len((ROOT / "AGENTS.md").read_text().splitlines()) < 80
