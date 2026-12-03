"""Gateway HTTP routes. Route table is fixed by PM ruling R-06.1 (docs/api.md)."""

from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any

from fastapi import APIRouter, Header, Request
from fastapi.responses import JSONResponse, PlainTextResponse

from ..auth import Principal, require_role, require_scopes
from ..config import ConfigStore
from ..errors import (
    BackendUnavailable,
    Conflict,
    Forbidden,
    InactiveVersionPin,
    InvalidInput,
    NoActiveBinding,
    QuotaExceeded,
    StaleGeneration,
    ToolOpsError,
    UnknownTool,
    UnknownVersion,
)
from ..evals.worker import validate_input
from ..manifest import parse_manifest
from ..monitoring import render_metrics
from ..policy import POLICY_REVISION, extract_verdict
from ..registry.store import Registry
from .schemas import (
    ApproveRequest,
    DiscoverRequest,
    EvaluateRequest,
    InvokeRequest,
    PromoteRequest,
    RegisterRequest,
    RejectRequest,
    RollbackRequest,
)

router = APIRouter()


class Deps:
    def __init__(
        self,
        *,
        registry: Registry,
        config: ConfigStore,
        adapters: dict[str, Any],
        evaluator: Any,
        authenticator: Any,
        audit: Any,
        limiter: Any,
    ) -> None:
        self.registry = registry
        self.config = config
        self.adapters = adapters
        self.evaluator = evaluator
        self.authenticator = authenticator
        self.audit = audit
        self.limiter = limiter


def _deps(request: Request) -> Deps:
    return request.app.state.deps


def _principal(request: Request, authorization: str | None) -> Principal:
    return _deps(request).authenticator.authenticate(authorization)



def _version_or_404(registry: Registry, name: str, version: str) -> dict:
    row = registry.get_version(name, version)
    if row is None:
        raise UnknownVersion("version is not registered", version=version)
    return row


def _suite_for(tool: str, requested: str | None) -> str:
    return requested or tool


# --------------------------------------------------------------------------
# observation
# --------------------------------------------------------------------------
@router.get("/healthz")
def healthz(request: Request) -> dict:
    _deps(request).registry.db.connection.execute("SELECT 1").fetchone()
    return {"status": "ok"}


@router.get("/metrics")
def metrics(request: Request) -> PlainTextResponse:
    return PlainTextResponse(
        render_metrics(_deps(request).registry),
        media_type="text/plain; version=0.0.4",
    )


# --------------------------------------------------------------------------
# discovery and registration
# --------------------------------------------------------------------------
@router.post("/discover")
async def discover(request: Request, body: DiscoverRequest, authorization: str | None = Header(None)) -> dict:
    deps = _deps(request)
    principal = _principal(request, authorization)
    require_role(principal, "owner")
    adapter = deps.adapters["mcp"]
    return await adapter.discover(body.alias)


@router.post("/tools/{name}/versions", status_code=201)
async def register(
    request: Request,
    name: str,
    body: RegisterRequest,
    authorization: str | None = Header(None),
) -> dict:
    deps = _deps(request)
    principal = _principal(request, authorization)
    require_role(principal, "owner")
    manifest = parse_manifest(body.manifest)
    if manifest.name != name:
        raise InvalidInput("path name does not match the manifest name")
    binding = manifest.binding
    if binding.mcp is not None:
        deps.config.require_alias(binding.mcp.endpoint)
    if binding.cli is not None:
        profile = deps.config.profile(binding.cli.profile)
        digest = deps.config.profile_digest(profile)
        if digest != binding.cli.profile_digest:
            raise InvalidInput(
                "binding profile digest does not match the installed profile",
                detail={"installed_digest": digest},
            )
        if profile.get("revision") != binding.cli.profile_revision:
            raise InvalidInput("binding profile revision does not match the installed profile")
    row = deps.registry.register(
        name=manifest.name,
        version=manifest.version,
        digest=manifest.digest(),
        manifest_json=manifest.model_dump(mode="json"),
        owner=manifest.owner,
    )
    return {
        "name": row["name"],
        "version": row["version"],
        "digest": row["digest"],
        "owner": row["owner"],
        "status": row["status"],
    }


