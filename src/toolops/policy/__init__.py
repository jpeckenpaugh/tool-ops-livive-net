"""Policy checks that run before dispatch.

CLI safety is enforced in two places: here (caller-facing denial) and again in
the runner before spawn (defence in depth). A denial must never spawn a process.
"""

from __future__ import annotations

import time
from threading import Lock
from typing import Any

from ..errors import PolicyDenied

POLICY_REVISION = "toolops-policy-1"

VERDICTS = {"favorable", "unfavorable", "neutral"}


class RateLimiter:
    """In-memory sliding window. Single-process gateway only."""

    def __init__(self) -> None:
        self._hits: dict[tuple[str, str], list[float]] = {}
        self._lock = Lock()

    def allow(self, principal: str, tool: str, requests: int, window_seconds: int) -> bool:
        now = time.monotonic()
        key = (principal, tool)
        with self._lock:
            hits = [stamp for stamp in self._hits.get(key, []) if now - stamp < window_seconds]
            if len(hits) >= requests:
                self._hits[key] = hits
                return False
            hits.append(now)
            self._hits[key] = hits
            return True


def _slot_value(profile: dict[str, Any], input_value: dict[str, Any], slot: dict[str, Any]) -> str | None:
    name = slot.get("name")
    if name not in input_value:
        return None
    value = input_value[name]
    if not isinstance(value, str):
        raise PolicyDenied(
            "CLI slot values must be strings", detail={"slot": name}
        )
    allowed = slot.get("allowed")
    if slot.get("type") == "enum":
        if not isinstance(allowed, list) or value not in allowed:
            raise PolicyDenied(
                "argument value is not permitted by the executable profile",
                detail={"slot": name},
            )
    return value


def validate_cli_input(profile: dict[str, Any], input_value: dict[str, Any]) -> None:
    slots = profile.get("args")
    if not isinstance(slots, list) or not slots:
        raise PolicyDenied("executable profile declares no argument slots")
    declared = {slot.get("name") for slot in slots if isinstance(slot, dict)}
    if not set(input_value) <= declared:
        raise PolicyDenied("input contains values with no executable profile slot")
    for slot in slots:
        if not isinstance(slot, dict) or not isinstance(slot.get("name"), str):
            raise PolicyDenied("executable profile is malformed")
        value = _slot_value(profile, input_value, slot)
        if value is None and slot.get("required", False):
            raise PolicyDenied(
                "a required executable slot is missing", detail={"slot": slot["name"]}
            )


def extract_verdict(output: dict[str, Any]) -> str | None:
    verdict = output.get("verdict")
    if isinstance(verdict, str) and verdict in VERDICTS:
        return verdict
    return None
