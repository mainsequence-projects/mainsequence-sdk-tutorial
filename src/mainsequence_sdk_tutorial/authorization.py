"""Tutorial roles are application policy, not grants on platform resources."""

from __future__ import annotations

import os
import time
from uuid import UUID

import jwt
from fastapi import HTTPException
from mainsequence.client import Secret, User
from pydantic import BaseModel

from .contracts import WATCH_SECRET


class Access(BaseModel):
    roles: list[str] = []
    permissions: list[str] = ["profile.write_self"]
    source: str = "mainsequence_team_membership"
    available: bool = True


def access() -> Access:
    # Never union the acting workload's privileges with the person's.
    person = User.get_requester() or User.get_logged_user()
    try:
        viewer, operator = (
            str(UUID(os.environ[f"TUTORIAL_MARKET_{role}_TEAM"]))
            for role in ("VIEWER", "OPERATOR")
        )
        if viewer == operator:
            raise ValueError("Distinct Teams required")
        memberships = person.in_teams([viewer, operator], max_age_seconds=0)
    except Exception:
        # Invalid configuration, local mode or a platform failure is NOT a negative answer.
        # Do not log SDK exceptions containing request details.
        return Access(available=False)
    result = Access()
    if viewer in memberships or operator in memberships:
        result.roles.append("viewer")
        result.permissions.extend(["market.read", "market.status"])
    if operator in memberships:
        result.roles.append("operator")
        result.permissions.append("market.refresh")
        # Show verified administrators, but never let admin status bypass Teams.
        if person.is_organization_admin:
            result.roles.append("admin")
    return result


def require(permission: str) -> Access:
    result = access()
    if not result.available:
        raise HTTPException(503, detail={"code": "membership_unavailable"})
    if permission not in result.permissions:
        raise HTTPException(403, detail={"code": "permission_denied", "required": permission})
    return result


def _watch_key() -> str:
    try:
        key = Secret.get(name=WATCH_SECRET).value.get_secret_value()
        if len(key) < 32:
            raise ValueError
        return key
    except Exception:
        raise HTTPException(503, detail={"code": "watch_unavailable"}) from None


def watch_proof(subject: str, run: UUID, branch: str, nonce: UUID) -> str:
    return jwt.encode({
        "sub": subject, "aud": "tutorial.market.status", "run": str(run),
        "branch": branch, "nonce": str(nonce), "exp": int(time.time()) + 45,
    }, _watch_key(), algorithm="HS256")


def verify_watch(proof: str, subject: str, run: UUID, branch: str, nonce: UUID) -> bool:
    try:
        claims = jwt.decode(
            proof, _watch_key(), algorithms=["HS256"], audience="tutorial.market.status",
            options={"require": ["exp", "sub", "aud"]},
        )
    except jwt.InvalidTokenError:
        return False
    return (claims.get("sub"), claims.get("run"), claims.get("branch"), claims.get("nonce")) == (
        subject, str(run), branch, str(nonce)
    )
