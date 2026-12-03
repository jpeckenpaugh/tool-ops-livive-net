"""Loaders for operator-owned runtime configuration.

Aliases, CLI profiles and evaluation suites are operator configuration: they are
read from disk at call time so a backend can change without a gateway restart
(monitoring exists because that can happen).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .canonical import sha256_hex
from .errors import BackendUnavailable, InvalidInput, NotFound
from .settings import Settings


class ConfigStore:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    # -- endpoints -------------------------------------------------------
    def endpoints(self) -> dict[str, Any]:
        try:
            return json.loads(self.settings.endpoints_path.read_text("utf-8"))
        except FileNotFoundError as exc:
            raise BackendUnavailable("endpoint configuration is missing") from exc
        except json.JSONDecodeError as exc:
            raise BackendUnavailable("endpoint configuration is invalid") from exc

    def endpoint(self, alias: str) -> dict[str, Any]:
        config = self.endpoints().get(alias)
        if not isinstance(config, dict):
            raise BackendUnavailable(
                "endpoint alias is not configured", detail={"alias": alias}
            )
        resolved = dict(config)
        for key in ("command", "url", "cwd"):
            if isinstance(resolved.get(key), str):
                resolved[key] = self.settings.resolve_fixture_paths(resolved[key])
        resolved["args"] = [
            self.settings.resolve_fixture_paths(arg) for arg in resolved.get("args", [])
        ]
        resolved["env"] = {
            name: self.settings.resolve_fixture_paths(value)
            for name, value in (resolved.get("env") or {}).items()
        }
        if resolved.get("transport") == "stdio" and not resolved.get("command"):
            raise BackendUnavailable("stdio endpoint alias has no command")
        return resolved

    def require_alias(self, alias: str) -> None:
        if alias not in self.endpoints():
            raise InvalidInput(
                "binding references an unconfigured endpoint alias",
                detail={"alias": alias},
            )

    # -- CLI profiles ----------------------------------------------------
    def profile_path(self, name: str) -> Path:
        # Profile names map to files directly; no traversal.
        if not name or "/" in name or "\\" in name or name.startswith("."):
            raise InvalidInput("invalid profile name")
        return self.settings.profiles_dir / f"{name}.json"

    def profile(self, name: str) -> dict[str, Any]:
        path = self.profile_path(name)
        try:
            profile = json.loads(path.read_text("utf-8"))
        except FileNotFoundError as exc:
            raise BackendUnavailable(
                "CLI profile is not installed", detail={"profile": name}
            ) from exc
        except json.JSONDecodeError as exc:
            raise BackendUnavailable("CLI profile is invalid") from exc
        if not isinstance(profile, dict) or profile.get("name") != name:
            raise BackendUnavailable("CLI profile name mismatch")
        return profile

    def profile_digest(self, profile: dict[str, Any]) -> str:
        return sha256_hex(profile)

    # -- evaluation suites ----------------------------------------------
    def suite(self, name: str) -> dict[str, Any]:
        if not name or "/" in name or "\\" in name or name.startswith("."):
            raise InvalidInput("invalid suite name")
        path = self.settings.suites_dir / f"{name}.json"
        try:
            suite = json.loads(path.read_text("utf-8"))
        except FileNotFoundError as exc:
            raise NotFound(
                "evaluation suite is not configured",
                code="unknown_suite",
                detail={"suite": name},
            ) from exc
        except json.JSONDecodeError as exc:
            raise InvalidInput("evaluation suite is invalid") from exc
        if not isinstance(suite, dict) or not isinstance(suite.get("suite_revision"), str):
            raise InvalidInput("evaluation suite must declare suite_revision")
        return suite