@router.get("/tools/{name}")
def inspect_tool(request: Request, name: str, authorization: str | None = Header(None)) -> dict:
    deps = _deps(request)
    principal = _principal(request, authorization)
    require_role(principal, "consumer")
    if not deps.registry.tool_exists(name):
        raise UnknownTool("tool is not registered")
    pointer = deps.registry.pointer(name)
    active = None
    if pointer is not None:
        row = deps.registry.get_version(name, pointer["version"])
        if row is not None:
            manifest = row["manifest"]
            active = {
                "version": pointer["version"],
                "generation": pointer["generation"],
                "digest": row["digest"],
                "description": manifest["description"],
                "side_effects": manifest["side_effects"],
                "scopes": manifest["scopes"],
                "input_schema": manifest["input_schema"],
                "output_schema": manifest["output_schema"],
            }
    return {"name": name, "active": active}


@router.get("/tools/{name}/versions/{version}")
def inspect_version(
    request: Request,
    name: str,
    version: str,
    authorization: str | None = Header(None),
) -> dict:
    deps = _deps(request)
    principal = _principal(request, authorization)
    require_role(principal, "owner")
    if not deps.registry.tool_exists(name):
        raise UnknownTool("tool is not registered")
    row = _version_or_404(deps.registry, name, version)
    pointer = deps.registry.pointer(name)
    return {
        "name": row["name"],
        "version": row["version"],
        "digest": row["digest"],
        "owner": row["owner"],
        "status": row["status"],
        "manifest": row["manifest"],
        "evidence": deps.registry.evidence_for(name, version),
        "approvals": deps.registry.approvals_for(name, version),
        "active": {
            "version": pointer["version"],
            "generation": pointer["generation"],
        }
        if pointer
        else None,
        "drift": deps.registry.drift_for(name),
    }


# --------------------------------------------------------------------------
# evaluation, approval, routing
# --------------------------------------------------------------------------
@router.post("/tools/{name}/versions/{version}/evaluate")
async def evaluate(
    request: Request,
    name: str,
    version: str,
    body: EvaluateRequest,
    authorization: str | None = Header(None),
) -> dict:
    deps = _deps(request)
    principal = _principal(request, authorization)
    require_role(principal, "owner")
    if not deps.registry.tool_exists(name):
        raise UnknownTool("tool is not registered")
    row = _version_or_404(deps.registry, name, version)
    evidence = await deps.evaluator.evaluate(row, _suite_for(name, body.suite))
    return {
        "run_id": evidence["id"],
        "name": name,
        "version": version,
        "status": evidence["status"],
        "suite_revision": evidence["suite_revision"],
        "checks": evidence["details"]["checks"],
        "digest": evidence["manifest_digest"],
    }


@router.post("/tools/{name}/versions/{version}/approve")
async def approve(
    request: Request,
    name: str,
    version: str,
    body: ApproveRequest,
    authorization: str | None = Header(None),
) -> dict:
    deps = _deps(request)
    principal = _principal(request, authorization)
    require_role(principal, "approver")
    if not deps.registry.tool_exists(name):
        raise UnknownTool("tool is not registered")
    row = _version_or_404(deps.registry, name, version)
    manifest = row["manifest"]
    if principal.name == manifest["owner"]:
        raise Conflict("a principal cannot approve its own registration", code="self_approval")
    approvers = manifest["approval"].get("approvers") or []
    if approvers and principal.name not in approvers:
        raise Forbidden(
            "principal is not an approver for this tool", code="not_an_approver"
        )
    if row["status"] not in {"evaluated", "approved"}:
        raise Conflict("version has no passing evaluation to approve", code="not_evaluated")
    if body.evaluation_id:
        evidence = deps.registry.get_evidence(body.evaluation_id)
        if (
            evidence is None
            or evidence["kind"] != "evaluation"
            or evidence["status"] != "passed"
            or evidence["manifest_digest"] != row["digest"]
        ):
            raise Conflict("evaluation does not support this manifest", code="evidence_mismatch")
    else:
        evidence = deps.registry.latest_passing_evaluation(name, version, row["digest"])
        if evidence is None:
            raise Conflict("version has no passing evaluation", code="not_evaluated")
    approval = deps.registry.add_approval(
        name=name,
        version=version,
        evidence_id=evidence["id"],
        actor=principal.name,
        decision="approved",
        reason=body.reason or "",
    )
    return {
        "name": name,
        "version": version,
        "status": "approved",
        "approval_id": approval["id"],
        "evaluation_id": evidence["id"],
    }


