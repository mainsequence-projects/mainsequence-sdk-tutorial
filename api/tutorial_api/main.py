"""FastAPI surface used by Command Center and other authorized API clients."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware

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
)
from mainsequence_sdk_tutorial.deployment_context import deployment_context
from mainsequence_sdk_tutorial.market_refresh import (
    JobRunStatusResponse,
    MarketRefreshCoordinator,
    RefreshActionResponse,
    RefreshRequester,
    RefreshStatusResponse,
    RefreshTrigger,
)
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
    version="1.1.0",
)

# Debug Direct runs in the learner's browser, so the local Command Center origins
# must be allowed explicitly. This is transport policy, not authentication:
# deployed request identity is still installed by the Main Sequence platform.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "OPTIONS"],
    allow_headers=["Content-Type"],
)

market_refresh_coordinator = MarketRefreshCoordinator()


def _symbols(symbol: str | None) -> list[str] | None:
    return [symbol] if symbol else None


def _personalized_application_response(
    request: Request,
    stored_profile: StoredUserProfile | None,
) -> dict[str, Any]:
    preferences = stored_profile or default_user_preferences()
    preference_values = preferences.model_dump(
        mode="json",
        include={"experience_level", "preferred_symbol", "preferred_metric"},
    )
    username = request.state.user.username
    greeting_name = username or "Main Sequence user"
    return {
        "identity": {
            "uid": request.state.user_uid,
            "username": username,
            "source": "Main Sequence authenticated request context",
        },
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
def get_my_tutorial_profile(request: Request) -> dict[str, Any]:
    """Show trusted platform identity together with this application's preferences."""

    profile = read_user_profile(request.state.user_uid)
    return _personalized_application_response(request, profile)


@app.put("/me/profile", operation_id="replaceMyTutorialProfile")
def replace_my_tutorial_profile(
    request: Request,
    preferences: UserPreferences,
) -> dict[str, Any]:
    """Replace preferences for the caller; the caller never submits a user UID."""

    profile = save_user_preferences(request.state.user_uid, preferences)
    return _personalized_application_response(request, profile)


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


def _all_market_frames():
    return read_daily_market_bar_frame(), read_daily_market_metric_frame()


@app.post(
    "/market/refresh",
    operation_id="runMarketRefresh",
    response_model=RefreshActionResponse,
    tags=["Market refresh"],
)
def run_market_refresh(request: Request) -> RefreshActionResponse:
    """Ask the platform to run the existing market pipeline Job now."""

    bars, metrics = _all_market_frames()
    decision = market_refresh_coordinator.request_refresh(
        [bars, metrics],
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
        requested_by=RefreshRequester(
            uid=request.state.user_uid,
            username=request.state.user.username,
        ),
        message=decision.message,
        retry_after_seconds=decision.retry_after_seconds,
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

    bars, metrics = _all_market_frames()
    inspection = market_refresh_coordinator.inspect([bars, metrics])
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


@app.get("/market/bars", operation_id="listMarketBars")
def market_bars(
    symbol: str | None = Query(default=None, pattern="^(SPY|QQQ|IWM)$"),
    start: str | None = None,
    end: str | None = None,
    max_rows: int = Query(default=500, ge=1, le=5000),
) -> dict[str, Any]:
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
    )
    return with_market_refresh(
        market_metric_tabular_frame(frame, max_rows=max_rows),
        decision.as_metadata(),
    )


@app.get("/market/latest", operation_id="latestMarketSnapshot")
def latest_market_snapshot(
    symbol: str | None = Query(default=None, pattern="^(SPY|QQQ|IWM)$"),
) -> dict[str, Any]:
    symbols = _symbols(symbol)
    bars = read_daily_market_bar_frame(symbols=symbols)
    metrics = read_daily_market_metric_frame(symbols=symbols)
    decision = market_refresh_coordinator.request_refresh(
        [bars, metrics],
        trigger=RefreshTrigger.QUERY,
    )
    return with_market_refresh(
        latest_market_tabular_frame(bars, metrics),
        decision.as_metadata(),
    )
