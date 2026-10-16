"""The tutorial API installs Main Sequence request identity itself.

Since SDK 9.0.6 the application, not the platform launcher, verifies who is calling: it calls
``install_request_identity(app)`` once and routes read the caller with
``User.get_logged_user()``. The launcher refuses to serve an app whose declaration is missing or
disagrees with the deployment. These tests build the API the way the launcher and a laptop do.
"""

from __future__ import annotations

import importlib.util
import json
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace

import jwt
import pytest
import yaml
from cryptography.hazmat.primitives.asymmetric import ed25519
from mainsequence.server.caller_assertions import (
    ASSERTION_HEADER,
    ASSERTION_TYPE,
    CallerAssertionUnavailable,
    CallerAssertionVerifier,
)
from mainsequence.server.fastapi import install_request_identity

from api.tutorial_api import main
from mainsequence_sdk_tutorial.market_refresh import (
    MarketDataState,
    RefreshDecision,
    RefreshState,
    RefreshTrigger,
)

CODE_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = CODE_REPOSITORY_ROOT / ".mainsequence" / "workflows" / "tutorial-releases.yaml"
USER_UID = "8f5d6b54-2f5e-4a8b-bb10-0b17f3f4c123"
OTHER_USER_UID = "9f5d6b54-2f5e-4a8b-bb10-0b17f3f4c123"
RELEASE_UID = "00000000-0000-4000-8000-000000000888"
OTHER_RELEASE_UID = "00000000-0000-4000-8000-000000000999"
ENVIRONMENT_UID = "00000000-0000-4000-8000-000000000777"
ISSUER = "https://platform.example.test"
SIGNING_KEY_ID = "tutorial-test-key"
UNRESOLVED = {"detail": "Authenticated request user could not be resolved."}
INVALID_ASSERTION = {"detail": "Invalid or missing caller assertion."}

# What Main Sequence supplies to a released FastAPI Pod. FASTAPI_PUBLIC_INGRESS carries the
# deployment's public routes; the tutorial workflow declares none.
HOSTED_ENVIRONMENT = {
    "APP_NAME": RELEASE_UID,
    "FASTAPI_PUBLIC_BASE_URL": f"https://{RELEASE_UID}.fapi.example.test",
    "MAINSEQUENCE_CALLER_AUTH_MODE": "assertion",
    "MAINSEQUENCE_CALLER_ASSERTION_ISSUER": ISSUER,
    "MAINSEQUENCE_CALLER_ASSERTION_JWKS_URL": f"{ISSUER}/api/v1/fastapi/caller-keys/",
    "MAINSEQUENCE_ORGANIZATION_ENVIRONMENT_UID": ENVIRONMENT_UID,
    "FASTAPI_PUBLIC_INGRESS": "[]",
}


def _build_api(monkeypatch, environment: dict[str, str]) -> ModuleType:
    """Create the API again, as a launcher importing api/tutorial_api/main.py would."""

    for name in HOSTED_ENVIRONMENT:
        monkeypatch.delenv(name, raising=False)
    for name, value in environment.items():
        monkeypatch.setenv(name, value)
    spec = importlib.util.spec_from_file_location("tutorial_api_under_test", main.__file__)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PlatformSigner:
    """Signs caller assertions the way Main Sequence does for one release and Environment."""

    def __init__(self) -> None:
        self.key = ed25519.Ed25519PrivateKey.generate()
        public = jwt.algorithms.OKPAlgorithm.to_jwk(self.key.public_key(), as_dict=True)
        self.public_keys = {
            "keys": [
                {
                    "kid": SIGNING_KEY_ID,
                    "alg": "EdDSA",
                    "use": "sig",
                    "kty": "OKP",
                    "crv": "Ed25519",
                    "x": public["x"],
                }
            ]
        }
        self.available = True

    def fetch_public_keys(self) -> dict:
        if not self.available:
            raise ConnectionError("The platform's public-key endpoint did not answer.")
        return self.public_keys

    def assertion(self, *, signing_key: ed25519.Ed25519PrivateKey | None = None, **changes) -> str:
        now = int(time.time())
        claims = {
            "iss": ISSUER,
            "aud": f"urn:mainsequence:fapi:{RELEASE_UID}",
            "sub": USER_UID,
            "is_organization_admin": False,
            "resource_release_uid": RELEASE_UID,
            "organization_environment_uid": ENVIRONMENT_UID,
            "iat": now,
            "nbf": now,
            "exp": now + 120,
            **changes,
        }
        return jwt.encode(
            claims,
            signing_key or self.key,
            algorithm="EdDSA",
            headers={"kid": SIGNING_KEY_ID, "typ": ASSERTION_TYPE},
        )


