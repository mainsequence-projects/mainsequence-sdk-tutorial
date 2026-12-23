"""Coordinate query-driven and explicit runs of the tutorial market Job."""

from __future__ import annotations

import datetime
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

import pandas as pd
from mainsequence.client import Job, JobRun
from pydantic import BaseModel, ConfigDict, Field

from .contracts import (
    JOB_NAME,
    MARKET_REFRESH_FAILURE_COOLDOWN,
    MARKET_REFRESH_SUCCESS_COOLDOWN,
    MARKET_STALE_AFTER,
)
from .deployment_context import runtime_code_repository_branch_uid


class MarketDataState(StrEnum):
    UNKNOWN = "unknown"
    FRESH = "fresh"
    STALE = "stale"
    EMPTY = "empty"


class RefreshState(StrEnum):
    READ_ONLY = "read_only"
    NOT_NEEDED = "not_needed"
    STARTED = "started"
    ALREADY_RUNNING = "already_running"
    RECENTLY_SUCCEEDED = "recently_succeeded"
    RECENTLY_FAILED = "recently_failed"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"


class RefreshTrigger(StrEnum):
    QUERY = "query"
    MANUAL = "manual"


ACTIVE_RUN_STATUSES = frozenset({"PENDING", "RUNNING"})
FAILED_RUN_STATUSES = frozenset({"FAILED", "ABORTED", "UNKNOWN"})
TERMINAL_RUN_STATUSES = frozenset({"SUCCEEDED", *FAILED_RUN_STATUSES})


@dataclass(frozen=True)
class MarketFreshness:
    data_state: MarketDataState
    latest_observation_at: str | None


@dataclass(frozen=True)
class RefreshDecision:
    data_state: MarketDataState
    refresh_state: RefreshState
    trigger: RefreshTrigger
    message: str
    latest_observation_at: str | None = None
    job_run_uid: str | None = None
    job_run_status: str | None = None
    retry_after_seconds: int | None = None
    error_code: str | None = None

    def as_metadata(self) -> dict[str, Any]:
        metadata: dict[str, Any] = {
            "data_state": self.data_state.value,
            "refresh_state": self.refresh_state.value,
            "trigger": self.trigger.value,
            "message": self.message,
            "stale_after_seconds": int(MARKET_STALE_AFTER.total_seconds()),
            "served_stale_data": self.data_state is MarketDataState.STALE,
        }
        optional_values = {
            "latest_observation_at": self.latest_observation_at,
            "job_run_uid": self.job_run_uid,
            "job_run_status": self.job_run_status,
            "retry_after_seconds": self.retry_after_seconds,
            "error_code": self.error_code,
        }
        metadata.update({key: value for key, value in optional_values.items() if value is not None})
        return metadata


@dataclass(frozen=True)
class PublicJobRun:
    uid: str
    status: str
    execution_start: str | None
    execution_end: str | None
    response_status: str | None
    triggered_by: str | None
    commit_hash: str | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "uid": self.uid,
            "status": self.status,
            "execution_start": self.execution_start,
            "execution_end": self.execution_end,
            "response_status": self.response_status,
            "triggered_by": self.triggered_by,
            "commit_hash": self.commit_hash,
        }


@dataclass(frozen=True)
class RefreshInspection:
    freshness: MarketFreshness
    latest_run: PublicJobRun | None
    available: bool
    message: str
    error_code: str | None = None


class RefreshRequester(BaseModel):
    """Authenticated human who requested the explicit refresh."""

    model_config = ConfigDict(extra="forbid")

    uid: str = Field(description="Public UID supplied by the Main Sequence request context.")
    username: str | None = Field(
        default=None,
        description="Optional username supplied by the Main Sequence request context.",
    )


class RefreshActionResponse(BaseModel):
    """Result of asking the existing branch-owned Job to run now."""

    model_config = ConfigDict(extra="forbid")

    action: RefreshState
    data_state: MarketDataState
    job_name: str
    job_run_uid: str | None = None
    job_run_status: str | None = None
    latest_observation_at: str | None = None
    repository_branch: str
    requested_by: RefreshRequester
    message: str
    retry_after_seconds: int | None = None
    error_code: str | None = None
    stale_after_seconds: int


