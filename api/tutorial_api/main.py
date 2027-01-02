"""FastAPI surface used by Command Center and other authorized API clients."""

from __future__ import annotations

import asyncio
import datetime
import math
import random
from typing import Any
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mainsequence.client import RequestUserIdentity, User
from mainsequence.server.fastapi import install_mcp, install_request_identity
from metatables import ApiReadinessTimeout, TransferDeadlineError, TransferOutcomeUnknown
from pydantic import ValidationError

from mainsequence_sdk_tutorial.authorization import access, require, verify_watch, watch_proof
from mainsequence_sdk_tutorial.command_center_api import (
    discovery_document,
    latest_market_tabular_frame,
    market_bar_tabular_frame,
    market_metric_tabular_frame,
    with_market_refresh,
)
from mainsequence_sdk_tutorial.consumers import (
    read_daily_market_bar_frame,
    read_daily_market_metric_frame,
)
from mainsequence_sdk_tutorial.contracts import (
    DAILY_MARKET_BAR_TABLE_IDENTIFIER,
    DAILY_MARKET_METRIC_TABLE_IDENTIFIER,
    JOB_NAME,
    MARKET_STALE_AFTER,
    RANDOM_WALK_SUBPROTOCOL,
)
from mainsequence_sdk_tutorial.deployment_context import deployment_context
from mainsequence_sdk_tutorial.market_refresh import (
    TERMINAL_RUN_STATUSES,
    JobRunStatusResponse,
    MarketRefreshCoordinator,
    RefreshActionResponse,
    RefreshInspection,
    RefreshRequester,
    RefreshStatusResponse,
    RefreshStreamEvent,
    RefreshStreamEventType,
    RefreshTrigger,
)
from mainsequence_sdk_tutorial.random_walk import (
    RandomWalkAction,
    RandomWalkCommand,
    RandomWalkEvent,
    RandomWalkEventType,
    RandomWalkPoint,
    RandomWalkViewer,
    next_random_walk_point,
)
from mainsequence_sdk_tutorial.tutorial_mcp import MCP_TRANSPORT_SECURITY, create_tutorial_mcp
from mainsequence_sdk_tutorial.user_profiles import (
    StoredUserProfile,
    UserPreferences,
    default_user_preferences,
    read_user_profile,
    save_user_preferences,
)

app = FastAPI(
    title="MainSequence tutorial market API",
    description=(
        "Contract-bearing consumer of the tutorial's published market bars and measurements."
    ),
    version="1.3.0",
)

# The application installs Main Sequence request identity exactly once, where it is created;
# the platform launcher refuses to serve an app without it. From then on every route except an
# OPTIONS preflight runs only for an authenticated caller. A released service verifies the caller
# assertion that Main Sequence signs for this release. A local run without deployment markers
# validates the request's own `Authorization: Bearer` token against MAINSEQUENCE_ENDPOINT.
# Routes ask for the caller with User.get_logged_user() and never read identity headers.
install_request_identity(app)
# The Tutorial Helper's tools are this API's MCP application at authenticated POST /mcp,
# installed after request identity so every tool call has a verified caller.
tutorial_mcp = create_tutorial_mcp()
install_mcp(
    app,
    tutorial_mcp.streamable_http_app(
        stateless_http=True,
        json_response=True,
        transport_security=MCP_TRANSPORT_SECURITY,
    ),
    lifespan=tutorial_mcp.session_manager.run,
)

# Debug Direct runs in the learner's browser, so the local Command Center origins
# must be allowed explicitly. This is transport policy, not authentication. Added after
# request identity, it wraps it: a browser can read a rejected request's 401 response.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "OPTIONS"],
    allow_headers=["Content-Type"],
)