@pytest.fixture
def platform_signer(monkeypatch) -> PlatformSigner:
    """Serve the release's caller-assertion public keys from memory instead of the network."""

    signer = PlatformSigner()
    from_environment = CallerAssertionVerifier.from_environment
    monkeypatch.setattr(
        CallerAssertionVerifier,
        "from_environment",
        lambda **_: from_environment(fetch_jwks=signer.fetch_public_keys),
    )
    return signer


@pytest.fixture
def hosted_api(monkeypatch, platform_signer) -> ModuleType:
    return _build_api(monkeypatch, HOSTED_ENVIRONMENT)


def _refuse_profile_reads(monkeypatch, api: ModuleType) -> None:
    def _reached(_user_uid):
        pytest.fail("A request without a verified caller reached the route.")

    monkeypatch.setattr(api, "read_user_profile", _reached)


def _http_operations(app) -> list[tuple[str, str]]:
    return sorted(
        (method, route.path)
        for route in app.routes
        if hasattr(route, "methods")
        for method in (route.methods or {"GET", "POST", "PUT", "PATCH", "DELETE"}) - {"HEAD"}
    )


# The declaration the launcher checks before serving


def test_mcp_keeps_verified_caller_and_requester_distinct(hosted_api, platform_signer, monkeypatch):
    from starlette.testclient import TestClient

    from mainsequence_sdk_tutorial import tutorial_mcp

    monkeypatch.setattr(tutorial_mcp, "deployment_context", lambda: {"repository_branch": "development"})
    assertion = platform_signer.assertion(requester={
        "sub": OTHER_USER_UID, "is_organization_admin": False,
    })
    with TestClient(hosted_api.app) as client:
        response = client.post("/mcp", headers={
            ASSERTION_HEADER: assertion, "Accept": "application/json, text/event-stream",
        }, json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
            "name": "get_access_context", "arguments": {},
        }})
    assert response.status_code == 200
    result = response.json()["result"]
    assert not result.get("isError")
    context = json.loads(result["content"][0]["text"])
    assert context["caller_uid"] == USER_UID
    assert context["requester_uid"] == OTHER_USER_UID


def test_the_api_installs_request_identity_exactly_once(monkeypatch) -> None:
    identity_layers = [
        middleware
        for middleware in main.app.user_middleware
        if middleware.cls.__module__ == "mainsequence.server.fastapi"
    ]

    assert len(identity_layers) == 1
    with pytest.raises(RuntimeError, match="already installed"):
        install_request_identity(main.app)

    # Creating the application again, as a test or a second import does, installs it once
    # on that new application instead of failing.
    first, second = _build_api(monkeypatch, {}), _build_api(monkeypatch, {})
    assert first.app is not second.app
    assert first.app.state.mainsequence_request_identity["installed"] is True
    assert second.app.state.mainsequence_request_identity["installed"] is True


def test_local_run_declares_local_mode(monkeypatch) -> None:
    expected = {"installed": True, "mode": "local", "public_ingress": ()}

    assert main.app.state.mainsequence_request_identity == expected
    assert _build_api(monkeypatch, {}).app.state.mainsequence_request_identity == expected


def test_released_runtime_declares_assertion_mode(hosted_api) -> None:
    assert hosted_api.app.state.mainsequence_request_identity == {
        "installed": True,
        "mode": "assertion",
        "public_ingress": (),
    }


