"""Read-only MCP application over the tutorial's documentation and published market product.

The Tutorial Helper reaches these tools as its `tutorial_api` application: Tau gives the model
`tutorial_api__list_tools` and `tutorial_api__call_tool`. The tools call the same lookup service
as the documentation CLI and the same market readers as the HTTP routes. `install_mcp` serves
them inside request identity, so only an authenticated POST from an allowed Origin reaches them.
"""

from __future__ import annotations

import datetime
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any, Literal

import anyio.to_thread
from mainsequence.client import User
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import Tool, ToolAnnotations
from metatables import ApiReadinessTimeout, TransferDeadlineError
from pydantic import Field, ValidationError

from .authorization import access
from .command_center_api import latest_market_tabular_frame
from .consumers import read_daily_market_bar_frame, read_daily_market_metric_frame
from .deployment_context import deployment_context
from .tutorial_lookup import (
    SCHEMA_VERSION,
    TutorialLookupError,
    TutorialSection,
    checkpoint_section,
    list_checkpoints,
    load_sections,
    search_sections,
)

# The deployed API may start outside the checkout root. The project's editable install keeps
# this module inside the checkout, so read that checkout's tutorial when it is there.
CHECKOUT_TUTORIAL_PATH = Path(__file__).resolve().parents[2] / "docs" / "index.md"
READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)
# Main Sequence routes the release host, and install_mcp enforces authenticated POSTs and the
# release's Origins. The SDK's localhost-only DNS-rebinding guard would reject that host.
MCP_TRANSPORT_SECURITY = TransportSecuritySettings(enable_dns_rebinding_protection=False)


class TutorialMCP(MCPServer):
    """An MCPServer with strict tool inputs whose errors never quote the submitted values."""

    async def list_tools(self) -> list[Tool]:
        # Each tool accepts only its declared fields, as the earlier Tau tools did.
        return [
            tool.model_copy(
                update={"input_schema": {**tool.input_schema, "additionalProperties": False}}
            )
            for tool in await super().list_tools()
        ]

    async def call_tool(
        self, name: str, arguments: dict[str, Any], context: Any = None
    ) -> Any:
        declared = {tool.name: tool for tool in await self.list_tools()}.get(name)
        if declared is not None:
            allowed = set(declared.input_schema.get("properties", {}))
            unexpected = sorted(set(arguments or {}) - allowed)
            if unexpected:
                raise ToolError(
                    f"Unexpected arguments for {name}: {', '.join(unexpected)}. "
                    "Follow its input schema."
                )
        try:
            return await super().call_tool(name, arguments, context)
        except ToolError as error:
            # Argument validation fails as a plain ToolError whose cause is the pydantic error,
            # which quotes the rejected value. A crash is an UnexpectedToolError and says nothing.
            if isinstance(error, UnexpectedToolError) or not isinstance(
                error.__cause__, ValidationError
            ):
                raise
            fields = sorted(
                {
                    ".".join(str(part) for part in item["loc"]) or "arguments"
                    for item in error.__cause__.errors(include_input=False, include_url=False)
                }
            )
            raise ToolError(
                f"Invalid arguments for {name}: {', '.join(fields)}. Follow its input schema."
            ) from None


def _load_tutorial() -> tuple[str, list[TutorialSection]]:
    explicit = str(CHECKOUT_TUTORIAL_PATH) if CHECKOUT_TUTORIAL_PATH.is_file() else None
    return load_sections(explicit)


async def _tutorial() -> tuple[str, list[TutorialSection]]:
    User.get_logged_user()
    try:
        # Synchronous services run in a worker thread; the request identity goes with them.
        return await anyio.to_thread.run_sync(_load_tutorial)
    except TutorialLookupError:
        raise ToolError("The tutorial documentation is unavailable in this deployment.") from None