market_refresh_coordinator = MarketRefreshCoordinator()
REFRESH_STREAM_POLL_SECONDS = 2.0
REFRESH_STREAM_MAX_SECONDS = 240.0
RANDOM_WALK_INTERVAL_SECONDS = 0.5
RANDOM_WALK_MAX_POINTS = 600
RANDOM_WALK_INITIAL_PRICE = 100.0


@app.exception_handler(ApiReadinessTimeout)
async def metatables_readiness(request: Request, error: ApiReadinessTimeout) -> JSONResponse:
    """A wake is confirmed only for dependency_starting. Never replay a Job or write."""
    headers = {}
    if request.method == "GET" and error.retry_after_ms is not None:
        headers["Retry-After"] = str(max(1, math.ceil(error.retry_after_ms / 1000)))
    return JSONResponse({"detail": {"code": error.code}}, status_code=503, headers=headers)


@app.exception_handler(TransferDeadlineError)
async def metatables_timeout(request: Request, error: TransferDeadlineError) -> JSONResponse:
    code = "read_timeout" if request.method == "GET" else "transfer_timeout"
    return JSONResponse({"detail": {"code": code}}, status_code=504)


@app.exception_handler(TransferOutcomeUnknown)
async def metatables_uncertain(request: Request, error: TransferOutcomeUnknown) -> JSONResponse:
    return JSONResponse({"detail": {"code": "write_outcome_unknown"}}, status_code=503)


def _symbols(symbol: str | None) -> list[str] | None:
    return [symbol] if symbol else None


def _personalized_application_response(
    user: RequestUserIdentity,
    stored_profile: StoredUserProfile | None,
) -> dict[str, Any]:
    preferences = stored_profile or default_user_preferences()
    preference_values = preferences.model_dump(
        mode="json",
        include={"experience_level", "preferred_symbol", "preferred_metric"},
    )
    greeting_name = user.username or "Main Sequence user"
    return {
        "identity": {
            "uid": user.uid,
            "username": user.username,
            "source": "Main Sequence authenticated request context",
        },
        "authorization": access().model_dump(),
        "application_profile": {
            "status": "saved" if stored_profile else "defaults",
            "preferences": preference_values,
            "updated_at": (
                stored_profile.model_dump(mode="json")["updated_at"]
                if stored_profile
                else None
            ),
        },
        "customized_application": {
            "greeting": f"Welcome, {greeting_name}.",
            "suggested_market_route": (
                f"/market/latest?symbol={preferences.preferred_symbol}"
            ),
            "focus_metric": preferences.preferred_metric,
            "explanation_level": preferences.experience_level,
            "why_this_is_personal": (
                "Main Sequence supplied the trusted user identity; the tutorial application "
                "used that identity to load preferences owned by this application."
            ),
        },
    }


@app.get("/me/", operation_id="getMyTutorialProfile")
def get_my_tutorial_profile() -> dict[str, Any]:
    """Show trusted platform identity together with this application's preferences."""

    user = User.get_logged_user()
    profile = read_user_profile(user.uid)
    return _personalized_application_response(user, profile)


@app.put("/me/profile", operation_id="replaceMyTutorialProfile")
def replace_my_tutorial_profile(preferences: UserPreferences) -> dict[str, Any]:
    """Replace preferences for the caller; the caller never submits a user UID."""

    user = User.get_logged_user()
    profile = save_user_preferences(user.uid, preferences)
    return _personalized_application_response(user, profile)


@app.get("/health", operation_id="health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "checks": {"api_process": "ready"},
        "published_tables": {
            "market_bars": DAILY_MARKET_BAR_TABLE_IDENTIFIER,
            "market_metrics": DAILY_MARKET_METRIC_TABLE_IDENTIFIER,
        },
        "note": "This route does not read platform data; query routes prove data access.",
    }


@app.get("/deployment-context", operation_id="deploymentContext")
def current_deployment_context() -> dict[str, Any]:
    """Show which backend-derived CodeRepositoryBranch runtime is answering."""

    return deployment_context()


