from __future__ import annotations

import asyncio
import dataclasses
import datetime
import json
from types import SimpleNamespace

from api.tutorial_api import main
from mainsequence_sdk_tutorial.command_center_api import (
    discovery_document,
    market_bar_tabular_frame,
    market_metric_tabular_frame,
    with_market_refresh,
)
from mainsequence_sdk_tutorial.consumers import daily_market_bar_rows
from mainsequence_sdk_tutorial.contracts import (
    COMMAND_CENTER_TABULAR_FRAME_CONTRACT,
    DAILY_MARKET_BAR_TABLE_IDENTIFIER,
)
from mainsequence_sdk_tutorial.market_metrics import build_market_metric_frame
from mainsequence_sdk_tutorial.market_refresh import (
    MarketDataState,
    MarketFreshness,
    PublicJobRun,
    RefreshDecision,
    RefreshInspection,
    RefreshState,
    RefreshTrigger,
)
from mainsequence_sdk_tutorial.user_profiles import StoredUserProfile

USER_UID = "8f5d6b54-2f5e-4a8b-bb10-0b17f3f4c123"
OTHER_USER_UID = "9f5d6b54-2f5e-4a8b-bb10-0b17f3f4c123"


def _request_api(
    *,
    method: str,
    path: str,
    headers: dict[str, str] | None = None,
    json_body: dict | None = None,
    user_uid: str = USER_UID,
    username: str | None = None,
) -> tuple[int, dict]:
    messages: list[dict] = []
    body = json.dumps(json_body).encode() if json_body is not None else b""
    request_sent = False
    request_headers = {
        **(headers or {}),
        **({"Content-Type": "application/json"} if json_body is not None else {}),
    }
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
        "headers": [
            (key.lower().encode(), value.encode()) for key, value in request_headers.items()
        ],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
        # The deployed Pod Deployment Orchestrator installs this state before
        # CodeRepository route code runs. Unit tests provide the same trusted boundary
        # without adding application authentication middleware.
        "state": {
            "user": SimpleNamespace(uid=user_uid, username=username),
            "user_uid": user_uid,
        },
    }

    async def receive():
        nonlocal request_sent
        if not request_sent:
            request_sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return {"type": "http.disconnect"}

    async def send(message):
        messages.append(message)

    asyncio.run(main.app(scope, receive, send))
    status = next(
        message["status"] for message in messages if message["type"] == "http.response.start"
    )
    response_body = b"".join(
        message.get("body", b"")
        for message in messages
        if message["type"] == "http.response.body"
    )
    return status, json.loads(response_body)


def _request_websocket(
    *,
    path: str,
    user_uid: str = USER_UID,
    username: str | None = None,
) -> list[dict]:
    messages: list[dict] = []
    connected = False
    scope = {
        "type": "websocket",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "scheme": "ws",
        "path": path,
        "raw_path": path.encode(),
        "root_path": "",
        "query_string": b"",
        "headers": [],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
        "subprotocols": [],
        # The platform runtime supplies the same trusted identity boundary for
        # WebSocket scopes. The application itself installs no auth middleware.
        "state": {
            "user": SimpleNamespace(uid=user_uid, username=username),
            "user_uid": user_uid,
        },
    }

    async def receive():
        nonlocal connected
        if not connected:
            connected = True
            return {"type": "websocket.connect"}
        return {"type": "websocket.disconnect", "code": 1000}

    async def send(message):
        messages.append(message)

    asyncio.run(main.app(scope, receive, send))
    return messages


def test_shared_consumer_serializes_recorded_bar(market_bars_frame) -> None:
    rows = daily_market_bar_rows(market_bars_frame.head(1))
    assert rows == [
        {
            "time_index": "2026-06-15T00:00:00+00:00",
            "asset_identifier": "IWM",
            "open": 296.559998,
            "high": 297.910004,
            "low": 293.920013,
            "close": 294.640015,
            "adjusted_close": 294.640015,
            "volume": 23889000,
        }
    ]


def test_command_center_discovery_names_exact_response_contract() -> None:
    discovery = discovery_document()
    query_operations = [
        operation
        for operation in discovery["availableOperations"]
        if "query" in operation["capabilities"]
    ]
    assert {operation["operationId"] for operation in query_operations} == {
        "listMarketBars",
        "listMarketMetrics",
        "latestMarketSnapshot",
    }
    assert all(
        operation["responseContract"] == COMMAND_CENTER_TABULAR_FRAME_CONTRACT
        for operation in query_operations
    )