def test_deployment_markers_alone_select_assertion_mode(monkeypatch, platform_signer) -> None:
    environment = dict(HOSTED_ENVIRONMENT)
    del environment["MAINSEQUENCE_CALLER_AUTH_MODE"]

    api = _build_api(monkeypatch, environment)

    assert api.app.state.mainsequence_request_identity["mode"] == "assertion"


@pytest.mark.parametrize(
    ("declared", "expected"),
    [
        ("[]", ()),
        ('[{"method": "GET", "path": "/health"}]', (("GET", "/health"),)),
    ],
)
def test_public_ingress_mirrors_the_deployment_declaration(
    monkeypatch,
    platform_signer,
    declared,
    expected,
) -> None:
    api = _build_api(monkeypatch, {**HOSTED_ENVIRONMENT, "FASTAPI_PUBLIC_INGRESS": declared})

    assert api.app.state.mainsequence_request_identity["public_ingress"] == expected


def test_the_workflow_declares_no_public_route() -> None:
    document = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
    release = next(resource for resource in document["resources"] if resource["kind"] == "fastapi")

    assert release["spec"]["source_path"] == "api/tutorial_api/main.py"
    assert release["spec"].get("public_ingress", []) == []


def test_a_released_runtime_cannot_be_switched_to_local_mode(monkeypatch, platform_signer) -> None:
    with pytest.raises(RuntimeError, match="mode"):
        _build_api(monkeypatch, {**HOSTED_ENVIRONMENT, "MAINSEQUENCE_CALLER_AUTH_MODE": "local"})


def test_incomplete_release_trust_configuration_stops_startup(monkeypatch, platform_signer) -> None:
    environment = dict(HOSTED_ENVIRONMENT)
    del environment["MAINSEQUENCE_CALLER_ASSERTION_JWKS_URL"]

    with pytest.raises(CallerAssertionUnavailable):
        _build_api(monkeypatch, environment)


# Released runtime: the caller assertion signed by Main Sequence


def test_released_routes_see_the_caller_the_platform_signed(
    monkeypatch,
    hosted_api,
    platform_signer,
    http_request,
) -> None:
    profile_reads: list[str] = []
    monkeypatch.setattr(hosted_api, "read_user_profile", profile_reads.append)

    response = http_request(
        hosted_api.app,
        method="GET",
        path="/me/",
        headers={
            ASSERTION_HEADER: platform_signer.assertion(),
            # Identity headers are never proof; they cannot replace or rename the signed caller.
            "X-User-UID": OTHER_USER_UID,
            "X-Username": "spoofed",
        },
    )

    assert response.status == 200
    assert response.json()["identity"] == {
        "uid": USER_UID,
        "username": None,
        "source": "Main Sequence authenticated request context",
    }
    assert profile_reads == [USER_UID]


def test_released_refresh_records_the_signed_caller(
    monkeypatch,
    hosted_api,
    platform_signer,
    http_request,
) -> None:
    started = RefreshDecision(
        data_state=MarketDataState.STALE,
        refresh_state=RefreshState.STARTED,
        trigger=RefreshTrigger.MANUAL,
        message="The API started the existing tutorial market Job for this branch.",
        latest_observation_at="2026-07-17T00:00:00+00:00",
        job_run_uid="00000000-0000-4000-8000-000000000555",
        job_run_status="PENDING",
    )
    monkeypatch.setattr(hosted_api, "_all_market_frames", lambda: (object(), object()))
    monkeypatch.setattr(hosted_api, "_repository_branch", lambda: "main")
    monkeypatch.setattr(
        hosted_api,
        "market_refresh_coordinator",
        SimpleNamespace(request_refresh=lambda *_args, **_kwargs: started),
    )

    response = http_request(
        hosted_api.app,
        method="POST",
        path="/market/refresh",
        headers={ASSERTION_HEADER: platform_signer.assertion()},
    )

    assert response.status == 200
    assert response.json()["requested_by"] == {"uid": USER_UID, "username": None}