class JobRunStatusResponse(BaseModel):
    """Safe public projection of one JobRun."""

    model_config = ConfigDict(extra="forbid")

    uid: str
    status: str
    execution_start: str | None = None
    execution_end: str | None = None
    response_status: str | None = None
    triggered_by: str | None = None
    commit_hash: str | None = None


class RefreshStatusResponse(BaseModel):
    """Latest observable state of the branch-owned tutorial market Job."""

    model_config = ConfigDict(extra="forbid")

    available: bool
    data_state: MarketDataState
    job_name: str
    latest_observation_at: str | None = None
    latest_run: JobRunStatusResponse | None = None
    repository_branch: str
    message: str
    error_code: str | None = None
    stale_after_seconds: int


class RefreshStreamEventType(StrEnum):
    """Application-owned events sent by the market-refresh WebSocket."""

    CONNECTED = "connection.ready"
    STATUS = "market_refresh.status"
    FINISHED = "market_refresh.finished"
    ERROR = "market_refresh.error"
    WATCH_WINDOW_ELAPSED = "market_refresh.watch_window_elapsed"


class RefreshStreamEvent(BaseModel):
    """Safe real-time projection of one branch-owned market JobRun."""

    model_config = ConfigDict(extra="forbid")

    event: RefreshStreamEventType
    viewer: RefreshRequester
    data_state: MarketDataState
    job_name: str
    job_run: JobRunStatusResponse
    latest_observation_at: str | None = None
    repository_branch: str
    message: str
    stale_after_seconds: int


class MarketRefreshGateway(Protocol):
    def find_job(self, code_repository_branch_uid: str) -> Job: ...

    def list_runs(self, job_uid: str) -> list[JobRun]: ...

    def start_run(self, job: Job) -> str: ...


class RefreshConfigurationError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _iso_datetime(value: datetime.datetime | pd.Timestamp | None) -> str | None:
    if value is None:
        return None
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")
    else:
        timestamp = timestamp.tz_convert("UTC")
    return timestamp.isoformat()


def _latest_frame_timestamp(frame: pd.DataFrame) -> pd.Timestamp | None:
    if frame.empty:
        return None
    if "time_index" not in frame.index.names:
        raise ValueError("Published market frames must have a time_index index level.")
    values = frame.index.get_level_values("time_index")
    if len(values) == 0:
        return None
    latest = pd.Timestamp(values.max())
    if latest.tzinfo is None:
        return latest.tz_localize("UTC")
    return latest.tz_convert("UTC")


def market_freshness(
    frames: Sequence[pd.DataFrame] | None,
    *,
    now: datetime.datetime | None = None,
) -> MarketFreshness:
    """Classify observed data; no observation is unknown, not an empty table."""

    if frames is None:
        return MarketFreshness(MarketDataState.UNKNOWN, None)
    if not frames or any(frame.empty for frame in frames):
        return MarketFreshness(MarketDataState.EMPTY, None)

    latest_values = [_latest_frame_timestamp(frame) for frame in frames]
    if any(value is None for value in latest_values):
        return MarketFreshness(MarketDataState.EMPTY, None)

    latest = min(value for value in latest_values if value is not None)
    current = pd.Timestamp(now or datetime.datetime.now(datetime.UTC))
    if current.tzinfo is None:
        current = current.tz_localize("UTC")
    else:
        current = current.tz_convert("UTC")

    state = (
        MarketDataState.STALE
        if current - latest > MARKET_STALE_AFTER
        else MarketDataState.FRESH
    )
    return MarketFreshness(state, latest.isoformat())


def _run_timestamp(run: JobRun) -> datetime.datetime:
    value = run.execution_end or run.execution_start
    if value is None:
        return datetime.datetime.min.replace(tzinfo=datetime.UTC)
    if value.tzinfo is None:
        return value.replace(tzinfo=datetime.UTC)
    return value.astimezone(datetime.UTC)


