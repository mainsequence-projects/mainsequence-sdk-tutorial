from __future__ import annotations

import datetime
from types import SimpleNamespace

import pandas as pd
import pytest
from mainsequence.client import JobRun

from mainsequence_sdk_tutorial.contracts import CODE_REPOSITORY_NAME, JOB_NAME
from mainsequence_sdk_tutorial.market_refresh import (
    MarketDataState,
    MarketRefreshCoordinator,
    RefreshConfigurationError,
    RefreshState,
    RefreshTrigger,
    SDKMarketRefreshGateway,
    market_freshness,
)

BRANCH_UID = "1e7252f5-1d55-4a63-8be6-9cc5b42ffe7e"
ENVIRONMENT_UID = "00000000-0000-4000-8000-000000000702"
CODE_REPOSITORY_UID = "00000000-0000-4000-8000-000000000701"
BRANCH_NAME = "development"
JOB_UID = "a9a050cd-355a-4ca7-b386-d3d91f067c91"
NOW = datetime.datetime(2026, 8, 18, 12, 0, tzinfo=datetime.UTC)


def _frame(timestamp: datetime.datetime) -> pd.DataFrame:
    index = pd.MultiIndex.from_arrays(
        [
            pd.DatetimeIndex([timestamp], dtype="datetime64[ns, UTC]"),
            ["SPY"],
        ],
        names=["time_index", "asset_identifier"],
    )
    return pd.DataFrame({"value": [1.0]}, index=index)


def _empty_frame() -> pd.DataFrame:
    index = pd.MultiIndex.from_arrays(
        [pd.DatetimeIndex([], dtype="datetime64[ns, UTC]"), []],
        names=["time_index", "asset_identifier"],
    )
    return pd.DataFrame({"value": pd.Series(dtype="float64")}, index=index)


def _run(
    *,
    uid: str = "00000000-0000-4000-8000-000000000901",
    status: str,
    started_at: datetime.datetime,
    ended_at: datetime.datetime | None = None,
) -> JobRun:
    return JobRun(
        uid=uid,
        name=f"tutorial-run-{uid[-4:]}",
        unique_identifier=f"tutorial_run_{uid[-4:]}",
        code_repository_uid=CODE_REPOSITORY_UID,
        code_repository_name=CODE_REPOSITORY_NAME,
        code_repository_branch_uid=BRANCH_UID,
        code_repository_branch_name=BRANCH_NAME,
        organization_environment_uid=ENVIRONMENT_UID,
        job_uid=JOB_UID,
        job_name=JOB_NAME,
        status=status,
        execution_start=started_at,
        execution_end=ended_at,
        triggered_by="manual",
        commit_hash="abc123",
        runtime_image_uid="00000000-0000-4000-8000-000000000801",
        runtime_image_digest=f"sha256:{'a' * 64}",
    )


def test_refresh_uses_the_configured_display_name_and_exact_branch(monkeypatch):
    own = SimpleNamespace(uid=JOB_UID, code_repository_branch_uid=BRANCH_UID)
    other = SimpleNamespace(uid="other-job", code_repository_branch_uid="other-branch")

    def find(*, name):
        assert name == JOB_NAME
        return [other, own]

    monkeypatch.setattr("mainsequence_sdk_tutorial.market_refresh.Job.filter", find)
    assert SDKMarketRefreshGateway().find_job(BRANCH_UID) is own


class FakeGateway:
    def __init__(self, runs: list[JobRun] | None = None) -> None:
        self.runs = list(runs or [])
        self.find_calls = 0
        self.start_calls = 0
        self.job = SimpleNamespace(uid=JOB_UID, code_repository_branch_uid=BRANCH_UID)

    def find_job(self, code_repository_branch_uid: str):
        self.find_calls += 1
        assert code_repository_branch_uid == BRANCH_UID
        return self.job

    def list_runs(self, job_uid: str) -> list[JobRun]:
        assert job_uid == JOB_UID
        return list(self.runs)

    def start_run(self, job) -> str:
        assert job is self.job
        self.start_calls += 1
        return "00000000-0000-4000-8000-000000000999"


def _coordinator(monkeypatch, gateway: FakeGateway) -> MarketRefreshCoordinator:
    monkeypatch.setattr(
        "mainsequence_sdk_tutorial.market_refresh.runtime_code_repository_branch_uid",
        lambda: BRANCH_UID,
    )
    return MarketRefreshCoordinator(gateway=gateway)


def test_freshness_boundary_is_strictly_more_than_one_day() -> None:
    exact_boundary = market_freshness(
        [_frame(NOW - datetime.timedelta(days=1))],
        now=NOW,
    )
    over_boundary = market_freshness(
        [_frame(NOW - datetime.timedelta(days=1, seconds=1))],
        now=NOW,
    )

    assert exact_boundary.data_state is MarketDataState.FRESH
    assert over_boundary.data_state is MarketDataState.STALE
    assert market_freshness([_empty_frame()], now=NOW).data_state is MarketDataState.EMPTY