def test_tabular_frames_preserve_real_and_derived_values(market_bars_frame) -> None:
    metrics = build_market_metric_frame(market_bars_frame)
    bars_payload = market_bar_tabular_frame(market_bars_frame, max_rows=2)
    metrics_payload = market_metric_tabular_frame(metrics, max_rows=2)

    assert bars_payload["source"]["id"] == DAILY_MARKET_BAR_TABLE_IDENTIFIER
    assert len(bars_payload["rows"]) == 2
    assert bars_payload["rows"][-1]["symbol"] == "SPY"
    assert metrics_payload["fields"][-1]["provenance"] == "derived"
    assert metrics_payload["meta"]["measurement"]["windowTradingSessions"] == 20


def test_empty_tabular_response_reports_loading_while_refresh_runs(
    market_bars_frame,
) -> None:
    payload = market_bar_tabular_frame(market_bars_frame.iloc[0:0])
    refreshed = with_market_refresh(
        payload,
        {
            "data_state": "empty",
            "refresh_state": "started",
            "trigger": "query",
            "message": "The API started the existing tutorial market Job for this branch.",
            "stale_after_seconds": 86400,
            "served_stale_data": False,
        },
    )

    assert refreshed["status"] == "loading"
    assert refreshed["rows"] == []
    assert refreshed["meta"]["refresh"]["refresh_state"] == "started"


def test_fastapi_routes_return_the_shared_contract(monkeypatch, market_bars_frame) -> None:
    metrics = build_market_metric_frame(market_bars_frame)
    no_refresh = RefreshDecision(
        data_state=MarketDataState.FRESH,
        refresh_state=RefreshState.NOT_NEEDED,
        trigger=RefreshTrigger.QUERY,
        message="The published market data is less than one day old.",
        latest_observation_at="2026-07-17T00:00:00+00:00",
    )
    monkeypatch.setattr(
        main,
        "market_refresh_coordinator",
        SimpleNamespace(request_refresh=lambda *_args, **_kwargs: no_refresh),
    )
    monkeypatch.setattr(main, "read_daily_market_bar_frame", lambda **_kwargs: market_bars_frame)
    monkeypatch.setattr(main, "read_daily_market_metric_frame", lambda **_kwargs: metrics)
    monkeypatch.setattr(
        main,
        "deployment_context",
        lambda: {"context_source": "git-native", "repository_branch": "development"},
    )
    assert main.health()["status"] == "ok"
    assert main.current_deployment_context()["context_source"] == "git-native"
    assert main.command_center_connection_contract()["contractVersion"] == 1
    bars_response = main.market_bars(
        symbol="SPY", start=None, end=None, max_rows=1
    )
    assert bars_response["columns"][0:2] == ["timestamp", "symbol"]
    metrics_response = main.market_metrics(
        symbol="SPY", start=None, end=None, max_rows=1
    )
    assert metrics_response["status"] == "ready"
    assert metrics_response["meta"]["refresh"]["refresh_state"] == "not_needed"
    latest_response = main.latest_market_snapshot(symbol=None)
    assert {row["symbol"] for row in latest_response["rows"]} == {"SPY", "QQQ", "IWM"}


def test_explicit_refresh_api_uses_platform_user_and_accepts_no_ids(
    monkeypatch,
    market_bars_frame,
) -> None:
    metrics = build_market_metric_frame(market_bars_frame)
    started = RefreshDecision(
        data_state=MarketDataState.FRESH,
        refresh_state=RefreshState.STARTED,
        trigger=RefreshTrigger.MANUAL,
        message="The API started the existing tutorial market Job for this branch.",
        latest_observation_at="2026-07-17T00:00:00+00:00",
        job_run_uid="00000000-0000-4000-8000-000000000999",
        job_run_status="PENDING",
    )
    monkeypatch.setattr(main, "_all_market_frames", lambda: (market_bars_frame, metrics))
    monkeypatch.setattr(main, "_repository_branch", lambda: "development")
    monkeypatch.setattr(
        main,
        "market_refresh_coordinator",
        SimpleNamespace(request_refresh=lambda *_args, **_kwargs: started),
    )

    status, payload = _request_api(
        method="POST",
        path="/market/refresh",
        user_uid=USER_UID,
        username="jose",
    )

    assert status == 200
    assert payload["action"] == "started"
    assert payload["job_run_uid"] == "00000000-0000-4000-8000-000000000999"
    assert payload["repository_branch"] == "development"
    assert payload["requested_by"] == {"uid": USER_UID, "username": "jose"}
    assert "job_uid" not in payload
    assert "code_repository_branch_uid" not in payload
    assert "organization_environment_uid" not in payload


def test_openapi_exposes_refresh_action_and_status() -> None:
    paths = main.app.openapi()["paths"]

    assert paths["/market/refresh"]["post"]["operationId"] == "runMarketRefresh"
    assert (
        paths["/market/refresh/status"]["get"]["operationId"]
        == "getMarketRefreshStatus"
    )
    assert "/ws/market-refresh/{job_run_uid}" not in paths
    assert "/ws/random-walk" not in paths


