"""Fixed demo-console scenarios dispatched through the real gateway.

R-11.11: every mutation and read of behaviour goes over an in-process ASGI
transport with the internal demo tokens, so auth, policy, rate limiting,
audit and registry code stay single-sourced. No route logic is copied here.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx

from ..errors import ToolOpsError
from ..manifest import parse_manifest
from ..settings import Settings

SEED_VERSION = "demo-1.0.0"
SECOND_VERSION = "demo-2.0.0"
PROTOCOL = "2025-11-25"

INPUT_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {"message": {"type": "string"}},
    "required": ["message"],
    "additionalProperties": False,
}
OUTPUT_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {"message": {"type": "string"}},
    "required": ["message"],
    "additionalProperties": False,
}


class DemoError(Exception):
    """A console-level refusal or setup problem; rendered, never raised."""


def _demo_identity(transport: str) -> tuple[str, str, str]:
    """(tool name, suite name, projection path) chosen to fit an existing suite."""
    if transport == "stdio":
        return "echo", "echo", "message"
    return "echo-live", "echo-live", "text"


def manifest_for(transport: str, version: str = SEED_VERSION) -> dict[str, Any]:
    name, _suite, projection_path = _demo_identity(transport)
    return {
        "manifest_version": 1,
        "name": name,
        "version": version,
        "owner": "demo-owner",
        "description": "Demo echo version managed by the Tool Ops demo console.",
        "side_effects": "read_only",
        "scopes": ["fixture.echo"],
        "secret_refs": [],
        "limits": {
            "timeout_seconds": 5,
            "retries": 0,
            "rate_limit": {"requests": 60, "window_seconds": 60},
        },
        "approval": {"required": True, "approvers": ["demo-approver"]},
        "input_schema": INPUT_SCHEMA,
        "output_schema": OUTPUT_SCHEMA,
        "binding": {
            "type": "mcp",
            "mcp": {
                "endpoint": "",  # filled by the caller
                "tool_name": "echo",
                "protocol_version": PROTOCOL,
                "projection": {"message": projection_path},
            },
        },
    }


def digest_of(manifest: dict) -> str:
    return parse_manifest(json.dumps(manifest)).digest()


def internal_token(settings: Settings, principal: str, role: str) -> str:
    try:
        tokens = json.loads(settings.tokens_path.read_text("utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise DemoError("token store is unavailable; run scripts/install.sh") from exc
    for token, entry in tokens.items():
        if (
            isinstance(entry, dict)
            and entry.get("principal") == principal
            and role in (entry.get("roles") or [])
        ):
            return token
    raise DemoError(
        f"no '{principal}' token with role '{role}'; run scripts/install.sh"
    )


def _endpoint_entry(alias: str, config: dict, state: str, result: dict | None,
                    error: str | None = None) -> dict:
    return {
        "alias": alias,
        "transport": config.get("transport"),
        "qualified": bool(config.get("qualified")),
        "state": state,
        "protocol": (result or {}).get("protocol"),
        "tools": [tool["name"] for tool in (result or {}).get("tools") or []],
        "error": error,
    }


async def discover_endpoints(deps: Any) -> list[dict]:
    """Discover every alias concurrently: 2 s each, 5 s overall (R-11.16)."""
    try:
        configured = deps.config.endpoints()
    except ToolOpsError as exc:
        return [
            _endpoint_entry("<configuration>", {}, "down", None, exc.code)
        ]
    tasks: dict[asyncio.Task, tuple[str, dict]] = {}
    for alias, config in configured.items():
        tasks[asyncio.create_task(_discover_one(deps, alias, config))] = (alias, config)
    done, pending = await asyncio.wait(tasks, timeout=5)
    results: dict[str, dict] = {}
    for task in done:
        alias, config = tasks[task]
        try:
            results[alias] = task.result()
        except ToolOpsError as exc:
            results[alias] = _endpoint_entry(alias, config, "down", None, exc.code)
        except Exception as exc:  # noqa: BLE001 - page must never fail
            results[alias] = _endpoint_entry(
                alias, config, "down", None, type(exc).__name__
            )
    for task in pending:
        task.cancel()
        alias, config = tasks[task]
        results[alias] = _endpoint_entry(alias, config, "down", None, "timeout")
    return [
        results.get(alias) or _endpoint_entry(alias, config, "down", None, "unknown")
        for alias, config in configured.items()
    ]


async def _discover_one(deps: Any, alias: str, config: dict) -> dict:
    if config.get("transport") not in {"stdio", "streamable_http", "http"}:
        return _endpoint_entry(alias, config, "down", None, "unsupported_transport")
    result = await deps.adapters["mcp"].discover(alias, 2.0)
    return _endpoint_entry(alias, config, "up", result)


async def find_echo_alias(deps: Any) -> tuple[str, str]:
    """First qualified alias advertising ``echo`` (R-11.17)."""
    for endpoint in await discover_endpoints(deps):
        if endpoint["qualified"] and endpoint["state"] == "up" and "echo" in endpoint["tools"]:
            return endpoint["alias"], endpoint["transport"]
    raise DemoError("no qualified endpoint advertising 'echo' is available")


async def _dispatch(app: Any, token: str, method: str, path: str,
                    body: dict | None = None) -> tuple[int, Any]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://demo.internal", timeout=60
    ) as client:
        response = await client.request(
            method,
            path,
            json=body,
            headers={"Authorization": f"Bearer {token}"},
        )
    try:
        return response.status_code, response.json()
    except ValueError:
        return response.status_code, response.text


def _result(label: str, status: int, payload: Any, note: str = "") -> dict:
    error = payload.get("error") if isinstance(payload, dict) else None
    return {
        "label": label,
        "status": status,
        "payload": payload,
        "note": note,
        "request_id": (payload.get("request_id") if isinstance(payload, dict) else None)
        or (error or {}).get("request_id"),
        "version": (payload.get("version") if isinstance(payload, dict) else None)
        or (error or {}).get("version"),
        "generation": (payload.get("generation") if isinstance(payload, dict) else None)
        or (error or {}).get("generation"),
    }


def _step(label: str, status: int, payload: Any, note: str = "") -> dict:
    result = _result(label, status, payload, note)
    if status >= 400:
        code = (payload.get("error") or {}).get("code") if isinstance(payload, dict) else None
        result["note"] = f"failed: {code or status}"
    return result


async def _ensure_ready(app: Any, deps: Any, settings: Settings, *,
                        manifest: dict, suite: str, results: list[dict]) -> dict | None:
    """Register (or reuse), evaluate and approve one manifest. Returns its row."""
    name = manifest["name"]
    version = manifest["version"]
    digest = digest_of(manifest)
    owner = internal_token(settings, "demo-owner", "owner")
    approver = internal_token(settings, "demo-approver", "approver")

    row = deps.registry.find_version_by_digest(name, digest)
    if row is not None:
        version = row["version"]
        results.append(
            _result(
                "reuse version",
                200,
                {"name": name, "version": version, "digest": digest},
                "unchanged digest; reusing the registered version",
            )
        )
    else:
        status, payload = await _dispatch(
            app,
            owner,
            "POST",
            f"/tools/{name}/versions",
            {"manifest": json.dumps(manifest)},
        )
        results.append(_step("register", status, payload))
        if status not in {200, 201}:
            return None
        row = deps.registry.get_version(name, payload["version"])

    version = row["version"]
    if deps.registry.latest_passing_evaluation(name, version, digest) is None:
        status, payload = await _dispatch(
            app, owner, "POST", f"/tools/{name}/versions/{version}/evaluate",
            {"suite": suite},
        )
        results.append(_step("evaluate", status, payload))
        if status != 200 or payload.get("status") != "passed":
            return None
    else:
        results.append(
            _result(
                "evaluate", 200,
                {"name": name, "version": version, "status": "passed"},
                "reused an existing passing evaluation",
            )
        )

    row = deps.registry.get_version(name, version)
    if row is None:
        results.append(_result("refresh", 410, None, "version disappeared"))
        return None
    if row["status"] != "approved":
        status, payload = await _dispatch(
            app, approver, "POST", f"/tools/{name}/versions/{version}/approve",
            {"reason": "demo console approval"},
        )
        results.append(_step("approve", status, payload))
        if status != 200:
            return None
        row = deps.registry.get_version(name, version)
    return row


async def run_seed(app: Any, deps: Any, settings: Settings) -> list[dict]:
    results: list[dict] = []
    try:
        alias, transport = await find_echo_alias(deps)
    except DemoError as exc:
        return [_result("discover", 409, None, str(exc))]
    results.append(
        _result("discover", 200, {"alias": alias, "transport": transport},
                "selected the first qualified endpoint advertising echo")
    )
    manifest = manifest_for(transport)
    manifest["binding"]["mcp"]["endpoint"] = alias
    row = await _ensure_ready(
        app, deps, settings, manifest=manifest,
        suite=_demo_identity(transport)[1], results=results,
    )
    if row is None:
        return results
    name, version = row["name"], row["version"]
    pointer = deps.registry.pointer(name)
    if pointer is not None and pointer["version"] == version:
        results.append(
            _result(
                "activate", 200,
                {"name": name, "version": version, "generation": pointer["generation"]},
                "already active; generation unchanged",
            )
        )
        return results
    approver = internal_token(settings, "demo-approver", "approver")
    status, payload = await _dispatch(
        app, approver, "POST", f"/tools/{name}/promote",
        {
            "version": version,
            "expected_generation": pointer["generation"] if pointer else 0,
            "reason": "demo console seed",
        },
    )
    results.append(_step("promote", status, payload))
    return results


async def run_invoke(app: Any, deps: Any, settings: Settings, message: str) -> list[dict]:
    if len(message) > 128:
        return [_result("validate", 422, None, "message exceeds 128 characters")]
    try:
        alias, transport = await find_echo_alias(deps)
    except DemoError as exc:
        return [_result("discover", 409, None, str(exc))]
    name = _demo_identity(transport)[0]
    if not deps.registry.tool_exists(name):
        return [_result("invoke", 409, None, "seed the demo tool first")]
    consumer = internal_token(settings, "demo-consumer", "consumer")
    status, payload = await _dispatch(
        app, consumer, "POST", f"/tools/{name}/invoke", {"input": {"message": message}}
    )
    return [_step("invoke", status, payload)]


async def run_promote_rollback(app: Any, deps: Any, settings: Settings) -> list[dict]:
    results: list[dict] = []
    try:
        alias, transport = await find_echo_alias(deps)
    except DemoError as exc:
        return [_result("discover", 409, None, str(exc))]
    name, suite, _projection = _demo_identity(transport)
    first_manifest = manifest_for(transport, SEED_VERSION)
    first_manifest["binding"]["mcp"]["endpoint"] = alias
    first = deps.registry.find_version_by_digest(name, digest_of(first_manifest))
    if first is None:
        return [_result("prepare", 409, None, "seed the demo tool first")]
    pointer = deps.registry.pointer(name)
    if pointer is None or pointer["version"] != first["version"]:
        return [
            _result("prepare", 409, None,
                    "the first demo version must be active; run seed first")
        ]

    second_manifest = manifest_for(transport, SECOND_VERSION)
    second_manifest["binding"]["mcp"]["endpoint"] = alias
    second = await _ensure_ready(
        app, deps, settings, manifest=second_manifest, suite=suite, results=results
    )
    if second is None:
        return results

    approver = internal_token(settings, "demo-approver", "approver")
    pointer = deps.registry.pointer(name)
    status, payload = await _dispatch(
        app, approver, "POST", f"/tools/{name}/promote",
        {
            "version": second["version"],
            "expected_generation": pointer["generation"] if pointer else 0,
            "reason": "demo console second version",
        },
    )
    results.append(_step("promote v2", status, payload))
    if status != 200:
        return results
    promoted_generation = payload.get("generation")

    status, payload = await _dispatch(
        app, approver, "POST", f"/tools/{name}/rollback",
        {
            "version": first["version"],
            "expected_generation": promoted_generation,
            "reason": "demo console rollback to the first version",
        },
    )
    results.append(_step("rollback v1", status, payload))
    return results