@app.get(
    "/.well-known/command-center/connection-contract",
    operation_id="command_center_connection_contract",
)
def command_center_connection_contract() -> dict[str, Any]:
    return discovery_document()


def _repository_branch() -> str:
    return str(deployment_context()["repository_branch"])


def _inspect_market_refresh_run(job_run_uid: str) -> RefreshInspection:
    return market_refresh_coordinator.inspect_run(
        job_run_uid=job_run_uid,
    )


def _refresh_stream_event(
    *,
    event: RefreshStreamEventType,
    viewer: RefreshRequester,
    inspection: RefreshInspection,
    repository_branch: str,
    message: str,
) -> RefreshStreamEvent:
    if inspection.latest_run is None:
        raise RuntimeError("A refresh stream event requires an observable JobRun.")
    return RefreshStreamEvent(
        event=event,
        viewer=viewer,
        data_state=inspection.freshness.data_state,
        job_name=JOB_NAME,
        job_run=JobRunStatusResponse(**inspection.latest_run.as_dict()),
        latest_observation_at=inspection.freshness.latest_observation_at,
        repository_branch=repository_branch,
        message=message,
        stale_after_seconds=int(MARKET_STALE_AFTER.total_seconds()),
    )


@app.post(
    "/market/refresh",
    operation_id="runMarketRefresh",
    response_model=RefreshActionResponse,
    tags=["Market refresh"],
)
def run_market_refresh() -> RefreshActionResponse:
    """Ask the platform to run the existing market pipeline Job now."""

    user = User.get_logged_user()
    require("market.refresh")
    decision = market_refresh_coordinator.request_refresh(
        trigger=RefreshTrigger.MANUAL,
    )
    return RefreshActionResponse(
        action=decision.refresh_state,
        data_state=decision.data_state,
        job_name=JOB_NAME,
        job_run_uid=decision.job_run_uid,
        job_run_status=decision.job_run_status,
        latest_observation_at=decision.latest_observation_at,
        repository_branch=_repository_branch(),
        requested_by=RefreshRequester(uid=user.uid, username=user.username),
        message=decision.message,
        retry_after_seconds=decision.retry_after_seconds,
        error_code=decision.error_code,
        stale_after_seconds=int(MARKET_STALE_AFTER.total_seconds()),
    )


@app.get(
    "/market/refresh/status",
    operation_id="getMarketRefreshStatus",
    response_model=RefreshStatusResponse,
    tags=["Market refresh"],
)
def market_refresh_status() -> RefreshStatusResponse:
    """Return the latest JobRun state without starting another run."""

    require("market.status")
    inspection = market_refresh_coordinator.inspect()
    latest_run = (
        JobRunStatusResponse(**inspection.latest_run.as_dict())
        if inspection.latest_run is not None
        else None
    )
    return RefreshStatusResponse(
        available=inspection.available,
        data_state=inspection.freshness.data_state,
        job_name=JOB_NAME,
        latest_observation_at=inspection.freshness.latest_observation_at,
        latest_run=latest_run,
        repository_branch=_repository_branch(),
        message=inspection.message,
        error_code=inspection.error_code,
        stale_after_seconds=int(MARKET_STALE_AFTER.total_seconds()),
    )


@app.post("/market/refresh/{job_run_uid}/watch/{nonce}", operation_id="authorizeMarketWatch")
def authorize_watch(job_run_uid: UUID, nonce: UUID) -> JSONResponse:
    """Answer one socket challenge over signed HTTP. No user or branch input."""
    require("market.status")
    subject = User.get_requester() or User.get_logged_user()
    proof = watch_proof(subject.uid, job_run_uid, _repository_branch(), nonce)
    return JSONResponse({"proof": proof}, headers={"Cache-Control": "no-store"})


