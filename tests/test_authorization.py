from uuid import uuid4

import pytest
from fastapi import HTTPException
from mainsequence.client import RequestUserIdentity, User

from api.tutorial_api import main
from mainsequence_sdk_tutorial import authorization as auth
from mainsequence_sdk_tutorial.market_refresh import MarketRefreshCoordinator, RefreshTrigger


@pytest.mark.parametrize("role,read,refresh", [
    ("none", False, False), ("viewer", True, False), ("operator", True, True),
])
def test_role_matrix(monkeypatch, operator, role, read, refresh):
    caller = RequestUserIdentity(uid=str(uuid4()), is_organization_admin=True)
    requester = RequestUserIdentity(uid=str(uuid4()))
    monkeypatch.setattr(User, "get_logged_user", lambda: caller)
    monkeypatch.setattr(User, "get_requester", lambda: requester)
    calls = []

    def memberships(self, teams, *, max_age_seconds):
        calls.append((self.uid, max_age_seconds))
        return {"none": set(), "viewer": {teams[0]}, "operator": {teams[1]}}[role]

    monkeypatch.setattr(RequestUserIdentity, "in_teams", memberships)
    result = auth.access()
    assert result.available
    assert ("market.read" in result.permissions) == read
    assert ("market.status" in result.permissions) == read
    assert ("market.refresh" in result.permissions) == refresh
    assert calls == [(requester.uid, 0)]


def test_revocation_and_lookup_failure_never_start_job(monkeypatch, operator, local_platform, http_request):
    answers = iter(["viewer", "none", "failure"])

    def memberships(self, teams, **kwargs):
        role = next(answers)
        if role == "failure":
            raise RuntimeError("unavailable")
        return {teams[0]} if role == "viewer" else set()

    monkeypatch.setattr(RequestUserIdentity, "in_teams", memberships)
    monkeypatch.setattr(main.market_refresh_coordinator, "request_refresh", lambda **kw: pytest.fail())
    for method, path, status in [
        ("POST", "/market/refresh", 403),
        ("GET", "/market/latest", 403),
        ("GET", "/market/refresh/status", 503),
    ]:
        response = http_request(main.app, method=method, path=path,
                                headers={"Authorization": local_platform.authorization})
        assert response.status == status


def test_empty_read_does_not_inspect_or_start_a_job(monkeypatch):
    monkeypatch.setattr("mainsequence_sdk_tutorial.market_refresh.runtime_code_repository_branch_uid",
                        lambda: pytest.fail())
    result = MarketRefreshCoordinator().request_refresh([], trigger=RefreshTrigger.QUERY,
                                                        allow_start=False)
    assert result.refresh_state == "read_only"
    assert result.data_state == "empty"


def test_watch_proof_is_specific_to_one_socket_user_run_and_branch(monkeypatch):
    monkeypatch.setattr(auth, "_watch_key", lambda: "unit-test-key" * 4)
    args = (str(uuid4()), uuid4(), "development", uuid4())
    proof = auth.watch_proof(*args)
    assert auth.verify_watch(proof, *args)
    for index, wrong in enumerate((str(uuid4()), uuid4(), "main", uuid4())):
        bad = list(args)
        bad[index] = wrong
        assert not auth.verify_watch(proof, *bad)
    monkeypatch.setattr(auth.time, "time", lambda: 1)
    assert not auth.verify_watch(auth.watch_proof(*args), *args)


def test_wrong_socket_proof_never_inspects_job(monkeypatch, websocket_session):
    monkeypatch.setattr(auth, "_watch_key", lambda: "unit-test-key" * 4)
    monkeypatch.setattr(main, "_repository_branch", lambda: "main")
    monkeypatch.setattr(main, "_inspect_market_refresh_run", lambda *_: pytest.fail())
    events = websocket_session(main.app, path=f"/ws/market-refresh/{uuid4()}",
                               headers={"X-User-UID": str(uuid4())}, commands=[{"proof": "bad"}])
    assert len(events) == 3
    assert "watch.challenge" in events[1]["text"]
    assert events[-1]["code"] == 1008


def test_missing_configuration_denies_even_admin(monkeypatch):
    monkeypatch.delenv("TUTORIAL_MARKET_VIEWER_TEAM", raising=False)
    monkeypatch.setattr(User, "get_logged_user",
                        lambda: RequestUserIdentity(uid=str(uuid4()), is_organization_admin=True))
    monkeypatch.setattr(User, "get_requester", lambda: None)
    with pytest.raises(HTTPException) as exc:
        auth.require("market.refresh")
    assert exc.value.status_code == 503