def test_fresh_query_does_not_contact_the_job_api(monkeypatch) -> None:
    gateway = FakeGateway()
    decision = _coordinator(monkeypatch, gateway).request_refresh(
        [_frame(NOW - datetime.timedelta(hours=12))],
        trigger=RefreshTrigger.QUERY,
        now=NOW,
    )

    assert decision.refresh_state is RefreshState.NOT_NEEDED
    assert gateway.find_calls == 0
    assert gateway.start_calls == 0


def test_job_control_does_not_require_a_market_observation(monkeypatch) -> None:
    run = _run(status="RUNNING", started_at=NOW)
    gateway = FakeGateway()
    coordinator = _coordinator(monkeypatch, gateway)
    decision = coordinator.request_refresh(trigger=RefreshTrigger.MANUAL, now=NOW)
    assert decision.refresh_state is RefreshState.STARTED
    assert decision.data_state is MarketDataState.UNKNOWN
    assert decision.latest_observation_at is None
    assert gateway.start_calls == 1
    gateway.runs = [run]
    repeated = coordinator.request_refresh(trigger=RefreshTrigger.MANUAL, now=NOW)
    assert repeated.refresh_state is RefreshState.ALREADY_RUNNING
    assert repeated.job_run_uid == run.uid
    assert gateway.start_calls == 1
    for inspection in (coordinator.inspect(), coordinator.inspect_run(job_run_uid=run.uid)):
        assert inspection.available
        assert inspection.latest_run.uid == run.uid
        assert inspection.freshness.data_state is MarketDataState.UNKNOWN
        assert inspection.freshness.latest_observation_at is None


def test_unknown_data_cannot_trigger_an_automatic_refresh(monkeypatch) -> None:
    gateway = FakeGateway()
    coordinator = _coordinator(monkeypatch, gateway)
    with pytest.raises(ValueError, match="requires observed market data"):
        coordinator.request_refresh(trigger=RefreshTrigger.QUERY)
    assert gateway.find_calls == gateway.start_calls == 0
    assert market_freshness(None).data_state is MarketDataState.UNKNOWN
    assert market_freshness([]).data_state is MarketDataState.EMPTY


def test_job_control_failures_remain_structured_without_data(monkeypatch) -> None:
    class UnavailableGateway(FakeGateway):
        def list_runs(self, job_uid):
            raise TimeoutError("private transport detail")

    gateway = UnavailableGateway()
    coordinator = _coordinator(monkeypatch, gateway)
    result = coordinator.request_refresh(trigger=RefreshTrigger.MANUAL)
    assert result.refresh_state is RefreshState.FAILED
    assert result.error_code == "job_inspection_failed"
    assert result.data_state is MarketDataState.UNKNOWN
    for result in (coordinator.inspect(), coordinator.inspect_run(job_run_uid="unknown")):
        assert not result.available
        assert result.error_code == "job_inspection_failed"
        assert "private" not in result.message
    assert gateway.start_calls == 0


def test_empty_query_starts_the_existing_job(monkeypatch) -> None:
    gateway = FakeGateway()
    decision = _coordinator(monkeypatch, gateway).request_refresh(
        [_empty_frame()],
        trigger=RefreshTrigger.QUERY,
        now=NOW,
    )

    assert decision.data_state is MarketDataState.EMPTY
    assert decision.refresh_state is RefreshState.STARTED
    assert decision.job_run_status == "PENDING"
    assert gateway.start_calls == 1


def test_active_run_is_reused_instead_of_duplicated(monkeypatch) -> None:
    active = _run(status="RUNNING", started_at=NOW - datetime.timedelta(minutes=2))
    gateway = FakeGateway([active])
    decision = _coordinator(monkeypatch, gateway).request_refresh(
        [_frame(NOW - datetime.timedelta(days=2))],
        trigger=RefreshTrigger.QUERY,
        now=NOW,
    )

    assert decision.refresh_state is RefreshState.ALREADY_RUNNING
    assert decision.job_run_uid == active.uid
    assert gateway.start_calls == 0


def test_recent_success_prevents_weekend_refresh_storm(monkeypatch) -> None:
    recent = _run(
        status="SUCCEEDED",
        started_at=NOW - datetime.timedelta(hours=2),
        ended_at=NOW - datetime.timedelta(hours=1),
    )
    gateway = FakeGateway([recent])
    decision = _coordinator(monkeypatch, gateway).request_refresh(
        [_frame(NOW - datetime.timedelta(days=3))],
        trigger=RefreshTrigger.QUERY,
        now=NOW,
    )

    assert decision.refresh_state is RefreshState.RECENTLY_SUCCEEDED
    assert decision.retry_after_seconds == 23 * 60 * 60
    assert gateway.start_calls == 0


def test_recent_failure_has_short_retry_cooldown(monkeypatch) -> None:
    recent = _run(
        status="FAILED",
        started_at=NOW - datetime.timedelta(minutes=6),
        ended_at=NOW - datetime.timedelta(minutes=5),
    )
    gateway = FakeGateway([recent])
    decision = _coordinator(monkeypatch, gateway).request_refresh(
        [_empty_frame()],
        trigger=RefreshTrigger.QUERY,
        now=NOW,
    )

    assert decision.refresh_state is RefreshState.RECENTLY_FAILED
    assert decision.retry_after_seconds == 5 * 60
    assert decision.error_code == "recent_job_failure"
    assert gateway.start_calls == 0


