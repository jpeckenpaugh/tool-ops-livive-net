"""Demo console routes: one server-rendered page plus fixed POST scenarios."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from urllib.parse import parse_qs

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse, Response

from ..errors import ToolOpsError
from . import scenarios
from .render import error_page, page

router = APIRouter()

COOKIE = "toolops_demo"
SECURITY_HEADERS = {
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


def _disabled() -> PlainTextResponse:
    return PlainTextResponse("Not Found", status_code=404)


def _html(content: str, status: int = 200) -> HTMLResponse:
    return HTMLResponse(content, status_code=status, headers=SECURITY_HEADERS)


def _principal(request: Request, token: str | None):
    if not token:
        return None
    deps = request.app.state.deps
    try:
        principal = deps.authenticator.authenticate(f"Bearer {token}")
    except ToolOpsError:
        return None
    if "demo-console" not in principal.roles:
        return None
    return principal


def _nonce(token: str) -> dict[str, str]:
    nonce = secrets.token_urlsafe(16)
    proof = hmac.new(token.encode("utf-8"), nonce.encode("utf-8"), hashlib.sha256).hexdigest()
    return {"nonce": nonce, "proof": proof}


def _csrf_ok(token: str, fields: dict[str, str]) -> bool:
    nonce = fields.get("nonce", "")
    proof = fields.get("proof", "")
    if not nonce or not proof:
        return False
    expected = hmac.new(
        token.encode("utf-8"), nonce.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, proof)


def _redact_query(request: Request) -> None:
    """Remove the query string from the scope so access logs never see ``token=``."""
    if request.scope.get("query_string"):
        request.scope["query_string"] = b""


async def _render(request: Request, token: str, results: list[dict]) -> HTMLResponse:
    deps = request.app.state.deps
    settings = request.app.state.settings
    try:
        deps.registry.db.connection.execute("SELECT 1").fetchone()
        status = "ok"
    except Exception:  # noqa: BLE001 - page must render
        status = "unavailable"
    tools = deps.registry.list_tools_with_active()
    evidence = deps.registry.all_evidence()
    drift = deps.registry.all_drift()
    versions = sum(len(deps.registry.versions_for(tool["name"])) for tool in tools)
    gateway = {
        "status": status,
        "db_path": str(settings.db_path),
        "counts": {
            "tools": len(tools),
            "versions": versions,
            "evidence": len(evidence),
            "drift": len(drift),
        },
    }
    endpoints = await scenarios.discover_endpoints(deps)
    return _html(
        page(
            gateway=gateway,
            endpoints=endpoints,
            tools=tools,
            csrf=_nonce(token),
            results=results,
        )
    )


@router.get("/ui")
async def console(request: Request) -> Response:
    if not request.app.state.settings.demo_ui:
        return _disabled()
    token = request.query_params.get("token")
    _redact_query(request)
    if token is not None:
        if _principal(request, token) is None:
            return _html(
                error_page(
                    "A valid demo-console token is required. Use the URL printed by "
                    "scripts/install.sh.",
                    401,
                ),
                401,
            )
        response = RedirectResponse("/ui", status_code=303, headers=SECURITY_HEADERS)
        response.set_cookie(
            COOKIE,
            token,
            httponly=True,
            samesite="strict",
            path="/ui",
        )
        return response

    token = request.cookies.get(COOKIE)
    if _principal(request, token) is None:
        return _html(
            error_page(
                "A valid demo-console token is required. Open the URL printed by "
                "scripts/install.sh, which carries ?token= once.",
                401,
            ),
            401,
        )
    return await _render(request, token, [])


@router.post("/ui/scenarios/seed")
async def seed(request: Request) -> Response:
    return await _scenario(request, "seed")


@router.post("/ui/scenarios/invoke")
async def invoke(request: Request) -> Response:
    return await _scenario(request, "invoke")


@router.post("/ui/scenarios/promote-rollback")
async def promote_rollback(request: Request) -> Response:
    return await _scenario(request, "promote-rollback")


async def _scenario(request: Request, name: str) -> Response:
    if not request.app.state.settings.demo_ui:
        return _disabled()
    token = request.cookies.get(COOKIE)
    if _principal(request, token) is None:
        return _html(
            error_page("A valid demo-console session is required.", 401), 401
        )
    try:
        raw = (await request.body()).decode("utf-8", "replace")
        fields = {key: values[0] for key, values in parse_qs(raw).items()}
    except Exception:  # noqa: BLE001 - malformed form is a client error
        return _html(error_page("The form could not be read.", 422), 422)
    if not _csrf_ok(token, fields):
        return _html(
            error_page("CSRF check failed. Reload the page and try again.", 403), 403
        )

    deps = request.app.state.deps
    settings = request.app.state.settings
    try:
        if name == "seed":
            results = await scenarios.run_seed(request.app, deps, settings)
        elif name == "invoke":
            results = await scenarios.run_invoke(
                request.app, deps, settings, fields.get("message", "blue")
            )
        else:
            results = await scenarios.run_promote_rollback(
                request.app, deps, settings
            )
    except scenarios.DemoError as exc:
        results = [{"label": name, "status": "error", "note": str(exc), "payload": None}]
    except Exception as exc:  # noqa: BLE001 - never crash the console
        results = [
            {
                "label": name,
                "status": "error",
                "note": f"scenario failed: {type(exc).__name__}",
                "payload": None,
            }
        ]
    return await _render(request, token, results)