async def _admit_watch(websocket: WebSocket, run: UUID, uid: str, branch: str) -> bool:
    # A connection-specific nonce makes the proof useless on a different socket.
    nonce = uuid4()
    await websocket.accept()
    await websocket.send_json({"event": "watch.challenge", "nonce": str(nonce)})
    try:
        message = await asyncio.wait_for(websocket.receive_json(), timeout=45)
        if isinstance(message, dict) and isinstance(message.get("proof"), str):
            if await asyncio.to_thread(verify_watch, message["proof"], uid, run, branch, nonce):
                return True
    except WebSocketDisconnect:
        return False
    except (ValueError, KeyError, TimeoutError, HTTPException):
        pass
    await websocket.close(code=1008)
    return False


@app.websocket("/ws/market-refresh/{job_run_uid}")
async def watch_market_refresh(websocket: WebSocket, job_run_uid: UUID) -> None:
    """Stream status changes for one JobRun owned by this runtime branch's market Job."""

    normalized_job_run_uid = str(job_run_uid)
    user = User.get_logged_user()
    repository_branch = await asyncio.to_thread(_repository_branch)
    if not await _admit_watch(websocket, job_run_uid, user.uid, repository_branch):
        return
    inspection = await asyncio.to_thread(
        _inspect_market_refresh_run,
        normalized_job_run_uid,
    )
    if not inspection.available or inspection.latest_run is None:
        # The caller may know only public UIDs, but it cannot use this route to
        # observe a JobRun from another CodeRepositoryBranch.
        await websocket.close(code=1008)
        return

    viewer = RefreshRequester(uid=user.uid, username=user.username)
    await websocket.send_json(
        _refresh_stream_event(
            event=RefreshStreamEventType.CONNECTED,
            viewer=viewer,
            inspection=inspection,
            repository_branch=repository_branch,
            message=(
                "The WebSocket is connected and is watching this branch-owned market JobRun."
            ),
        ).model_dump(mode="json")
    )

    latest_status = inspection.latest_run.status
    if latest_status in TERMINAL_RUN_STATUSES:
        await websocket.send_json(
            _refresh_stream_event(
                event=RefreshStreamEventType.FINISHED,
                viewer=viewer,
                inspection=inspection,
                repository_branch=repository_branch,
                message=f"The market JobRun finished with status {latest_status}.",
            ).model_dump(mode="json")
        )
        await websocket.close(code=1000)
        return

    deadline = asyncio.get_running_loop().time() + REFRESH_STREAM_MAX_SECONDS
    while True:
        remaining_seconds = deadline - asyncio.get_running_loop().time()
        if remaining_seconds <= 0:
            await websocket.send_json(
                _refresh_stream_event(
                    event=RefreshStreamEventType.WATCH_WINDOW_ELAPSED,
                    viewer=viewer,
                    inspection=inspection,
                    repository_branch=repository_branch,
                    message=(
                        "This bounded watch window ended while the JobRun was still active. "
                        "Reconnect with a new one-time ticket to keep watching."
                    ),
                ).model_dump(mode="json")
            )
            await websocket.close(code=1000)
            return

        await asyncio.sleep(min(REFRESH_STREAM_POLL_SECONDS, remaining_seconds))
        refreshed = await asyncio.to_thread(
            _inspect_market_refresh_run,
            normalized_job_run_uid,
        )
        if not refreshed.available or refreshed.latest_run is None:
            await websocket.send_json(
                _refresh_stream_event(
                    event=RefreshStreamEventType.ERROR,
                    viewer=viewer,
                    inspection=inspection,
                    repository_branch=repository_branch,
                    message="The API can no longer inspect this JobRun. Reconnect and try again.",
                ).model_dump(mode="json")
            )
            await websocket.close(code=1011)
            return

        inspection = refreshed
        status = inspection.latest_run.status
        if status == latest_status:
            continue

        latest_status = status
        terminal = status in TERMINAL_RUN_STATUSES
        await websocket.send_json(
            _refresh_stream_event(
                event=(
                    RefreshStreamEventType.FINISHED
                    if terminal
                    else RefreshStreamEventType.STATUS
                ),
                viewer=viewer,
                inspection=inspection,
                repository_branch=repository_branch,
                message=(
                    f"The market JobRun finished with status {status}."
                    if terminal
                    else f"The market JobRun is now {status}."
                ),
            ).model_dump(mode="json")
        )
        if terminal:
            await websocket.close(code=1000)
            return