@router.post("/tools/{name}/versions/{version}/reject")
def reject(
    request: Request,
    name: str,
    version: str,
    body: RejectRequest,
    authorization: str | None = Header(None),
) -> dict:
    deps = _deps(request)
    principal = _principal(request, authorization)
    require_role(principal, "approver")
    if not deps.registry.tool_exists(name):
        raise UnknownTool("tool is not registered")
    _version_or_404(deps.registry, name, version)
    approval = deps.registry.add_approval(
        name=name,
        version=version,
        evidence_id=None,
        actor=principal.name,
        decision="rejected",
        reason=body.reason,
    )
    return {
        "name": name,
        "version": version,
        "status": "rejected",
        "approval_id": approval["id"],
    }


@router.post("/tools/{name}/promote")
async def promote(
    request: Request,
    name: str,
    body: PromoteRequest,
    authorization: str | None = Header(None),
) -> dict:
    deps = _deps(request)
    principal = _principal(request, authorization)
    require_role(principal, "approver")
    if not deps.registry.tool_exists(name):
        raise UnknownTool("tool is not registered")
    row = _version_or_404(deps.registry, name, body.version)
    if row["status"] != "approved":
        raise Conflict("version is not approved", code="not_approved")
    evaluation = deps.registry.latest_passing_evaluation(name, body.version, row["digest"])
    if evaluation is None:
        raise Conflict("version has no passing evaluation for its digest", code="not_evaluated")
    evidence = await deps.evaluator.require_passing_probe(
        row, _suite_for(name, None), "promotion_probe"
    )
    pointer = deps.registry.commit_pointer(
        name=name,
        target_version=body.version,
        expected_generation=body.expected_generation,
        actor=principal.name,
        reason=body.reason or "promotion",
        evidence_id=evidence["id"],
    )
    return {
        **pointer,
        "status": "active",
        "evaluation_id": evaluation["id"],
        "probe_id": evidence["id"],
    }


@router.post("/tools/{name}/rollback")
async def rollback(
    request: Request,
    name: str,
    body: RollbackRequest,
    authorization: str | None = Header(None),
) -> dict:
    deps = _deps(request)
    principal = _principal(request, authorization)
    require_role(principal, "approver")
    if not deps.registry.tool_exists(name):
        raise UnknownTool("tool is not registered")
    row = _version_or_404(deps.registry, name, body.version)
    if row["status"] != "approved":
        raise Conflict("rollback target is not approved", code="not_approved")
    if not deps.registry.was_active(name, body.version):
        raise Conflict("rollback target was never active", code="not_previously_active")
    evidence = await deps.evaluator.require_passing_probe(
        row, _suite_for(name, None), "rollback_probe"
    )
    pointer = deps.registry.commit_pointer(
        name=name,
        target_version=body.version,
        expected_generation=body.expected_generation,
        actor=principal.name,
        reason=body.reason,
        evidence_id=evidence["id"],
    )
    return {**pointer, "status": "active", "probe_id": evidence["id"]}


