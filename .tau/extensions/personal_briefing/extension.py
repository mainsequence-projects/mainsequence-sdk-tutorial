"""Narrow tools that use the current person's news account without exposing its key."""

import json

from tau_agent.messages import TextContent
from tau_agent.tools import AgentTool, AgentToolResult

from mainsequence_sdk_tutorial.personal_news import personal_news


async def _execute(arguments, signal, *, fetch):
    if arguments:
        result = {"status": "invalid_arguments", "message": "This tool accepts no arguments."}
    else:
        result = await personal_news(fetch=fetch, signal=signal)
    return AgentToolResult(content=[TextContent(text=json.dumps(result))], details=result)


async def connection(tool_call_id, arguments, signal=None, on_update=None):
    return await _execute(arguments, signal, fetch=False)


async def headlines(tool_call_id, arguments, signal=None, on_update=None):
    return await _execute(arguments, signal, fetch=True)


def setup(tau):
    for name, label, description, execute in (
        (
            "tutorial_news_connection",
            "Check My News Connection",
            "Check for the requester's news Secret in Command Center. Metadata only; never accepts or returns a key.",
            connection,
        ),
        (
            "tutorial_personal_news",
            "Read My News",
            "Read up to five general market headlines using the requesting person's saved Finnhub key. Never accepts identity, credentials or arbitrary URLs.",
            headlines,
        ),
    ):
        tau.register_tool(
            AgentTool(
                name=name,
                label=label,
                description=description,
                parameters={"type": "object", "properties": {}, "additionalProperties": False},
                execute_fn=execute,
            )
        )