def _random_walk_event(
    *,
    event: RandomWalkEventType,
    viewer: RandomWalkViewer,
    repository_branch: str,
    status: str,
    message: str,
    point: RandomWalkPoint | None = None,
) -> dict[str, Any]:
    return RandomWalkEvent(
        event=event,
        viewer=viewer,
        repository_branch=repository_branch,
        status=status,
        message=message,
        interval_ms=round(RANDOM_WALK_INTERVAL_SECONDS * 1000),
        max_points=RANDOM_WALK_MAX_POINTS,
        point=point,
    ).model_dump(mode="json")


@app.websocket("/ws/random-walk")
async def random_walk_stream(websocket: WebSocket) -> None:
    """Stream a bounded simulated price after explicit start and until explicit stop."""

    user = User.get_logged_user()
    viewer = RandomWalkViewer(uid=user.uid, username=user.username)
    repository_branch = _repository_branch()
    current_price = RANDOM_WALK_INITIAL_PRICE
    sequence = 0
    random_source = random.Random()
    command_task: asyncio.Task[dict[str, Any]] | None = None

    # Select the tutorial's subprotocol only when the client offered it; the platform keeps that
    # selection, so the browser's `socket.protocol` names it.
    offered_subprotocols = websocket.scope.get("subprotocols") or []
    await websocket.accept(
        subprotocol=(
            RANDOM_WALK_SUBPROTOCOL if RANDOM_WALK_SUBPROTOCOL in offered_subprotocols else None
        )
    )
    await websocket.send_json(
        _random_walk_event(
            event=RandomWalkEventType.READY,
            viewer=viewer,
            repository_branch=repository_branch,
            status="ready",
            message="The simulated-price stream is ready. Send {\"action\": \"start\"}.",
            point=RandomWalkPoint(
                sequence=0,
                simulated_price=current_price,
                change=0.0,
                observed_at=datetime.datetime.now(datetime.UTC),
            ),
        )
    )

    try:
        raw_command = await websocket.receive_json()
        command = RandomWalkCommand.model_validate(raw_command)
        if command.action is RandomWalkAction.STOP:
            await websocket.send_json(
                _random_walk_event(
                    event=RandomWalkEventType.STOPPED,
                    viewer=viewer,
                    repository_branch=repository_branch,
                    status="stopped",
                    message="The simulated-price stream stopped before it started.",
                )
            )
            await websocket.close(code=1000)
            return

        await websocket.send_json(
            _random_walk_event(
                event=RandomWalkEventType.STARTED,
                viewer=viewer,
                repository_branch=repository_branch,
                status="running",
                message="The simulated random walk is running.",
            )
        )
        command_task = asyncio.create_task(websocket.receive_json())

        while sequence < RANDOM_WALK_MAX_POINTS:
            done, _ = await asyncio.wait(
                {command_task},
                timeout=RANDOM_WALK_INTERVAL_SECONDS,
            )
            if command_task in done:
                command = RandomWalkCommand.model_validate(command_task.result())
                if command.action is RandomWalkAction.STOP:
                    await websocket.send_json(
                        _random_walk_event(
                            event=RandomWalkEventType.STOPPED,
                            viewer=viewer,
                            repository_branch=repository_branch,
                            status="stopped",
                            message="The browser stopped the simulated-price stream.",
                        )
                    )
                    await websocket.close(code=1000)
                    return
                command_task = asyncio.create_task(websocket.receive_json())
                continue

            sequence += 1
            point = next_random_walk_point(
                current_price=current_price,
                sequence=sequence,
                random_source=random_source,
            )
            current_price = point.simulated_price
            await websocket.send_json(
                _random_walk_event(
                    event=RandomWalkEventType.POINT,
                    viewer=viewer,
                    repository_branch=repository_branch,
                    status="running",
                    message="A new simulated price is available.",
                    point=point,
                )
            )

        await websocket.send_json(
            _random_walk_event(
                event=RandomWalkEventType.COMPLETED,
                viewer=viewer,
                repository_branch=repository_branch,
                status="completed",
                message="The five-minute safety limit was reached. Start a new connection to continue.",
            )
        )
        await websocket.close(code=1000)
    except WebSocketDisconnect:
        return
    except (ValidationError, ValueError, TypeError):
        await websocket.send_json(
            _random_walk_event(
                event=RandomWalkEventType.ERROR,
                viewer=viewer,
                repository_branch=repository_branch,
                status="error",
                message='Send exactly {"action": "start"} or {"action": "stop"}.',
            )
        )
        await websocket.close(code=1003)
    finally:
        if command_task is not None and not command_task.done():
            command_task.cancel()
            await asyncio.gather(command_task, return_exceptions=True)


