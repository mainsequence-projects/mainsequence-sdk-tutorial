from __future__ import annotations

import dataclasses
import datetime
import json
from types import SimpleNamespace

import pytest
from metatables import (
    ApiReadinessTimeout,
    ApiStartingError,
    TransferDeadlineError,
    TransferOutcomeUnknown,
)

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
# The platform gateway admits the browser's one-time WebSocket ticket and forwards the
# authenticated human in these headers. The API's request identity binds that caller for
# User.get_logged_user() while the connection is open.
WEBSOCKET_CALLER = {"X-User-UID": USER_UID, "X-Username": "jose"}


@pytest.fixture
def unreadable_market(monkeypatch):
    def unavailable(**_kwargs):
        raise AssertionError("Job control must not read market tables.")

    monkeypatch.setattr(main, "read_daily_market_bar_frame", unavailable)
    monkeypatch.setattr(main, "read_daily_market_metric_frame", unavailable)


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


def test_fastapi_routes_return_the_shared_contract(monkeypatch, market_bars_frame, operator) -> None:
    from mainsequence.client import RequestUserIdentity

    monkeypatch.setattr(main.User, "get_logged_user", lambda: RequestUserIdentity(uid=USER_UID))
    monkeypatch.setattr(main.User, "get_requester", lambda: None)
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


@pytest.mark.parametrize(
    ("error", "status", "code", "retry"),
    [
        (ApiStartingError("waking", retry_after_ms=1200), 503, "dependency_starting", "2"),
        (ApiReadinessTimeout("unknown"), 503, "dependency_checking", None),
        (TransferDeadlineError("stalled"), 504, "read_timeout", None),
    ],
)
def test_market_service_failure_is_not_missing_data(
    monkeypatch, operator, local_platform, http_request, error, status, code, retry
):
    calls = []

    def interrupted(**kwargs):
        calls.append(kwargs)
        raise error

    monkeypatch.setattr(main, "read_daily_market_bar_frame", interrupted)
    monkeypatch.setattr(main, "market_refresh_coordinator", None)
    response = http_request(main.app, method="GET", path="/market/bars",
                            headers={"Authorization": local_platform.authorization})
    assert len(calls) == 1
    assert response.status == status
    assert response.json() == {"detail": {"code": code}}
    assert response.headers.get("retry-after") == retry


def test_uncertain_profile_write_is_not_replayed(monkeypatch, local_platform, http_request):
    calls = []

    def unknown(*args, **kwargs):
        calls.append(1)
        raise TransferOutcomeUnknown("internal details")

    monkeypatch.setattr(main, "save_user_preferences", unknown)
    response = http_request(main.app, method="PUT", path="/me/profile",
                            headers={"Authorization": local_platform.authorization},
                            json_body={"preferred_symbol": "QQQ"})
    assert calls == [1]
    assert response.status == 503
    assert response.json() == {"detail": {"code": "write_outcome_unknown"}}
    assert "retry-after" not in response.headers


def test_explicit_refresh_api_uses_platform_user_and_accepts_no_ids(
    operator,
    monkeypatch,
    unreadable_market,
    local_platform,
    http_request,
) -> None:
    started = RefreshDecision(
        data_state=MarketDataState.UNKNOWN,
        refresh_state=RefreshState.STARTED,
        trigger=RefreshTrigger.MANUAL,
        message="The API started the existing tutorial market Job for this branch.",
        job_run_uid="00000000-0000-4000-8000-000000000999",
        job_run_status="PENDING",
    )
    monkeypatch.setattr(main, "_repository_branch", lambda: "development")
    monkeypatch.setattr(
        main,
        "market_refresh_coordinator",
        SimpleNamespace(request_refresh=lambda *_args, **_kwargs: started),
    )

    response = http_request(
        main.app,
        method="POST",
        path="/market/refresh",
        headers={"Authorization": local_platform.authorization},
    )

    assert response.status == 200
    payload = response.json()
    assert payload["action"] == "started"
    assert payload["data_state"] == "unknown"
    assert payload["latest_observation_at"] is None
    assert payload["job_run_uid"] == "00000000-0000-4000-8000-000000000999"
    assert payload["repository_branch"] == "development"
    assert payload["requested_by"] == {"uid": USER_UID, "username": "jose"}
    assert "job_uid" not in payload
    assert "code_repository_branch_uid" not in payload
    assert "organization_environment_uid" not in payload


