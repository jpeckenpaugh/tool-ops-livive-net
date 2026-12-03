"""Stable, caller-facing error codes and the exception used to raise them."""

from __future__ import annotations


class ToolOpsError(Exception):
    status: int = 500
    code: str = "internal_error"

    def __init__(
        self,
        message: str = "",
        *,
        code: str | None = None,
        status: int | None = None,
        version: str | None = None,
        generation: int | None = None,
        detail: dict | None = None,
    ) -> None:
        super().__init__(message or self.code)
        self.message = message or self.code
        if code is not None:
            self.code = code
        if status is not None:
            self.status = status
        self.version = version
        self.generation = generation
        self.detail = detail or {}
        self.request_id: str | None = None

    def envelope(self, request_id: str | None = None) -> dict:
        request_id = request_id or self.request_id
        err: dict = {"code": self.code, "message": self.message}
        if request_id:
            err["request_id"] = request_id
        if self.version is not None:
            err["version"] = self.version
        if self.generation is not None:
            err["generation"] = self.generation
        if self.detail:
            err["detail"] = self.detail
        return {"error": err}


class Unauthenticated(ToolOpsError):
    status = 401
    code = "unauthenticated"


class Forbidden(ToolOpsError):
    status = 403
    code = "forbidden"


class PolicyDenied(ToolOpsError):
    status = 403
    code = "policy_denied"


class NotFound(ToolOpsError):
    status = 404
    code = "not_found"


class UnknownTool(ToolOpsError):
    status = 404
    code = "unknown_tool"


class UnknownVersion(ToolOpsError):
    status = 404
    code = "unknown_version"


class Conflict(ToolOpsError):
    status = 409
    code = "conflict"


class InactiveVersionPin(Conflict):
    code = "inactive_version_pin"


class NoActiveBinding(Conflict):
    code = "no_active_binding"


class StaleGeneration(Conflict):
    code = "stale_generation"


class InvalidInput(ToolOpsError):
    status = 422
    code = "invalid_input"


class QuotaExceeded(ToolOpsError):
    status = 429
    code = "quota_exceeded"


class BackendInvalidOutput(ToolOpsError):
    status = 502
    code = "backend_invalid_output"


class BackendUnavailable(ToolOpsError):
    status = 503
    code = "backend_unavailable"


class DeadlineExceeded(ToolOpsError):
    status = 504
    code = "deadline_exceeded"
