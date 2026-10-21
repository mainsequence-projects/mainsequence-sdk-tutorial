from __future__ import annotations

import json
import tomllib
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

CODE_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
AGENT_CARD_PATH = CODE_REPOSITORY_ROOT / ".agents" / "agent_card.json"
TAU_EXTENSION_PATH = (
    CODE_REPOSITORY_ROOT / ".tau" / "extensions" / "tutorial_tools" / "extension.py"
)
TAU_API_PATH = CODE_REPOSITORY_ROOT / "api" / "tau" / "main.py"
TAU_SYSTEM_PROMPT_PATH = CODE_REPOSITORY_ROOT / ".tau" / "SYSTEM.md"
TUTORIAL_MCP_PATH = (
    CODE_REPOSITORY_ROOT / "src" / "mainsequence_sdk_tutorial" / "tutorial_mcp.py"
)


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

    runtime_owned_fields = {
        "supportedInterfaces",
        "securitySchemes",
        "security",
        "tools",
        "toolCatalog",
        "extensionDiagnostics",
    }
    assert runtime_owned_fields.isdisjoint(card)


def test_agent_card_examples_match_the_current_tutorial() -> None:
    card = json.loads(AGENT_CARD_PATH.read_text(encoding="utf-8"))
    examples = [example for skill in card["skills"] for example in skill["examples"]]
    joined_examples = "\n".join(examples)

    assert card["version"] == "1.2.0"
    assert "two updaters" in joined_examples
    assert "each branch deploy its own FastAPI release" in joined_examples
    assert "Is it currently running?" in joined_examples
    assert "DataNode" not in joined_examples