def test_refresh_status_and_errors_need_no_market_read(
    operator,
    monkeypatch, unreadable_market, local_platform, http_request,
) -> None:
    monkeypatch.setattr(main, "_repository_branch", lambda: "development")
    failure = RefreshDecision(
        data_state=MarketDataState.UNKNOWN,
        refresh_state=RefreshState.FAILED,
        trigger=RefreshTrigger.MANUAL,
        message="The platform could not inspect the tutorial market Job.",
        error_code="job_inspection_failed",
    )
    inspection = RefreshInspection(
        freshness=MarketFreshness(MarketDataState.UNKNOWN, None),
        latest_run=None, available=False,
        message=failure.message, error_code=failure.error_code,
    )
    monkeypatch.setattr(main, "market_refresh_coordinator", SimpleNamespace(
        request_refresh=lambda **_kwargs: failure,
        inspect=lambda: inspection,
    ))
    for method, path in (("POST", "/market/refresh"), ("GET", "/market/refresh/status")):
        response = http_request(
            main.app, method=method, path=path,
            headers={"Authorization": local_platform.authorization},
        )
        assert response.status == 200
        payload = response.json()
        assert payload["data_state"] == "unknown"
        assert payload["latest_observation_at"] is None
        assert payload["error_code"] == "job_inspection_failed"


def test_openapi_exposes_refresh_action_and_status() -> None:
    paths = main.app.openapi()["paths"]

    assert paths["/market/refresh"]["post"]["operationId"] == "runMarketRefresh"
    assert (
        paths["/market/refresh/status"]["get"]["operationId"]
        == "getMarketRefreshStatus"
    )
    assert "/ws/market-refresh/{job_run_uid}" not in paths
    assert "/ws/random-walk" not in paths


@pytest.fixture
def admitted(monkeypatch):
    async def accept(websocket, *_args):
        await websocket.accept()
        return True

    monkeypatch.setattr(main, "_admit_watch", accept)
    monkeypatch.setattr(main, "_repository_branch", lambda: "development")


def test_market_refresh_websocket_uses_platform_user_and_branch_owned_run(
    admitted,
    monkeypatch,
    websocket_session,
    unreadable_market,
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

    def _inspect(*, job_run_uid):
        inspected_uids.append(job_run_uid)
        return inspection

    monkeypatch.setattr(
        main,
        "market_refresh_coordinator",
        SimpleNamespace(inspect_run=_inspect),
    )
    monkeypatch.setattr(main, "_repository_branch", lambda: "development")

    messages = websocket_session(
        main.app,
        path=f"/ws/market-refresh/{job_run_uid}",
        headers=WEBSOCKET_CALLER,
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
    admitted,
    monkeypatch,
    websocket_session,
    unreadable_market,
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
    monkeypatch.setattr(
        main,
        "market_refresh_coordinator",
        SimpleNamespace(inspect_run=lambda *_args, **_kwargs: unavailable),
    )

    messages = websocket_session(
        main.app,
        path=f"/ws/market-refresh/{job_run_uid}",
        headers=WEBSOCKET_CALLER,
    )

    assert [m["type"] for m in messages] == ["websocket.accept", "websocket.close"]
    assert messages[-1]["code"] == 1008


def test_market_refresh_websocket_sends_only_status_changes_until_finished(
    admitted,
    monkeypatch,
    websocket_session,
    unreadable_market,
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

    monkeypatch.setattr(
        main,
        "market_refresh_coordinator",
        SimpleNamespace(inspect_run=lambda *_args, **_kwargs: next(inspections)),
    )
    monkeypatch.setattr(main, "_repository_branch", lambda: "development")
    monkeypatch.setattr(main, "REFRESH_STREAM_POLL_SECONDS", 0)

    messages = websocket_session(
        main.app,
        path=f"/ws/market-refresh/{job_run_uid}",
        headers=WEBSOCKET_CALLER,
    )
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


def test_personalized_application_uses_defaults_for_new_user(
    monkeypatch,
    local_platform,
    http_request,
) -> None:
    profile_reads: list[str] = []
    monkeypatch.setattr(
        main,
        "read_user_profile",
        lambda user_uid: profile_reads.append(user_uid),
    )

    response = http_request(
        main.app,
        method="GET",
        path="/me/",
        headers={"Authorization": local_platform.authorization},
    )

    assert response.status == 200
    payload = response.json()
    assert profile_reads == [USER_UID]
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


def test_cors_admits_only_the_local_command_center_debug_origins() -> None:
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


def test_preference_update_is_scoped_to_authenticated_user(
    monkeypatch,
    local_platform,
    http_request,
) -> None:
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
    response = http_request(
        main.app,
        method="PUT",
        path="/me/profile",
        headers={"Authorization": local_platform.authorization},
        json_body={
            "experience_level": "comfortable",
            "preferred_symbol": "QQQ",
            "preferred_metric": "return_20d",
        },
    )

    assert response.status == 200
    payload = response.json()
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


def test_preference_update_rejects_caller_supplied_user_uid(
    monkeypatch,
    local_platform,
    http_request,
) -> None:
    save_calls: list[str] = []
    monkeypatch.setattr(
        main,
        "save_user_preferences",
        lambda *_args: save_calls.append("called"),
    )

    response = http_request(
        main.app,
        method="PUT",
        path="/me/profile",
        headers={"Authorization": local_platform.authorization},
        json_body={
            "user_uid": "b63979e5-4341-47bd-9e83-c08685404385",
            "experience_level": "advanced",
            "preferred_symbol": "IWM",
            "preferred_metric": "daily_return",
        },
    )

    assert response.status == 422
    assert save_calls == []
