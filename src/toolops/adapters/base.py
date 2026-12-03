"""Adapter contract shared by MCP and CLI backends."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class Observed:
    identity: dict[str, Any]
    protocol: str | None = None
    schemas: dict[str, Any] = field(default_factory=dict)


@dataclass
class InvokeResult:
    output: dict[str, Any]
    observed: dict[str, Any]
    latency_ms: float
    verdict: str | None = None


class Adapter(Protocol):
    async def inspect(self, manifest: dict, binding: dict, timeout_seconds: float) -> Observed: ...

    def check(self, binding: dict, observed: Observed) -> list[str]: ...

    async def invoke(
        self, manifest: dict, binding: dict, input_value: dict, timeout_seconds: float
    ) -> InvokeResult: ...