def _utc_now(value: datetime.datetime | None = None) -> datetime.datetime:
    current = value or datetime.datetime.now(datetime.UTC)
    if current.tzinfo is None:
        return current.replace(tzinfo=datetime.UTC)
    return current.astimezone(datetime.UTC)


def _latest_run(runs: Sequence[JobRun]) -> JobRun | None:
    return max(runs, key=_run_timestamp) if runs else None


def _latest_active_run(runs: Sequence[JobRun]) -> JobRun | None:
    active = [run for run in runs if str(run.status or "").upper() in ACTIVE_RUN_STATUSES]
    return _latest_run(active)


def _public_job_run(run: JobRun | None) -> PublicJobRun | None:
    if run is None or not run.uid:
        return None
    return PublicJobRun(
        uid=run.uid,
        status=str(run.status or "UNKNOWN").upper(),
        execution_start=_iso_datetime(run.execution_start),
        execution_end=_iso_datetime(run.execution_end),
        response_status=run.response_status,
        triggered_by=run.triggered_by,
        commit_hash=run.commit_hash,
    )


class SDKMarketRefreshGateway:
    """Use the deployed SDK session without accepting branch or Job selectors."""

    def find_job(self, code_repository_branch_uid: str) -> Job:
        jobs = Job.filter(name=JOB_NAME)
        matches = [job for job in jobs if job.code_repository_branch_uid == code_repository_branch_uid]
        if not matches:
            raise RefreshConfigurationError(
                "job_not_configured",
                "The tutorial market Job is not configured for this CodeRepositoryBranch.",
            )
        if len(matches) > 1:
            raise RefreshConfigurationError(
                "job_ambiguous",
                "More than one tutorial market Job exists for this CodeRepositoryBranch.",
            )
        if not matches[0].uid:
            raise RefreshConfigurationError(
                "job_uid_missing",
                "The configured tutorial market Job has no public UID.",
            )
        return matches[0]

    def list_runs(self, job_uid: str) -> list[JobRun]:
        return JobRun.filter(job__uid=job_uid)

    def start_run(self, job: Job) -> str:
        result = job.run_job()
        job_run_uid = str(result.get("job_run_uid") or "").strip()
        if not job_run_uid:
            raise RuntimeError("The platform accepted no public JobRun UID.")
        return job_run_uid