@pytest.mark.parametrize(
    "case",
    [
        "missing",
        "malformed",
        "expired",
        "other_release",
        "other_environment",
        "forged_signature",
        "uid_header_only",
        "numeric_user_id",
        "retired_caller_team_claim",
        "retired_requester_team_claim",
    ],
)
def test_released_routes_reject_a_missing_or_invalid_caller(
    monkeypatch,
    hosted_api,
    platform_signer,
    http_request,
    case,
) -> None:
    _refuse_profile_reads(monkeypatch, hosted_api)
    now = int(time.time())
    headers = {
        "missing": {},
        "malformed": {ASSERTION_HEADER: "not-a-signed-assertion"},
        "expired": {
            ASSERTION_HEADER: platform_signer.assertion(iat=now - 600, nbf=now - 600, exp=now - 360)
        },
        "other_release": {
            ASSERTION_HEADER: platform_signer.assertion(
                aud=f"urn:mainsequence:fapi:{OTHER_RELEASE_UID}",
                resource_release_uid=OTHER_RELEASE_UID,
            )
        },
        "other_environment": {
            ASSERTION_HEADER: platform_signer.assertion(
                organization_environment_uid=OTHER_RELEASE_UID
            )
        },
        "forged_signature": {
            ASSERTION_HEADER: platform_signer.assertion(
                signing_key=ed25519.Ed25519PrivateKey.generate()
            )
        },
        "uid_header_only": {"X-User-UID": USER_UID, "X-Username": "jose"},
        "numeric_user_id": {ASSERTION_HEADER: platform_signer.assertion(), "X-User-ID": "42"},
        "retired_caller_team_claim": {
            ASSERTION_HEADER: platform_signer.assertion(team_uids=[])
        },
        "retired_requester_team_claim": {
            ASSERTION_HEADER: platform_signer.assertion(requester={
                "sub": OTHER_USER_UID, "is_organization_admin": False, "team_uids": [],
            })
        },
    }[case]

    response = http_request(hosted_api.app, method="GET", path="/me/", headers=headers)

    assert response.status == 401


def test_released_routes_fail_closed_when_platform_keys_are_unavailable(
    monkeypatch,
    hosted_api,
    platform_signer,
    http_request,
) -> None:
    _refuse_profile_reads(monkeypatch, hosted_api)
    platform_signer.available = False

    response = http_request(
        hosted_api.app,
        method="GET",
        path="/me/",
        headers={ASSERTION_HEADER: platform_signer.assertion()},
    )

    assert response.status == 503
    assert response.json() == {"detail": "Caller authentication is unavailable."}


def test_released_websocket_keeps_the_gateway_identity_contract(
    hosted_api,
    websocket_session,
    monkeypatch,
) -> None:
    monkeypatch.setattr(hosted_api, "_repository_branch", lambda: "main")

    messages = websocket_session(
        hosted_api.app,
        path="/ws/random-walk",
        headers={"X-User-UID": USER_UID, "X-Username": "jose"},
        commands=[{"action": "stop"}],
    )
    events = [json.loads(message["text"]) for message in messages if "text" in message]

    assert [event["event"] for event in events] == ["random_walk.ready", "random_walk.stopped"]
    assert events[0]["viewer"] == {"uid": USER_UID, "username": "jose"}


# Local run: the request's own Bearer token, validated by the platform


def test_local_routes_resolve_the_caller_from_the_request_token(
    monkeypatch,
    local_platform,
    http_request,
) -> None:
    profile_reads: list[str] = []
    monkeypatch.setattr(main, "read_user_profile", profile_reads.append)
    monkeypatch.setenv("MAINSEQUENCE_ACCESS_TOKEN", "the-api-process-own-session")

    response = http_request(
        main.app,
        method="GET",
        path="/me/",
        headers={"Authorization": local_platform.authorization},
    )

    assert response.status == 200
    assert response.json()["identity"] == {
        "uid": USER_UID,
        "username": "jose",
        "source": "Main Sequence authenticated request context",
    }
    assert profile_reads == [USER_UID]
    # The platform was asked about the caller's token, never about the API's own session.
    assert local_platform.received_authorizations == [local_platform.authorization]