def test_market_refresh_websocket_uses_platform_user_and_branch_owned_run(
    monkeypatch,
) -> None:
    job_run_uid = "00000000-0000-4000-8000-000000000999"
    inspection = RefreshInspection(
        freshness=MarketFreshness(
            data_state=MarketDataState.FRESH,
            latest_observation_at="2026-07-17T00:00:00+00:00",
        ),
        latest_run=PublicJobRun(
            uid=job_run_uid,
            status="SUCCEEDED",
            execution_start="2026-09-12T20:00:00+00:00",
            execution_end="2026-09-12T20:01:00+00:00",
            response_status="completed",
            triggered_by="manual",
            commit_hash="abc123",
        ),
        available=True,
        message="This is the requested branch-owned JobRun.",
    )
    inspected_uids: list[str] = []

    def _inspect(_frames, *, job_run_uid):
        inspected_uids.append(job_run_uid)
        return inspection

    monkeypatch.setattr(main, "_all_market_frames", lambda: (object(), object()))
    monkeypatch.setattr(
        main,
        "market_refresh_coordinator",
        SimpleNamespace(inspect_run=_inspect),
    )
    monkeypatch.setattr(main, "_repository_branch", lambda: "development")

    messages = _request_websocket(
        path=f"/ws/market-refresh/{job_run_uid}",
        user_uid=USER_UID,
        username="jose",
    )

    assert inspected_uids == [job_run_uid]
    assert [message["type"] for message in messages] == [
        "websocket.accept",
        "websocket.send",
        "websocket.send",
        "websocket.close",
    ]
    payloads = [
        json.loads(message["text"])
        for message in messages
        if message["type"] == "websocket.send"
    ]
    assert [payload["event"] for payload in payloads] == [
        "connection.ready",
        "market_refresh.finished",
    ]
    assert payloads[0]["viewer"] == {"uid": USER_UID, "username": "jose"}
    assert payloads[0]["repository_branch"] == "development"
    assert payloads[0]["job_run"]["uid"] == job_run_uid
    assert messages[-1] == {"type": "websocket.close", "code": 1000, "reason": ""}
    serialized = json.dumps(payloads)
    assert "organization_environment_uid" not in serialized
    assert "code_repository_branch_uid" not in serialized
    assert "authorization" not in serialized.lower()
    assert "ticket" not in serialized.lower()


def test_market_refresh_websocket_rejects_a_run_outside_this_branch(
    monkeypatch,
) -> None:
    job_run_uid = "00000000-0000-4000-8000-000000000999"
    unavailable = RefreshInspection(
        freshness=MarketFreshness(
            data_state=MarketDataState.EMPTY,
            latest_observation_at=None,
        ),
        latest_run=None,
        available=False,
        message="That JobRun does not belong to this branch's tutorial market Job.",
        error_code="job_run_not_found",
    )
    monkeypatch.setattr(main, "_all_market_frames", lambda: (object(), object()))
    monkeypatch.setattr(
        main,
        "market_refresh_coordinator",
        SimpleNamespace(inspect_run=lambda *_args, **_kwargs: unavailable),
    )

    messages = _request_websocket(path=f"/ws/market-refresh/{job_run_uid}")

    assert messages == [{"type": "websocket.close", "code": 1008, "reason": ""}]


def test_market_refresh_websocket_sends_only_status_changes_until_finished(
    monkeypatch,
) -> None:
    job_run_uid = "00000000-0000-4000-8000-000000000999"
    pending = RefreshInspection(
        freshness=MarketFreshness(
            data_state=MarketDataState.STALE,
            latest_observation_at="2026-09-10T00:00:00+00:00",
        ),
        latest_run=PublicJobRun(
            uid=job_run_uid,
            status="PENDING",
            execution_start=None,
            execution_end=None,
            response_status=None,
            triggered_by="manual",
            commit_hash="abc123",
        ),
        available=True,
        message="The requested JobRun is pending.",
    )
    running = dataclasses.replace(
        pending,
        latest_run=dataclasses.replace(
            pending.latest_run,
            status="RUNNING",
            execution_start="2026-09-12T20:00:00+00:00",
        ),
    )
    succeeded = dataclasses.replace(
        running,
        freshness=MarketFreshness(
            data_state=MarketDataState.FRESH,
            latest_observation_at="2026-09-12T00:00:00+00:00",
        ),
        latest_run=dataclasses.replace(
            running.latest_run,
            status="SUCCEEDED",
            execution_end="2026-09-12T20:01:00+00:00",
        ),
    )
    inspections = iter([pending, pending, running, succeeded])

    monkeypatch.setattr(main, "_all_market_frames", lambda: (object(), object()))
    monkeypatch.setattr(
        main,
        "market_refresh_coordinator",
        SimpleNamespace(inspect_run=lambda *_args, **_kwargs: next(inspections)),
    )
    monkeypatch.setattr(main, "_repository_branch", lambda: "development")
    monkeypatch.setattr(main, "REFRESH_STREAM_POLL_SECONDS", 0)

    messages = _request_websocket(path=f"/ws/market-refresh/{job_run_uid}")
    payloads = [
        json.loads(message["text"])
        for message in messages
        if message["type"] == "websocket.send"
    ]

    assert [payload["event"] for payload in payloads] == [
        "connection.ready",
        "market_refresh.status",
        "market_refresh.finished",
    ]
    assert [payload["job_run"]["status"] for payload in payloads] == [
        "PENDING",
        "RUNNING",
        "SUCCEEDED",
    ]


