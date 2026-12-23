from __future__ import annotations

import asyncio
import json
import os
import threading
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

FIXTURE_PATH = (
    Path(__file__).parent
    / "fixtures"
    / "yahoo_spy_qqq_iwm_2026-06-15_2026-07-17.csv"
)

# Importing api.tutorial_api.main installs request identity on its app, and the installer reads
# these deployment markers to choose hosted or local mode. Keep the test process local; tests
# that need a hosted app build one explicitly with these variables set.
HOSTED_DEPLOYMENT_VARIABLES = (
    "APP_NAME",
    "FASTAPI_PUBLIC_BASE_URL",
    "MAINSEQUENCE_CALLER_AUTH_MODE",
    "MAINSEQUENCE_CALLER_ASSERTION_ISSUER",
    "MAINSEQUENCE_CALLER_ASSERTION_JWKS_URL",
    "FASTAPI_PUBLIC_INGRESS",
)
for _name in HOSTED_DEPLOYMENT_VARIABLES:
    os.environ.pop(_name, None)


@pytest.fixture
def operator(monkeypatch):
    from mainsequence.client import RequestUserIdentity

    monkeypatch.setenv("TUTORIAL_MARKET_VIEWER_TEAM", "10000000-0000-4000-8000-000000000001")
    monkeypatch.setenv("TUTORIAL_MARKET_OPERATOR_TEAM", "10000000-0000-4000-8000-000000000002")
    monkeypatch.setattr(RequestUserIdentity, "in_teams", lambda self, teams, **kw: set(teams))


@pytest.fixture
def market_bars_frame() -> pd.DataFrame:
    table = pd.read_csv(FIXTURE_PATH, parse_dates=["date"])
    table = table.rename(columns={"date": "time_index", "symbol": "asset_identifier"})
    table["time_index"] = pd.to_datetime(table["time_index"], utc=True)
    return table.set_index(["time_index", "asset_identifier"]).sort_index()


@dataclass
class LocalPlatform:
    """The backend's `/api/v1/users/me/`, which local request identity asks about a token."""

    token: str = "local-test-token"
    uid: str = "8f5d6b54-2f5e-4a8b-bb10-0b17f3f4c123"
    username: str | None = "jose"
    available: bool = True
    received_authorizations: list[str] = field(default_factory=list)

    @property
    def authorization(self) -> str:
        return f"Bearer {self.token}"


@pytest.fixture
def local_platform(monkeypatch) -> Iterator[LocalPlatform]:
    """Serve a stand-in platform on loopback and point MAINSEQUENCE_ENDPOINT at it."""

    platform = LocalPlatform()

    class UsersMe(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            authorization = self.headers.get("Authorization", "")
            platform.received_authorizations.append(authorization)
            if not platform.available:
                status, body = 503, {"detail": "Service unavailable."}
            elif self.path == "/api/v1/users/me/" and authorization == platform.authorization:
                status, body = 200, {"uid": platform.uid, "username": platform.username}
            else:
                status, body = 401, {"detail": "Invalid token."}
            payload = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *_args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), UsersMe)
    thread = threading.Thread(
        target=server.serve_forever,
        kwargs={"poll_interval": 0.05},
        daemon=True,
    )
    thread.start()
    monkeypatch.setenv("MAINSEQUENCE_ENDPOINT", f"http://127.0.0.1:{server.server_port}")
    try:
        yield platform
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@dataclass(frozen=True)
class ApiResponse:
    status: int
    headers: dict[str, str]
    body: bytes

    def json(self) -> Any:
        return json.loads(self.body)


Headers = dict[str, str] | Sequence[tuple[str, str]]


def _scope_headers(headers: Headers) -> list[tuple[bytes, bytes]]:
    pairs = headers.items() if isinstance(headers, dict) else headers
    return [(key.lower().encode(), value.encode()) for key, value in pairs]


def _http_request(
    app: Callable[..., Any],
    *,
    method: str,
    path: str,
    headers: Headers = (),
    json_body: dict | None = None,
) -> ApiResponse:
    """Send one request through the whole ASGI app, its middleware included."""

    request_headers = _scope_headers(headers)
    body = b""
    if json_body is not None:
        body = json.dumps(json_body).encode()
        request_headers.append((b"content-type", b"application/json"))
    messages: list[dict] = []
    request_sent = False
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "root_path": "",
        "query_string": b"",
        "headers": request_headers,
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    }

    async def receive():
        nonlocal request_sent
        if not request_sent:
            request_sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        messages.append(message)

    asyncio.run(app(scope, receive, send))
    start = next(message for message in messages if message["type"] == "http.response.start")
    return ApiResponse(
        status=start["status"],
        headers={key.decode(): value.decode() for key, value in start.get("headers", [])},
        body=b"".join(
            message.get("body", b"")
            for message in messages
            if message["type"] == "http.response.body"
        ),
    )


def _websocket_session(
    app: Callable[..., Any],
    *,
    path: str,
    headers: Headers = (),
    commands: Sequence[dict] = (),
    subprotocols: Sequence[str] = (),
) -> list[dict]:
    """Open one WebSocket through the whole ASGI app, send commands, then disconnect."""

    incoming = [{"type": "websocket.connect"}] + [
        {"type": "websocket.receive", "text": json.dumps(command)} for command in commands
    ]
    messages: list[dict] = []
    scope = {
        "type": "websocket",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "scheme": "ws",
        "path": path,
        "raw_path": path.encode(),
        "root_path": "",
        "query_string": b"",
        "headers": _scope_headers(headers),
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
        "subprotocols": list(subprotocols),
    }

    async def receive():
        if incoming:
            return incoming.pop(0)
        return {"type": "websocket.disconnect", "code": 1000}

    async def send(message):
        messages.append(message)

    asyncio.run(app(scope, receive, send))
    return messages


@pytest.fixture
def http_request() -> Callable[..., ApiResponse]:
    return _http_request


@pytest.fixture
def websocket_session() -> Callable[..., list[dict]]:
    return _websocket_session