def test_explicit_api_action_runs_even_when_data_is_fresh(monkeypatch) -> None:
    gateway = FakeGateway()
    decision = _coordinator(monkeypatch, gateway).request_refresh(
        [_frame(NOW - datetime.timedelta(hours=1))],
        trigger=RefreshTrigger.MANUAL,
        now=NOW,
    )

    assert decision.refresh_state is RefreshState.STARTED
    assert gateway.start_calls == 1


def test_local_api_never_attempts_a_remote_run(monkeypatch) -> None:
    gateway = FakeGateway()
    monkeypatch.setattr(
        "mainsequence_sdk_tutorial.market_refresh.runtime_code_repository_branch_uid",
        lambda: None,
    )
    decision = MarketRefreshCoordinator(gateway=gateway).request_refresh(
        [_empty_frame()],
        trigger=RefreshTrigger.QUERY,
        now=NOW,
    )

    assert decision.refresh_state is RefreshState.UNAVAILABLE
    assert decision.error_code == "deployed_branch_required"
    assert gateway.find_calls == 0
    assert gateway.start_calls == 0


def test_missing_branch_job_is_a_configuration_error(monkeypatch) -> None:
    class MissingJobGateway(FakeGateway):
        def find_job(self, code_repository_branch_uid: str):
            raise RefreshConfigurationError(
                "job_not_configured",
                "The tutorial market Job is not configured for this CodeRepositoryBranch.",
            )

    gateway = MissingJobGateway()
    decision = _coordinator(monkeypatch, gateway).request_refresh(
        [_empty_frame()],
        trigger=RefreshTrigger.QUERY,
        now=NOW,
    )

    assert decision.refresh_state is RefreshState.UNAVAILABLE
    assert decision.error_code == "job_not_configured"
    assert gateway.start_calls == 0


def test_ambiguous_start_is_observed_without_retry(monkeypatch) -> None:
    active = _run(status="PENDING", started_at=NOW)

    class ConcurrentGateway(FakeGateway):
        def __init__(self) -> None:
            super().__init__()
            self.list_calls = 0

        def list_runs(self, job_uid: str) -> list[JobRun]:
            self.list_calls += 1
            return [] if self.list_calls == 1 else [active]

        def start_run(self, job) -> str:
            self.start_calls += 1
            raise TimeoutError("ambiguous platform response")

    gateway = ConcurrentGateway()
    decision = _coordinator(monkeypatch, gateway).request_refresh(
        [_empty_frame()],
        trigger=RefreshTrigger.QUERY,
        now=NOW,
    )

    assert decision.refresh_state is RefreshState.ALREADY_RUNNING
    assert decision.job_run_uid == active.uid
    assert gateway.start_calls == 1


def test_status_projection_excludes_internal_trigger_id(monkeypatch) -> None:
    latest = _run(status="SUCCEEDED", started_at=NOW - datetime.timedelta(hours=1))
    latest.triggered_by_id = 77
    inspection = _coordinator(monkeypatch, FakeGateway([latest])).inspect(
        [_frame(NOW - datetime.timedelta(hours=1))],
        now=NOW,
    )

    assert inspection.available is True
    assert inspection.latest_run is not None
    assert inspection.latest_run.as_dict() == {
        "uid": latest.uid,
        "status": "SUCCEEDED",
        "execution_start": "2026-08-18T11:00:00+00:00",
        "execution_end": None,
        "response_status": None,
        "triggered_by": "manual",
        "commit_hash": "abc123",
    }


def test_exact_run_inspection_accepts_only_a_run_from_the_branch_job(monkeypatch) -> None:
    requested = _run(status="RUNNING", started_at=NOW - datetime.timedelta(minutes=2))
    another = _run(
        uid="00000000-0000-4000-8000-000000000902",
        status="SUCCEEDED",
        started_at=NOW - datetime.timedelta(hours=1),
        ended_at=NOW - datetime.timedelta(minutes=30),
    )
    coordinator = _coordinator(monkeypatch, FakeGateway([another, requested]))

    inspection = coordinator.inspect_run(
        [_frame(NOW - datetime.timedelta(hours=1))],
        job_run_uid=str(requested.uid),
        now=NOW,
    )

    assert inspection.available is True
    assert inspection.latest_run is not None
    assert inspection.latest_run.uid == requested.uid
    assert inspection.latest_run.status == "RUNNING"


def test_exact_run_inspection_hides_a_uid_outside_the_branch_job(monkeypatch) -> None:
    coordinator = _coordinator(monkeypatch, FakeGateway([]))

    inspection = coordinator.inspect_run(
        [_frame(NOW - datetime.timedelta(hours=1))],
        job_run_uid="00000000-0000-4000-8000-000000000999",
        now=NOW,
    )

    assert inspection.available is False
    assert inspection.latest_run is None
    assert inspection.error_code == "job_run_not_found"