@app.get("/market/bars", operation_id="listMarketBars")
def market_bars(
    symbol: str | None = Query(default=None, pattern="^(SPY|QQQ|IWM)$"),
    start: str | None = None,
    end: str | None = None,
    max_rows: int = Query(default=500, ge=1, le=5000),
) -> dict[str, Any]:
    viewer = require("market.read")
    frame = read_daily_market_bar_frame(
        start_date=start,
        end_date=end,
        symbols=_symbols(symbol),
    )
    freshness_frame = (
        frame
        if start is None and end is None
        else read_daily_market_bar_frame(symbols=_symbols(symbol))
    )
    decision = market_refresh_coordinator.request_refresh(
        [freshness_frame],
        trigger=RefreshTrigger.QUERY,
        allow_start="market.refresh" in viewer.permissions,
    )
    return with_market_refresh(
        market_bar_tabular_frame(frame, max_rows=max_rows),
        decision.as_metadata(),
    )


@app.get("/market/metrics", operation_id="listMarketMetrics")
def market_metrics(
    symbol: str | None = Query(default=None, pattern="^(SPY|QQQ|IWM)$"),
    start: str | None = None,
    end: str | None = None,
    max_rows: int = Query(default=500, ge=1, le=5000),
) -> dict[str, Any]:
    viewer = require("market.read")
    frame = read_daily_market_metric_frame(
        start_date=start,
        end_date=end,
        symbols=_symbols(symbol),
    )
    freshness_frame = (
        frame
        if start is None and end is None
        else read_daily_market_metric_frame(symbols=_symbols(symbol))
    )
    decision = market_refresh_coordinator.request_refresh(
        [freshness_frame],
        trigger=RefreshTrigger.QUERY,
        allow_start="market.refresh" in viewer.permissions,
    )
    return with_market_refresh(
        market_metric_tabular_frame(frame, max_rows=max_rows),
        decision.as_metadata(),
    )


@app.get("/market/latest", operation_id="latestMarketSnapshot")
def latest_market_snapshot(
    symbol: str | None = Query(default=None, pattern="^(SPY|QQQ|IWM)$"),
) -> dict[str, Any]:
    viewer = require("market.read")
    symbols = _symbols(symbol)
    bars = read_daily_market_bar_frame(symbols=symbols)
    metrics = read_daily_market_metric_frame(symbols=symbols)
    decision = market_refresh_coordinator.request_refresh(
        [bars, metrics],
        trigger=RefreshTrigger.QUERY,
        allow_start="market.refresh" in viewer.permissions,
    )
    return with_market_refresh(
        latest_market_tabular_frame(bars, metrics),
        decision.as_metadata(),
    )
