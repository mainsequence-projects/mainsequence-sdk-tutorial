"""Observe one deployed tutorial market JobRun through its FastAPI WebSocket."""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from mainsequence.client.client import MainSequenceClient
from mainsequence.client.models_helpers import ResourceRelease
from mainsequence.code_repository_context import get_code_repository_context
from websockets.sync.client import connect

from .contracts import PLATFORM_WEBSOCKET_BRIDGE_SUBPROTOCOL
from .market_refresh import RefreshStreamEvent, RefreshStreamEventType

TERMINAL_STREAM_EVENTS = frozenset(
    {
        RefreshStreamEventType.FINISHED,
        RefreshStreamEventType.ERROR,
        RefreshStreamEventType.WATCH_WINDOW_ELAPSED,
    }
)


class RefreshStreamVerificationError(RuntimeError):
    """Raised when the live ticket or application event contract is invalid."""


def _canonical_uid(value: str, label: str) -> str:
    try:
        return str(UUID(str(value).strip()))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be a canonical UUID.") from exc


def _normalized_origin(value: str) -> str:
    parsed = urlsplit(str(value).strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("origin must be an exact HTTP(S) origin.")
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise ValueError("origin must not contain a path, query string, or fragment.")
    return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"


def _ticket_value(payload: dict[str, Any], key: str) -> str:
    value = str(payload.get(key) or "").strip()
    if not value:
        raise RefreshStreamVerificationError(
            f"The platform WebSocket ticket response is missing {key}."
        )
    return value


def observe_market_refresh(
    *,
    job_run_uid: str,
    origin: str,
    resource_release_uid: str,
    expected_repository_branch: str,
    timeout_seconds: float = 300.0,
    client: MainSequenceClient | None = None,
    connector: Callable[..., Any] | None = None,
) -> list[dict[str, Any]]:
    """Request a one-time ticket and verify one live WebSocket event sequence."""

    canonical_run_uid = _canonical_uid(job_run_uid, "job_run_uid")
    canonical_release_uid = _canonical_uid(resource_release_uid, "resource_release_uid")
    normalized_origin = _normalized_origin(origin)
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive.")

    path = f"/ws/market-refresh/{canonical_run_uid}"
    ticket_client = client or MainSequenceClient.default()
    ticket = ticket_client.request(
        "POST",
        f"resource-releases/{canonical_release_uid}/websocket-ticket/",
        json={"origin": normalized_origin, "path": path},
    )
    if not isinstance(ticket, dict):
        raise RefreshStreamVerificationError(
            "The platform WebSocket ticket response is not a JSON object."
        )

    websocket_url = _ticket_value(ticket, "websocket_url")
    subprotocol = _ticket_value(ticket, "subprotocol")
    if not websocket_url.startswith(("ws://", "wss://")):
        raise RefreshStreamVerificationError(
            "The platform returned an invalid WebSocket URL."
        )
    if not subprotocol.startswith("mainsequence.ws-ticket."):
        raise RefreshStreamVerificationError(
            "The platform returned an invalid WebSocket ticket transport."
        )
    if str(ticket.get("resource_release_uid") or "") != canonical_release_uid:
        raise RefreshStreamVerificationError(
            "The platform ticket targets a different FastAPI release."
        )
    if str(ticket.get("origin") or "") != normalized_origin:
        raise RefreshStreamVerificationError("The platform ticket returned a different Origin.")
    if str(ticket.get("path") or "") != path:
        raise RefreshStreamVerificationError("The platform ticket returned a different path.")

    open_connection = connector or connect
    events: list[dict[str, Any]] = []
    with open_connection(
        websocket_url,
        origin=normalized_origin,
        subprotocols=[subprotocol, PLATFORM_WEBSOCKET_BRIDGE_SUBPROTOCOL],
        compression=None,
        open_timeout=min(timeout_seconds, 30.0),
        close_timeout=10.0,
    ) as websocket:
        challenge = json.loads(websocket.recv(timeout=timeout_seconds))
        if challenge.get("event") != "watch.challenge":
            raise RefreshStreamVerificationError("Missing watch challenge.")
        nonce = _canonical_uid(challenge.get("nonce"), "nonce")
        release = ResourceRelease.get_by_uid(canonical_release_uid)
        answer = release.request(
            "POST", f"/market/refresh/{canonical_run_uid}/watch/{nonce}", timeout=30
        )
        if answer.status_code != 200:
            raise RefreshStreamVerificationError("JobRun observation was not authorized.")
        websocket.send(json.dumps({"proof": answer.json()["proof"]}))
        while True:
            event = RefreshStreamEvent.model_validate_json(
                websocket.recv(timeout=timeout_seconds)
            )
            if event.job_run.uid != canonical_run_uid:
                raise RefreshStreamVerificationError(
                    "The WebSocket returned a different JobRun UID."
                )
            if event.repository_branch != expected_repository_branch:
                raise RefreshStreamVerificationError(
                    "The WebSocket returned a different repository branch."
                )
            events.append(event.model_dump(mode="json"))
            if event.event in TERMINAL_STREAM_EVENTS:
                break

    if not events or events[0]["event"] != RefreshStreamEventType.CONNECTED.value:
        raise RefreshStreamVerificationError(
            "The WebSocket did not begin with connection.ready."
        )
    return events


def _resolve_branch_and_release(code_repository_root: Path) -> tuple[str, str]:
    context = get_code_repository_context(code_repository_dir=code_repository_root.resolve())
    if context.status != "resolved":
        raise RefreshStreamVerificationError(
            f"CodeRepository context is not resolved: {context.detail}"
        )
    if not context.code_repository_branch_uid or not context.repository_branch:
        raise RefreshStreamVerificationError(
            "The resolved CodeRepository context has no branch identity."
        )

    releases = ResourceRelease.filter(
        code_repository_branch_uid=str(context.code_repository_branch_uid),
        release_kind="fastapi",
    )
    if len(releases) != 1 or not releases[0].uid:
        raise RefreshStreamVerificationError(
            "The current tutorial branch must own exactly one FastAPI release."
        )
    return str(context.repository_branch), str(releases[0].uid)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mainsequence-tutorial-watch-refresh",
        description=(
            "Use an authenticated platform ticket to watch one deployed tutorial market JobRun."
        ),
    )
    parser.add_argument("job_run_uid", help="Public UID returned by POST /market/refresh.")
    parser.add_argument(
        "--origin",
        required=True,
        help="Exact allowed browser origin used for both ticket issuance and the upgrade.",
    )
    parser.add_argument("--code-repository-root", default=".")
    parser.add_argument("--timeout-seconds", type=float, default=300.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    branch, release_uid = _resolve_branch_and_release(Path(args.code_repository_root))
    events = observe_market_refresh(
        job_run_uid=args.job_run_uid,
        origin=args.origin,
        resource_release_uid=release_uid,
        expected_repository_branch=branch,
        timeout_seconds=args.timeout_seconds,
    )
    print(
        json.dumps(
            {
                "status": "websocket_cycle_complete",
                "repository_branch": branch,
                "resource_release_uid": release_uid,
                "events": events,
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
