"""Bearer-token authentication and role checks.

Tokens live in a JSON map loaded from a runtime file:

    {"<token>": {"principal": "alice", "roles": ["owner"], "scopes": ["fixture.echo"]}}

Roles are ``owner``, ``approver``, ``consumer`` plus the non-API
``demo-console`` role, which only opens the gated demo page. A principal is
never allowed to approve its own registration.
"""

from __future__ import annotations

import hmac
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from .errors import Forbidden, Unauthenticated

ROLES = {"owner", "approver", "consumer", "demo-console"}


@dataclass(frozen=True)
class Principal:
    name: str
    roles: frozenset[str] = field(default_factory=frozenset)
    scopes: frozenset[str] = field(default_factory=frozenset)


class Authenticator:
    def __init__(self, tokens_path: Path) -> None:
        self.tokens_path = tokens_path

    def _tokens(self) -> dict:
        try:
            data = json.loads(self.tokens_path.read_text("utf-8"))
        except (FileNotFoundError, json.JSONDecodeError) as exc:
            raise Unauthenticated("token store is unavailable") from exc
        if not isinstance(data, dict):
            raise Unauthenticated("token store is invalid")
        return data

    def authenticate(self, authorization: str | None) -> Principal:
        if not authorization or not authorization.lower().startswith("bearer "):
            raise Unauthenticated("a bearer token is required")
        presented = authorization.split(" ", 1)[1].strip()
        tokens = self._tokens()
        for token, entry in tokens.items():
            if hmac.compare_digest(token, presented):
                return self._principal(entry)
        raise Unauthenticated("invalid token")

    def _principal(self, entry: object) -> Principal:
        if not isinstance(entry, dict):
            raise Unauthenticated("token entry is invalid")
        principal = entry.get("principal")
        roles = entry.get("roles", [])
        scopes = entry.get("scopes", [])
        if (
            not isinstance(principal, str)
            or not principal
            or not isinstance(roles, list)
            or not isinstance(scopes, list)
            or not set(roles) <= ROLES
            or not all(isinstance(item, str) for item in scopes + roles)
        ):
            raise Unauthenticated("token entry is invalid")
        return Principal(principal, frozenset(roles), frozenset(scopes))


def require_role(principal: Principal, role: str) -> None:
    if role not in principal.roles:
        raise Forbidden(f"role {role} is required")


def require_scopes(principal: Principal, required: Iterable[str], *, version: str | None = None,
                   generation: int | None = None) -> None:
    missing = sorted(set(required) - principal.scopes)
    if missing:
        raise Forbidden(
            "token does not carry the required scopes",
            code="insufficient_scope",
            version=version,
            generation=generation,
            detail={"missing": missing},
        )
