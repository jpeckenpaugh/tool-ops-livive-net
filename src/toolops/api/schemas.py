"""Request bodies for the gateway HTTP API. See docs/api.md."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterRequest(_Body):
    manifest: str = Field(min_length=1)


class EvaluateRequest(_Body):
    suite: str | None = None


class ApproveRequest(_Body):
    evaluation_id: str | None = None
    reason: str | None = None


class RejectRequest(_Body):
    reason: str = Field(min_length=1, max_length=2000)


class PromoteRequest(_Body):
    version: str = Field(min_length=1)
    expected_generation: int = Field(ge=0)
    reason: str | None = None


class RollbackRequest(_Body):
    version: str = Field(min_length=1)
    expected_generation: int = Field(ge=0)
    reason: str = Field(min_length=1, max_length=2000)


class InvokeRequest(_Body):
    input: dict[str, Any]
    version: str | None = None


class DiscoverRequest(_Body):
    alias: str = Field(min_length=1)