# --------------------------------------------------------------------------
# invocation
# --------------------------------------------------------------------------
@router.post("/tools/{name}/invoke")
async def invoke(
    request: Request,
    name: str,
    body: InvokeRequest,
    authorization: str | None = Header(None),
) -> dict:
    deps = _deps(request)
    principal = _principal(request, authorization)
    require_role(principal, "consumer")
    request_id = uuid.uuid4().hex
    registry = deps.registry
    if not registry.tool_exists(name):
        raise UnknownTool("tool is not registered")
    pointer = registry.pointer(name)
    if pointer is None:
        raise NoActiveBinding("tool has no active binding")
    if body.version is not None:
        requested = registry.get_version(name, body.version)
        if requested is None:
            raise UnknownVersion("requested version is not registered", version=body.version)
        if body.version != pointer["version"]:
            raise InactiveVersionPin(
                "requested version is not active",
                version=pointer["version"],
                generation=pointer["generation"],
            )
    row = registry.get_version(name, pointer["version"])
    if row is None:
        raise BackendUnavailable("active pointer references a missing version")
    manifest = row["manifest"]
    binding = manifest["binding"][manifest["binding"]["type"]]
    version = row["version"]
    generation = pointer["generation"]
    input_hash = deps.audit.input_hash(body.input)

    def reject(outcome: str, error: ToolOpsError) -> ToolOpsError:
        registry.reject_attempt(
            request_id=request_id,
            principal=principal.name,
            tool=name,
            requested_version=body.version,
            resolved_version=version,
            generation=generation,
            input_hash=input_hash,
            outcome=outcome,
        )
        error.version = version
        error.generation = generation
        error.request_id = request_id
        return error

    try:
        require_scopes(principal, manifest["scopes"], version=version, generation=generation)
    except ToolOpsError as exc:
        raise reject(exc.code if exc.code != "insufficient_scope" else "insufficient_scope", exc)

    try:
        validate_input(manifest["input_schema"], body.input)
    except InvalidInput as exc:
        raise reject("invalid_input", exc)

    rate = manifest["limits"]["rate_limit"]
    if not deps.limiter.allow(
        principal.name, name, rate["requests"], rate["window_seconds"]
    ):
        raise reject(
            "quota_exceeded", QuotaExceeded("rate budget exhausted for this tool")
        )

    registry.reserve_attempt(
        request_id=request_id,
        principal=principal.name,
        tool=name,
        requested_version=body.version,
        resolved_version=version,
        generation=generation,
        input_hash=input_hash,
        correlation_id=request_id,
    )
    adapter = deps.adapters[manifest["binding"]["type"]]
    started = time.monotonic()
    try:
        result = await adapter.invoke(
            manifest, binding, body.input, manifest["limits"]["timeout_seconds"]
        )
    except ToolOpsError as exc:
        latency = (time.monotonic() - started) * 1000
        registry.finalize_attempt(
            request_id=request_id,
            dispatch_status="failed",
            outcome=exc.code,
            verdict=None,
            latency_ms=round(latency, 2),
        )
        if exc.code == "policy_denied":
            registry.reject_attempt(
                request_id=request_id,
                principal=principal.name,
                tool=name,
                requested_version=body.version,
                resolved_version=version,
                generation=generation,
                input_hash=input_hash,
                outcome=exc.code,
            )
        exc.version = version
        exc.generation = generation
        exc.request_id = request_id
        raise
    except Exception as exc:  # pragma: no cover - last-resort mapping
        latency = (time.monotonic() - started) * 1000
        registry.finalize_attempt(
            request_id=request_id,
            dispatch_status="failed",
            outcome="internal_error",
            verdict=None,
            latency_ms=round(latency, 2),
        )
        raise BackendUnavailable("backend invocation failed") from exc

    latency = (time.monotonic() - started) * 1000
    verdict = result.verdict
    registry.finalize_attempt(
        request_id=request_id,
        dispatch_status="completed",
        outcome="completed",
        verdict=verdict,
        latency_ms=round(latency, 2),
    )
    response = {
        "request_id": request_id,
        "name": name,
        "version": version,
        "generation": generation,
        "output": result.output,
    }
    if verdict is not None:
        response["verdict"] = verdict
    return response