def test_personalized_application_uses_defaults_for_new_user(monkeypatch) -> None:
    monkeypatch.setattr(main, "read_user_profile", lambda _user_uid: None)

    status, payload = _request_api(
        method="GET",
        path="/me/",
        username="jose",
    )

    assert status == 200
    assert payload["identity"] == {
        "uid": USER_UID,
        "username": "jose",
        "source": "Main Sequence authenticated request context",
    }
    assert payload["application_profile"] == {
        "status": "defaults",
        "preferences": {
            "experience_level": "beginner",
            "preferred_symbol": "SPY",
            "preferred_metric": "realized_volatility_20d",
        },
        "updated_at": None,
    }


def test_code_repository_app_does_not_install_request_identity_middleware() -> None:
    # The platform supplies request.state.user_uid; the app installs no SDK identity middleware.
    sdk_middleware = [
        middleware.cls.__module__
        for middleware in main.app.user_middleware
        if middleware.cls.__module__.split(".")[0] == "mainsequence"
    ]

    assert sdk_middleware == []


def test_command_center_debug_origins_can_read_the_discovery_contract() -> None:
    cors = next(
        middleware
        for middleware in main.app.user_middleware
        if middleware.cls.__name__ == "CORSMiddleware"
    )

    assert set(cors.kwargs["allow_origins"]) == {
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    }
    assert set(cors.kwargs["allow_methods"]) == {"GET", "POST", "PUT", "OPTIONS"}
    assert cors.kwargs["allow_credentials"] is False


def test_personalized_application_uses_platform_state_not_identity_headers(
    monkeypatch,
) -> None:
    monkeypatch.setattr(main, "read_user_profile", lambda _user_uid: None)

    status, payload = _request_api(
        method="GET",
        path="/me/",
        headers={"X-User-UID": OTHER_USER_UID, "X-Username": "spoofed"},
        user_uid=USER_UID,
        username="jose",
    )

    assert status == 200
    assert payload["identity"]["uid"] == USER_UID
    assert payload["identity"]["username"] == "jose"


def test_preference_update_is_scoped_to_authenticated_user(monkeypatch) -> None:
    captured: dict[str, object] = {}

    def _save(user_uid, preferences):
        captured["user_uid"] = user_uid
        captured["preferences"] = preferences.model_dump()
        return StoredUserProfile(
            user_uid=user_uid,
            experience_level=preferences.experience_level,
            preferred_symbol=preferences.preferred_symbol,
            preferred_metric=preferences.preferred_metric,
            updated_at=datetime.datetime(2026, 8, 17, 12, 0, tzinfo=datetime.UTC),
        )

    monkeypatch.setattr(main, "save_user_preferences", _save)
    status, payload = _request_api(
        method="PUT",
        path="/me/profile",
        username="jose",
        json_body={
            "experience_level": "comfortable",
            "preferred_symbol": "QQQ",
            "preferred_metric": "return_20d",
        },
    )

    assert status == 200
    assert captured == {
        "user_uid": USER_UID,
        "preferences": {
            "experience_level": "comfortable",
            "preferred_symbol": "QQQ",
            "preferred_metric": "return_20d",
        },
    }
    assert payload["application_profile"]["status"] == "saved"
    assert payload["customized_application"]["suggested_market_route"] == (
        "/market/latest?symbol=QQQ"
    )


def test_preference_update_rejects_caller_supplied_user_uid(monkeypatch) -> None:
    save_calls: list[str] = []
    monkeypatch.setattr(
        main,
        "save_user_preferences",
        lambda *_args: save_calls.append("called"),
    )

    status, _payload = _request_api(
        method="PUT",
        path="/me/profile",
        json_body={
            "user_uid": "b63979e5-4341-47bd-9e83-c08685404385",
            "experience_level": "advanced",
            "preferred_symbol": "IWM",
            "preferred_metric": "daily_return",
        },
    )

    assert status == 422
    assert save_calls == []