class MarketRefreshCoordinator:
    """Single API boundary for automatic and explicit tutorial refreshes."""

    def __init__(
        self,
        gateway: MarketRefreshGateway | None = None,
        *,
        lock: threading.Lock | None = None,
    ) -> None:
        self.gateway = gateway or SDKMarketRefreshGateway()
        self._lock = lock or threading.Lock()

    def request_refresh(
        self,
        frames: Sequence[pd.DataFrame] | None = None,
        *,
        trigger: RefreshTrigger,
        allow_start: bool = True,
        now: datetime.datetime | None = None,
    ) -> RefreshDecision:
        if trigger is RefreshTrigger.QUERY and frames is None:
            raise ValueError("Query-driven refresh requires observed market data.")
        current = _utc_now(now)
        freshness = market_freshness(frames, now=current)
        if trigger is RefreshTrigger.QUERY and freshness.data_state is MarketDataState.FRESH:
            return RefreshDecision(
                data_state=freshness.data_state,
                refresh_state=RefreshState.NOT_NEEDED,
                trigger=trigger,
                message="The published market data is less than one day old.",
                latest_observation_at=freshness.latest_observation_at,
            )

        if not allow_start:
            return RefreshDecision(
                data_state=freshness.data_state,
                refresh_state=RefreshState.READ_ONLY,
                trigger=trigger,
                message="Read-only access. A market operator can update these observations.",
                latest_observation_at=freshness.latest_observation_at,
            )
        branch_uid = runtime_code_repository_branch_uid()
        if branch_uid is None:
            return RefreshDecision(
                data_state=freshness.data_state,
                refresh_state=RefreshState.UNAVAILABLE,
                trigger=trigger,
                message=(
                    "This local API has no deployed CodeRepositoryBranch, so it cannot start a platform "
                    "JobRun. Run scripts/market_pipeline_launcher.py locally instead."
                ),
                latest_observation_at=freshness.latest_observation_at,
                error_code="deployed_branch_required",
            )

        with self._lock:
            try:
                job = self.gateway.find_job(branch_uid)
                runs = self.gateway.list_runs(str(job.uid))
            except RefreshConfigurationError as exc:
                return RefreshDecision(
                    data_state=freshness.data_state,
                    refresh_state=RefreshState.UNAVAILABLE,
                    trigger=trigger,
                    message=str(exc),
                    latest_observation_at=freshness.latest_observation_at,
                    error_code=exc.code,
                )
            except Exception:
                return RefreshDecision(
                    data_state=freshness.data_state,
                    refresh_state=RefreshState.FAILED,
                    trigger=trigger,
                    message="The platform could not inspect the tutorial market Job.",
                    latest_observation_at=freshness.latest_observation_at,
                    error_code="job_inspection_failed",
                )

            active = _latest_active_run(runs)
            if active is not None:
                return RefreshDecision(
                    data_state=freshness.data_state,
                    refresh_state=RefreshState.ALREADY_RUNNING,
                    trigger=trigger,
                    message="A market update is already running, so no duplicate was started.",
                    latest_observation_at=freshness.latest_observation_at,
                    job_run_uid=active.uid,
                    job_run_status=str(active.status or "UNKNOWN").upper(),
                )

            latest = _latest_run(runs)
            if trigger is RefreshTrigger.QUERY and latest is not None:
                status = str(latest.status or "UNKNOWN").upper()
                elapsed = max(
                    datetime.timedelta(),
                    current - _run_timestamp(latest),
                )
                if status == "SUCCEEDED" and elapsed < MARKET_REFRESH_SUCCESS_COOLDOWN:
                    retry_after = max(
                        1,
                        int((MARKET_REFRESH_SUCCESS_COOLDOWN - elapsed).total_seconds()),
                    )
                    return RefreshDecision(
                        data_state=freshness.data_state,
                        refresh_state=RefreshState.RECENTLY_SUCCEEDED,
                        trigger=trigger,
                        message=(
                            "The Job succeeded recently. The latest market observation may still "
                            "be old because the market is closed."
                        ),
                        latest_observation_at=freshness.latest_observation_at,
                        job_run_uid=latest.uid,
                        job_run_status=status,
                        retry_after_seconds=retry_after,
                    )
                if status in FAILED_RUN_STATUSES and elapsed < MARKET_REFRESH_FAILURE_COOLDOWN:
                    retry_after = max(
                        1,
                        int((MARKET_REFRESH_FAILURE_COOLDOWN - elapsed).total_seconds()),
                    )
                    return RefreshDecision(
                        data_state=freshness.data_state,
                        refresh_state=RefreshState.RECENTLY_FAILED,
                        trigger=trigger,
                        message=(
                            "The latest market update failed recently. A short cooldown prevents "
                            "every query from creating another failed run."
                        ),
                        latest_observation_at=freshness.latest_observation_at,
                        job_run_uid=latest.uid,
                        job_run_status=status,
                        retry_after_seconds=retry_after,
                        error_code="recent_job_failure",
                    )

            try:
                job_run_uid = self.gateway.start_run(job)
            except Exception:
                # A concurrent API process may have won the race after our first read.
                # Re-read once; never retry the non-idempotent start request.
                try:
                    active = _latest_active_run(self.gateway.list_runs(str(job.uid)))
                except Exception:
                    active = None
                if active is not None:
                    return RefreshDecision(
                        data_state=freshness.data_state,
                        refresh_state=RefreshState.ALREADY_RUNNING,
                        trigger=trigger,
                        message=(
                            "Another request started the market update first, so this request "
                            "reuses that JobRun."
                        ),
                        latest_observation_at=freshness.latest_observation_at,
                        job_run_uid=active.uid,
                        job_run_status=str(active.status or "UNKNOWN").upper(),
                    )
                return RefreshDecision(
                    data_state=freshness.data_state,
                    refresh_state=RefreshState.FAILED,
                    trigger=trigger,
                    message="The platform could not start the tutorial market Job.",
                    latest_observation_at=freshness.latest_observation_at,
                    error_code="job_start_failed",
                )

            return RefreshDecision(
                data_state=freshness.data_state,
                refresh_state=RefreshState.STARTED,
                trigger=trigger,
                message="The API started the existing tutorial market Job for this branch.",
                latest_observation_at=freshness.latest_observation_at,
                job_run_uid=job_run_uid,
                job_run_status="PENDING",
            )

    def inspect(
        self,
        frames: Sequence[pd.DataFrame] | None = None,
        *,
        now: datetime.datetime | None = None,
    ) -> RefreshInspection:
        freshness = market_freshness(frames, now=now)
        branch_uid = runtime_code_repository_branch_uid()
        if branch_uid is None:
            return RefreshInspection(
                freshness=freshness,
                latest_run=None,
                available=False,
                message="JobRun status is available only from a deployed CodeRepositoryBranch API.",
                error_code="deployed_branch_required",
            )

        try:
            job = self.gateway.find_job(branch_uid)
            latest = _public_job_run(_latest_run(self.gateway.list_runs(str(job.uid))))
        except RefreshConfigurationError as exc:
            return RefreshInspection(
                freshness=freshness,
                latest_run=None,
                available=False,
                message=str(exc),
                error_code=exc.code,
            )
        except Exception:
            return RefreshInspection(
                freshness=freshness,
                latest_run=None,
                available=False,
                message="The platform could not inspect the tutorial market Job.",
                error_code="job_inspection_failed",
            )

        return RefreshInspection(
            freshness=freshness,
            latest_run=latest,
            available=True,
            message=(
                "No JobRun has been created yet."
                if latest is None
                else "This is the latest JobRun for the tutorial market Job on this branch."
            ),
        )

    def inspect_run(
        self,
        frames: Sequence[pd.DataFrame] | None = None,
        *,
        job_run_uid: str,
        now: datetime.datetime | None = None,
    ) -> RefreshInspection:
        """Inspect one public JobRun only when it belongs to this runtime branch's Job."""

        freshness = market_freshness(frames, now=now)
        normalized_uid = str(job_run_uid).strip()
        if not normalized_uid:
            return RefreshInspection(
                freshness=freshness,
                latest_run=None,
                available=False,
                message="A public JobRun UID is required.",
                error_code="job_run_uid_required",
            )

        branch_uid = runtime_code_repository_branch_uid()
        if branch_uid is None:
            return RefreshInspection(
                freshness=freshness,
                latest_run=None,
                available=False,
                message="JobRun streaming is available only from a deployed CodeRepositoryBranch API.",
                error_code="deployed_branch_required",
            )

        try:
            job = self.gateway.find_job(branch_uid)
            matching_run = next(
                (
                    run
                    for run in self.gateway.list_runs(str(job.uid))
                    if str(run.uid or "") == normalized_uid
                ),
                None,
            )
        except RefreshConfigurationError as exc:
            return RefreshInspection(
                freshness=freshness,
                latest_run=None,
                available=False,
                message=str(exc),
                error_code=exc.code,
            )
        except Exception:
            return RefreshInspection(
                freshness=freshness,
                latest_run=None,
                available=False,
                message="The platform could not inspect the requested tutorial JobRun.",
                error_code="job_inspection_failed",
            )

        public_run = _public_job_run(matching_run)
        if public_run is None:
            return RefreshInspection(
                freshness=freshness,
                latest_run=None,
                available=False,
                message="That JobRun does not belong to this branch's tutorial market Job.",
                error_code="job_run_not_found",
            )

        return RefreshInspection(
            freshness=freshness,
            latest_run=public_run,
            available=True,
            message="This is the requested JobRun for the tutorial market Job on this branch.",
        )