@pytest.mark.parametrize(
    "authorization",
    [None, "Bearer revoked-or-invented-token", "Basic dXNlcjpwYXNzd29yZA==", "Bearer "],
)
def test_local_routes_reject_a_missing_or_invalid_token(
    monkeypatch,
    local_platform,
    http_request,
    authorization,
) -> None:
    _refuse_profile_reads(monkeypatch, main)
    # The API's own SDK session is never used as the caller.
    monkeypatch.setenv("MAINSEQUENCE_ACCESS_TOKEN", "the-api-process-own-session")
    headers = {} if authorization is None else {"Authorization": authorization}

    response = http_request(main.app, method="GET", path="/me/", headers=headers)

    assert response.status == 401
    assert response.json() == UNRESOLVED


def test_local_identity_headers_cannot_switch_or_rename_the_caller(
    monkeypatch,
    local_platform,
    http_request,
) -> None:
    monkeypatch.setattr(main, "read_user_profile", lambda _user_uid: None)

    renamed = http_request(
        main.app,
        method="GET",
        path="/me/",
        headers={"Authorization": local_platform.authorization, "X-Username": "spoofed"},
    )
    _refuse_profile_reads(monkeypatch, main)
    switched = http_request(
        main.app,
        method="GET",
        path="/me/",
        headers={"Authorization": local_platform.authorization, "X-User-UID": OTHER_USER_UID},
    )

    assert renamed.status == 200
    assert renamed.json()["identity"]["username"] == "jose"
    assert switched.status == 401
    assert switched.json() == {"detail": "Conflicting authenticated identity."}


def test_local_routes_fail_closed_when_the_platform_cannot_answer(
    monkeypatch,
    local_platform,
    http_request,
) -> None:
    _refuse_profile_reads(monkeypatch, main)
    local_platform.available = False

    response = http_request(
        main.app,
        method="GET",
        path="/me/",
        headers={"Authorization": local_platform.authorization},
    )

    assert response.status == 503
    assert response.json() == {"detail": "Caller authentication is unavailable."}


# Every route, in both modes, needs a caller: the deployment declares no public route


@pytest.mark.parametrize(("method", "path"), _http_operations(main.app))
def test_every_http_route_requires_a_caller(
    monkeypatch,
    hosted_api,
    http_request,
    method,
    path,
) -> None:
    local = http_request(main.app, method=method, path=path)
    released = http_request(hosted_api.app, method=method, path=path)

    assert (local.status, local.json()) == (401, UNRESOLVED)
    assert (released.status, released.json()) == (401, INVALID_ASSERTION)


def test_the_operations_under_test_include_the_api_and_its_documentation() -> None:
    operations = _http_operations(main.app)

    assert ("GET", "/me/") in operations
    assert ("PUT", "/me/profile") in operations
    assert ("POST", "/market/refresh") in operations
    assert ("POST", "/mcp") in operations
    assert ("GET", "/.well-known/command-center/connection-contract") in operations
    assert ("GET", "/openapi.json") in operations
    assert ("GET", "/docs") in operations


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"X-User-UID": "not-a-uuid"},
        {"X-User-UID": USER_UID, "X-User-ID": "42"},
    ],
)
def test_websockets_without_a_gateway_identity_never_reach_the_route(
    websocket_session,
    headers,
) -> None:
    messages = websocket_session(main.app, path="/ws/random-walk", headers=headers)

    assert messages == [{"type": "websocket.close", "code": 1008}]


def test_a_local_browser_can_read_why_a_request_without_a_token_failed(http_request) -> None:
    origin = "http://localhost:5173"

    preflight = http_request(
        main.app,
        method="OPTIONS",
        path="/.well-known/command-center/connection-contract",
        headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
    )
    discovery = http_request(
        main.app,
        method="GET",
        path="/.well-known/command-center/connection-contract",
        headers={"Origin": origin},
    )

    assert preflight.status == 200
    assert discovery.status == 401
    assert discovery.headers["access-control-allow-origin"] == origin
    assert discovery.json() == UNRESOLVED
