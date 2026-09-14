"""Structured Tau tools for retrieving the canonical tutorial documentation."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict

from tau_agent.messages import TextContent
from tau_agent.tools import (
    AgentTool,
    AgentToolResult,
    ToolCancellationToken,
    ToolUpdateCallback,
)
from tau_agent.types import JSONValue

from mainsequence_sdk_tutorial.tutorial_lookup import (
    SCHEMA_VERSION,
    TutorialLookupError,
    checkpoint_section,
    list_checkpoints,
    load_sections,
    search_sections,
)


def _check_cancelled(signal: ToolCancellationToken | None) -> None:
    if signal is not None and signal.is_cancelled():
        raise RuntimeError("Operation aborted")


def _validate_keys(
    arguments: Mapping[str, JSONValue],
    *,
    allowed: frozenset[str],
    required: frozenset[str] = frozenset(),
) -> None:
    unexpected = sorted(set(arguments) - allowed)
    if unexpected:
        raise TutorialLookupError(f"Unexpected tool argument: {unexpected[0]}")
    missing = sorted(required - set(arguments))
    if missing:
        raise TutorialLookupError(f"Missing required tool argument: {missing[0]}")


def _result(text: str, details: dict[str, JSONValue]) -> AgentToolResult:
    return AgentToolResult(content=[TextContent(text=text)], details=details)


async def list_tutorial_checkpoints(
    tool_call_id: str,
    arguments: Mapping[str, JSONValue],
    signal: ToolCancellationToken | None = None,
    on_update: ToolUpdateCallback | None = None,
) -> AgentToolResult:
    del tool_call_id, on_update
    _check_cancelled(signal)
    _validate_keys(arguments, allowed=frozenset())
    source, sections = load_sections()
    checkpoints = list_checkpoints(sections)
    details: dict[str, JSONValue] = {
        "schema_version": SCHEMA_VERSION,
        "source": source,
        "checkpoints": checkpoints,
    }
    text = "Tutorial checkpoints:\n" + "\n".join(
        f"{item['number']} — {item['title']}" for item in checkpoints
    )
    return _result(text, details)


async def get_tutorial_checkpoint(
    tool_call_id: str,
    arguments: Mapping[str, JSONValue],
    signal: ToolCancellationToken | None = None,
    on_update: ToolUpdateCallback | None = None,
) -> AgentToolResult:
    del tool_call_id, on_update
    _check_cancelled(signal)
    _validate_keys(
        arguments,
        allowed=frozenset({"checkpoint"}),
        required=frozenset({"checkpoint"}),
    )
    checkpoint = arguments["checkpoint"]
    if isinstance(checkpoint, bool) or not isinstance(checkpoint, int) or checkpoint < 0:
        raise TutorialLookupError("checkpoint must be a non-negative integer")
    source, sections = load_sections()
    section = asdict(checkpoint_section(sections, checkpoint))
    details: dict[str, JSONValue] = {
        "schema_version": SCHEMA_VERSION,
        "source": source,
        "section": section,
    }
    return _result(str(section["markdown"]), details)


async def search_tutorial(
    tool_call_id: str,
    arguments: Mapping[str, JSONValue],
    signal: ToolCancellationToken | None = None,
    on_update: ToolUpdateCallback | None = None,
) -> AgentToolResult:
    del tool_call_id, on_update
    _check_cancelled(signal)
    _validate_keys(
        arguments,
        allowed=frozenset({"query", "limit"}),
        required=frozenset({"query"}),
    )
    query = arguments["query"]
    limit = arguments.get("limit", 5)
    if not isinstance(query, str) or not query.strip():
        raise TutorialLookupError("query must contain at least one word")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 10:
        raise TutorialLookupError("limit must be an integer from 1 through 10")
    source, sections = load_sections()
    matches = search_sections(sections, query, limit)
    details: dict[str, JSONValue] = {
        "schema_version": SCHEMA_VERSION,
        "source": source,
        "query": query,
        "matches": matches,
    }
    if matches:
        text = "\n".join(
            f"{item['heading']} (#{item['anchor']})\n{item['excerpt']}" for item in matches
        )
    else:
        text = f'No tutorial sections matched "{query}".'
    return _result(text, details)


def setup(tau) -> None:
    """Register the tutorial's read-only project tools with Tau."""

    tau.register_tool(
        AgentTool(
            name="tutorial_list_checkpoints",
            label="List Tutorial Checkpoints",
            description="List the ordered checkpoints in the canonical beginner tutorial.",
            parameters={"type": "object", "properties": {}, "additionalProperties": False},
            execute_fn=list_tutorial_checkpoints,
            execution_mode="parallel",
        )
    )
    tau.register_tool(
        AgentTool(
            name="tutorial_get_checkpoint",
            label="Get Tutorial Checkpoint",
            description="Retrieve the complete canonical Markdown for one tutorial checkpoint.",
            parameters={
                "type": "object",
                "properties": {
                    "checkpoint": {
                        "type": "integer",
                        "minimum": 0,
                        "description": "The checkpoint number to retrieve.",
                    }
                },
                "required": ["checkpoint"],
                "additionalProperties": False,
            },
            execute_fn=get_tutorial_checkpoint,
            execution_mode="parallel",
        )
    )
    tau.register_tool(
        AgentTool(
            name="tutorial_search",
            label="Search Tutorial",
            description="Search canonical tutorial sections and return ranked, bounded excerpts.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "minLength": 1,
                        "description": "Words or a phrase to find in the tutorial.",
                    },
                    "limit": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 10,
                        "default": 5,
                        "description": "Maximum number of matching sections to return.",
                    },
                },
                "required": ["query"],
                "additionalProperties": False,
            },
            execute_fn=search_tutorial,
            execution_mode="parallel",
        )
    )