def _market_snapshot(symbol: str) -> dict[str, Any]:
    permissions = access()
    if not permissions.available:
        raise ToolError("Team membership could not be verified.")
    if "market.read" not in permissions.permissions:
        raise ToolError("Market Viewer membership required.")
    start = datetime.datetime.now(datetime.UTC) - datetime.timedelta(days=120)
    try:
        bars = read_daily_market_bar_frame(start_date=start, symbols=[symbol])
        metrics = read_daily_market_metric_frame(start_date=start, symbols=[symbol])
        rows = latest_market_tabular_frame(bars, metrics)["rows"]
    except (ApiReadinessTimeout, TransferDeadlineError) as error:
        return {
            "status": "unavailable",
            "symbol": symbol,
            "code": error.code if isinstance(error, ApiReadinessTimeout) else "read_timeout",
            "message": "The data service did not finish this read. No Job was started.",
        }
    except Exception:
        return {
            "status": "unavailable",
            "symbol": symbol,
            "message": "Published data could not be read. Check the tutorial data pipeline; no Job was started.",
        }
    if not rows:
        return {
            "status": "no_data",
            "symbol": symbol,
            "message": "No matching observations in the last 120 days. Use the tutorial's data-refresh action before requesting a briefing.",
        }
    row = rows[0]
    age = datetime.datetime.now(datetime.UTC).timestamp() - row["timestamp"] / 1000
    return {
        "status": "stale" if age > 86400 else "ready",
        "symbol": symbol,
        "measurement": row,
        "stale_after_seconds": 86400,
        "message": "Published observations, not a live quote or a forecast. Non-trading days can make the last daily observation older than one day.",
    }


def create_tutorial_mcp() -> TutorialMCP:
    """Build the catalogue; serve it with ``streamable_http_app(stateless_http=True, ...)``."""
    mcp = TutorialMCP("MainSequence tutorial")

    @mcp.tool(annotations=READ_ONLY)
    async def tutorial_list_checkpoints() -> dict:
        """List the ordered checkpoints in the canonical beginner tutorial."""
        source, sections = await _tutorial()
        return {
            "schema_version": SCHEMA_VERSION,
            "source": source,
            "checkpoints": list_checkpoints(sections),
        }

    @mcp.tool(annotations=READ_ONLY)
    async def tutorial_get_checkpoint(
        checkpoint: Annotated[
            int, Field(ge=0, strict=True, description="The checkpoint number to retrieve.")
        ],
    ) -> dict:
        """Retrieve the complete canonical Markdown for one tutorial checkpoint."""
        source, sections = await _tutorial()
        try:
            section = checkpoint_section(sections, checkpoint)
        except TutorialLookupError:
            raise ToolError(
                "No tutorial checkpoint has that number. List the checkpoints first."
            ) from None
        return {"schema_version": SCHEMA_VERSION, "source": source, "section": asdict(section)}

    @mcp.tool(annotations=READ_ONLY)
    async def tutorial_search(
        query: Annotated[
            str, Field(min_length=1, description="Words or a phrase to find in the tutorial.")
        ],
        limit: Annotated[
            int,
            Field(
                ge=1,
                le=10,
                strict=True,
                description="Maximum number of matching sections to return.",
            ),
        ] = 5,
    ) -> dict:
        """Search canonical tutorial sections and return ranked, bounded excerpts."""
        source, sections = await _tutorial()
        try:
            matches = search_sections(sections, query, limit)
        except TutorialLookupError:
            raise ToolError("The search query must contain at least one word.") from None
        return {
            "schema_version": SCHEMA_VERSION,
            "source": source,
            "query": query,
            "matches": matches,
        }

    @mcp.tool(annotations=READ_ONLY)
    async def get_access_context() -> dict:
        """Show the verified caller, optional requesting person, and this API's branch."""
        caller = User.get_logged_user()
        requester = User.get_requester()
        deployment = await anyio.to_thread.run_sync(deployment_context)
        return {
            "caller_uid": str(caller.uid),
            "requester_uid": str(requester.uid) if requester else None,
            "deployment": deployment,
            "authorization": (await anyio.to_thread.run_sync(access)).model_dump(),
            "explanation": "Team permissions apply to the verified requester when present, otherwise the caller. Their permissions are never combined.",
        }

    @mcp.tool(annotations=READ_ONLY)
    async def get_market_snapshot(symbol: Literal["SPY", "QQQ", "IWM"] = "SPY") -> dict:
        """Read a latest published ETF measurement; this tool never starts a Job."""
        User.get_logged_user()
        return await anyio.to_thread.run_sync(_market_snapshot, symbol)

    return mcp
