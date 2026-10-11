from __future__ import annotations

import asyncio
import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from mainsequence_sdk_tutorial.tutorial_lookup import (
    TutorialLookupError,
    checkpoint_section,
    load_sections,
)

CODE_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
EXTENSION_PATH = (
    CODE_REPOSITORY_ROOT / ".tau" / "extensions" / "tutorial_tools" / "extension.py"
)


@dataclass
class _TextContent:
    text: str


@dataclass
class _AgentToolResult:
    content: list[_TextContent]
    details: Any = None

    @property
    def text(self) -> str:
        return "".join(item.text for item in self.content)


class _AgentTool:
    def __init__(self, **values: Any) -> None:
        self.__dict__.update(values)

    async def execute(self, tool_call_id: str, arguments: dict[str, Any]) -> _AgentToolResult:
        return await self.execute_fn(tool_call_id, arguments)


class _TauRegistry:
    def __init__(self) -> None:
        self.tools: list[_AgentTool] = []

    def register_tool(self, tool: _AgentTool) -> None:
        self.tools.append(tool)


def _load_extension(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    messages = ModuleType("tau_agent.messages")
    messages.TextContent = _TextContent
    tools = ModuleType("tau_agent.tools")
    tools.AgentTool = _AgentTool
    tools.AgentToolResult = _AgentToolResult
    tools.ToolCancellationToken = object
    tools.ToolUpdateCallback = object
    types = ModuleType("tau_agent.types")
    types.JSONValue = Any
    package = ModuleType("tau_agent")

    monkeypatch.setitem(sys.modules, "tau_agent", package)
    monkeypatch.setitem(sys.modules, "tau_agent.messages", messages)
    monkeypatch.setitem(sys.modules, "tau_agent.tools", tools)
    monkeypatch.setitem(sys.modules, "tau_agent.types", types)

    spec = importlib.util.spec_from_file_location("tutorial_tools_extension", EXTENSION_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HOSTED_HARNESS_ENVIRONMENT = {
    "APP_NAME": "00000000-0000-4000-8000-000000000888",
    "MAINSEQUENCE_CALLER_AUTH_MODE": "assertion",
    "MAINSEQUENCE_A2A_MESSAGE_LIMIT_SECONDS": "90",
    "TAU_EXCLUDE_BASE_TOOLS": "true",
    "TAU_EXCLUDE_MAINSEQUENCE_MCP": "true",
}


def _local_tau(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        *HOSTED_HARNESS_ENVIRONMENT,
        "FASTAPI_PUBLIC_BASE_URL",
        "MAINSEQUENCE_CALLER_ASSERTION_ISSUER",
        "MAINSEQUENCE_CALLER_ASSERTION_JWKS_URL",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("TAU_LOCAL_MODE", "true")


@pytest.mark.parametrize("local_mode", [None, "false", "0"])
def test_hosted_helper_registers_no_extension_tools(
    monkeypatch: pytest.MonkeyPatch,
    local_mode: str | None,
) -> None:
    for name, value in HOSTED_HARNESS_ENVIRONMENT.items():
        monkeypatch.setenv(name, value)
    if local_mode is None:
        monkeypatch.delenv("TAU_LOCAL_MODE", raising=False)
    else:
        monkeypatch.setenv("TAU_LOCAL_MODE", local_mode)
    module = _load_extension(monkeypatch)
    registry = _TauRegistry()

    module.setup(registry)

    # The deployed Helper gets these operations from the tutorial_api MCP application.
    assert registry.tools == []


def test_local_tools_refuse_a_hosted_runtime(monkeypatch: pytest.MonkeyPatch) -> None:
    _local_tau(monkeypatch)
    monkeypatch.setenv("APP_NAME", HOSTED_HARNESS_ENVIRONMENT["APP_NAME"])
    module = _load_extension(monkeypatch)

    with pytest.raises(ValueError, match="hosted runtime"):
        module.setup(_TauRegistry())


def test_extension_registers_three_strict_read_only_tools(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _local_tau(monkeypatch)
    module = _load_extension(monkeypatch)
    registry = _TauRegistry()

    module.setup(registry)

    assert [tool.name for tool in registry.tools] == [
        "tutorial_list_checkpoints",
        "tutorial_get_checkpoint",
        "tutorial_search",
    ]
    assert all(tool.parameters["additionalProperties"] is False for tool in registry.tools)
    assert all(tool.execution_mode == "parallel" for tool in registry.tools)
    source = EXTENSION_PATH.read_text(encoding="utf-8")
    assert "sys.path" not in source
    assert "mainsequence_sdk_tutorial.tutorial_lookup" in source


def test_extension_tools_return_the_same_canonical_structured_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(CODE_REPOSITORY_ROOT)
    _local_tau(monkeypatch)
    module = _load_extension(monkeypatch)
    registry = _TauRegistry()
    module.setup(registry)
    tools = {tool.name: tool for tool in registry.tools}

    checkpoints = asyncio.run(tools["tutorial_list_checkpoints"].execute("call-1", {}))
    checkpoint = asyncio.run(
        tools["tutorial_get_checkpoint"].execute("call-2", {"checkpoint": 10})
    )
    search = asyncio.run(
        tools["tutorial_search"].execute(
            "call-3", {"query": "automatic deployment", "limit": 3}
        )
    )

    assert checkpoints.details["schema_version"] == "1"
    assert [item["number"] for item in checkpoints.details["checkpoints"]] == list(range(11))
    assert checkpoint.details["source"] == "docs/index.md"
    assert checkpoint.details["section"]["checkpoint"] == 10
    _, sections = load_sections(str(CODE_REPOSITORY_ROOT / "docs" / "index.md"))
    assert checkpoint.text == checkpoint_section(sections, 10).markdown
    assert search.details["matches"]
    assert len(search.details["matches"]) <= 3


def test_extension_rejects_unexpected_or_invalid_arguments(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(CODE_REPOSITORY_ROOT)
    module = _load_extension(monkeypatch)

    with pytest.raises(TutorialLookupError, match="Unexpected tool argument"):
        asyncio.run(module.list_tutorial_checkpoints("call-1", {"path": "other.md"}))
    with pytest.raises(TutorialLookupError, match="non-negative integer"):
        asyncio.run(module.get_tutorial_checkpoint("call-2", {"checkpoint": -1}))
    with pytest.raises(TutorialLookupError, match="at least one word"):
        asyncio.run(module.search_tutorial("call-3", {"query": "   "}))