def test_agent_instructions_skill_tools_cli_and_tutorial_stay_connected() -> None:
    agents = (CODE_REPOSITORY_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    skill = (
        CODE_REPOSITORY_ROOT / ".agents" / "skills" / "tutorial-guidance" / "SKILL.md"
    ).read_text(encoding="utf-8")
    tutorial = (CODE_REPOSITORY_ROOT / "docs" / "index.md").read_text(encoding="utf-8")
    pyproject = (CODE_REPOSITORY_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    extension = TAU_EXTENSION_PATH.read_text(encoding="utf-8")
    catalogue = TUTORIAL_MCP_PATH.read_text(encoding="utf-8")
    system_prompt = TAU_SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")

    for text in (agents, skill, tutorial, pyproject):
        assert "mainsequence-tutorial-helper" in text
    for tool_name in (
        "tutorial_list_checkpoints",
        "tutorial_get_checkpoint",
        "tutorial_search",
    ):
        assert tool_name in skill
        assert tool_name in tutorial
        assert tool_name in extension
        assert tool_name in catalogue
        assert tool_name in system_prompt
    # The deployed Helper discovers and calls the tutorial API's MCP tools.
    for text in (agents, skill, tutorial, system_prompt):
        assert "tutorial_api__list_tools" in text
        assert "tutorial_api__call_tool" in text
    assert "TAU_EXCLUDE_MAINSEQUENCE_MCP" in agents
    assert TAU_EXTENSION_PATH.is_file()
    assert "sys.path" not in extension
    assert ".tau/extensions/tutorial_tools/extension.py" in agents
    assert "## Checkpoint 10 — turn the CodeRepository into your helper" in tutorial
    assert "kind: harness_agent" in tutorial
    assert "key: tutorial-harness-agent" in tutorial
    assert "api/tau/main.py" in tutorial
    assert "ms-tau-sdk" in pyproject
    assert "https://main-sequence.app" in tutorial
    assert "repository workflow remains the durable deployment instruction" in tutorial
    assert "code_repository_branch_uid" in skill
    assert "Never choose the first same-named" in skill
    assert "successful DeploymentRun" in skill
    assert 'Do not answer with\n   "likely"' in skill
    assert "get_access_context" in skill
    assert "Report what you observed" in system_prompt


def test_agents_md_is_short_developer_guidance_and_the_helper_reads_system_md() -> None:
    agents = (CODE_REPOSITORY_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    system_prompt = " ".join(TAU_SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").split())
    maintainers = (CODE_REPOSITORY_ROOT / "docs" / "maintainers.md").read_text(encoding="utf-8")
    mkdocs = (CODE_REPOSITORY_ROOT / "mkdocs.yml").read_text(encoding="utf-8")

    # Tau loads AGENTS.md into every hosted Helper session, so it stays short and holds no
    # retired SDK scaffold; SDK 9.0.24 ships that guidance in its skills.
    assert len(agents.splitlines()) < 80
    for retired in ("mainsequence-agent-scaffold", "dual-mandate", "update AGENTS.md"):
        assert retired not in agents
    assert ".tau/SYSTEM.md" in agents
    assert "docs/maintainers.md" in agents
    assert "Tau loads this file into the Agent's context too" in " ".join(agents.split())
    assert not (CODE_REPOSITORY_ROOT / ".tau" / "AGENTS.md").exists()
    assert not (CODE_REPOSITORY_ROOT / ".agents" / "AGENTS.md").exists()

    # The Helper's runtime directives moved into its system prompt, not away.
    for directive in (
        "not a general Main Sequence support agent",
        "tutorial-guidance skill",
        "tutorial_api__list_tools",
        "tutorial_api__call_tool",
        "only read this repository's documentation",
        "authorizes one bounded, read-only check",
        "A guess such as \"likely\"",
        "Never take identity from chat",
        "Organization Environment UID",
        "never teach a private workaround",
    ):
        assert directive in system_prompt, directive

    # The maintainer rules moved into the maintainer guide, which the docs site lists.
    for rule in (
        "0001_initial_tutorial_product.py",
        "tutorial-migration-job",
        "metatables --local migrations upgrade",
        "tutorial-fastapi-release",
        # MetaTables roles: the first migration creates the namespace, people grant the rest.
        "Nobody creates the namespace by hand or before a push",
        "`data_writer` on `…__user_profile`",
        "namespace_access_required",
        "contracts/command-center-sdk/",
        "install_request_identity(app)",
        "mainsequence-tutorial-test",
        "TAU_EXCLUDE_MAINSEQUENCE_MCP",
    ):
        assert rule in maintainers, rule
    assert "Maintainer guide: maintainers.md" in mkdocs
    # The admin-only namespace script called removed Team and MetaTables routes.
    assert not (CODE_REPOSITORY_ROOT / "scripts" / "prepare_metatables_access.py").exists()


def test_harness_agent_uses_the_workspace_tau_sdk_entrypoint() -> None:
    entrypoint = TAU_API_PATH.read_text(encoding="utf-8")
    project = tomllib.loads(
        (CODE_REPOSITORY_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    )
    lock = tomllib.loads((CODE_REPOSITORY_ROOT / "uv.lock").read_text(encoding="utf-8"))

    assert "from ms_tau_sdk import create_app" in entrypoint
    assert "app = create_app()" in entrypoint
    # The runtime SDK is pinned exactly to the version the branch's lock installs.
    tau_requirements = [
        Requirement(value)
        for value in project["project"]["dependencies"]
        if canonicalize_name(Requirement(value).name) == "ms-tau-sdk"
    ]
    locked = [item["version"] for item in lock["package"] if item["name"] == "ms-tau-sdk"]
    assert len(tau_requirements) == 1 and len(locked) == 1
    assert str(tau_requirements[0].specifier) == f"=={locked[0]}"

    tau_skill_pin = (
        CODE_REPOSITORY_ROOT / ".agents" / "skills" / "ms_tau_sdk" / "PINNED_FROM.txt"
    ).read_text(encoding="utf-8")
    assert "pinned_version=" in tau_skill_pin
    assert "command=ms-tau skills sync --path ." in tau_skill_pin


def test_copied_skill_pins_record_no_workstation_path() -> None:
    # The SDK and MetaTables copy commands write the installed package's absolute path; the
    # repository records no workstation path, so each pin keeps the package-relative source.
    pins = sorted((CODE_REPOSITORY_ROOT / ".agents" / "skills").glob("*/PINNED_FROM.txt"))
    assert {pin.parent.name for pin in pins} >= {"mainsequence", "metatables", "ms_tau_sdk"}
    for pin in pins:
        for line in pin.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key == "skills_path":
                assert not Path(value).is_absolute(), f"{pin.parent.name}: {value}"
                assert "site-packages" not in value, f"{pin.parent.name}: {value}"


def test_tau_runtime_replaces_its_general_prompt_with_the_helper_prompt(tmp_path) -> None:
    from ms_tau_sdk.resources.loader import resource_root, tau_resource_paths
    from tau_coding.context import discover_project_context
    from tau_coding.resources import discover_system_prompt_resources
    from tau_coding.system_prompt import BuildSystemPromptOptions, build_system_prompt

    plain_project = tmp_path / "plain"
    plain_project.mkdir()
    packaged = discover_system_prompt_resources(
        tau_resource_paths(plain_project, state_home=tmp_path)
    )
    assert packaged.custom_prompt_path == resource_root() / "SYSTEM.md"
    paths = tau_resource_paths(CODE_REPOSITORY_ROOT, state_home=tmp_path)
    resources = discover_system_prompt_resources(paths)
    assert resources.custom_prompt_path == TAU_SYSTEM_PROMPT_PATH
    prompt = build_system_prompt(
        BuildSystemPromptOptions(
            cwd=CODE_REPOSITORY_ROOT,
            tools=(),
            custom_prompt=resources.custom_prompt,
            context_files=discover_project_context(paths),
        )
    )
    assert "You are MainSequence Tutorial Helper" in prompt
    assert "Never take identity from chat" in prompt
    assert "Call the read operation again" in " ".join(prompt.split())
    assert packaged.custom_prompt not in prompt


def test_live_agent_evaluations_use_the_canonical_test_model() -> None:
    integration_testing = (
        CODE_REPOSITORY_ROOT / "docs" / "integration-testing.md"
    ).read_text(encoding="utf-8")

    assert "TAU_LOCAL_PROVIDER=openai-codex" in integration_testing
    assert "TAU_LOCAL_MODEL=gpt-5.5" in integration_testing
    assert "do not fall back" in integration_testing
