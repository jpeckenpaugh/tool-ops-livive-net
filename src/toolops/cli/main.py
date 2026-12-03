"""``toolops`` — operator client for the Tool Ops gateway.

Command inventory and semantics are fixed by stage 07; the HTTP surface is
``docs/api.md`` (PM ruling R-06.1). Only ``serve`` imports the gateway process;
every other command is an HTTP-only client (R-07.2).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from urllib.parse import quote

import yaml

from .client import (
    Gateway,
    HttpError,
    Response,
    TransportError,
    UsageError,
    error_message,
    transport_payload,
)

DEFAULT_URL = "http://127.0.0.1:8080"
NO_VERSION_LIST = "no version-list route exists; pass --version to inspect a known version"


# ---------------------------------------------------------------------------
# argument parsing
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="toolops",
        description="Operator CLI for the Tool Ops gateway (HTTP only, except serve).",
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--json",
        action="store_true",
        help="print the gateway body verbatim instead of a human summary",
    )
    common.add_argument(
        "--url",
        default=os.environ.get("TOOLOPS_URL", DEFAULT_URL),
        help="gateway base URL (default: $TOOLOPS_URL or %s)" % DEFAULT_URL,
    )
    common.add_argument(
        "--token-file",
        metavar="PATH",
        help="read the bearer token from PATH (otherwise $TOOLOPS_TOKEN)",
    )
    common.add_argument(
        "--timeout",
        type=float,
        default=120.0,
        metavar="SECONDS",
        help="HTTP timeout in seconds (default: 120)",
    )

    serve = sub.add_parser("serve", help="start the gateway process")
    serve.add_argument("--host", default=os.environ.get("TOOLOPS_HOST", "127.0.0.1"))
    serve.add_argument(
        "--port", type=int, default=int(os.environ.get("TOOLOPS_PORT", "8080"))
    )
    serve.set_defaults(handler=_cmd_serve)

    discover = sub.add_parser(
        "discover", parents=[common], help="negotiate an endpoint alias and list tools"
    )
    discover.add_argument("--alias", "-a", required=True, help="configured endpoint alias")
    discover.set_defaults(handler=_cmd_discover)

    register = sub.add_parser(
        "register", parents=[common], help="register a manifest file as a draft"
    )
    register.add_argument("manifest", metavar="FILE", help="YAML manifest to register")
    register.set_defaults(handler=_cmd_register)

    evaluate = sub.add_parser(
        "eval", parents=[common], help="run a suite and record evaluation evidence"
    )
    evaluate.add_argument("name", metavar="NAME")
    evaluate.add_argument("version", metavar="VERSION")
    evaluate.add_argument("--suite", help="suite name (default: tool name)")
    evaluate.set_defaults(handler=_cmd_eval)

    reject = sub.add_parser(
        "reject", parents=[common], help="record a rejection with a reason"
    )
    reject.add_argument("name", metavar="NAME")
    reject.add_argument("version", metavar="VERSION")
    reject.add_argument("--reason", required=True, help="why the candidate is refused")
    reject.set_defaults(handler=_cmd_reject)

    approve = sub.add_parser(
        "approve", parents=[common], help="link a passing evaluation to an approval"
    )
    approve.add_argument("name", metavar="NAME")
    approve.add_argument("version", metavar="VERSION")
    approve.add_argument(
        "--evaluation-id", help="evidence run id (default: latest passing run)"
    )
    approve.add_argument("--reason")
    approve.set_defaults(handler=_cmd_approve)

    promote = sub.add_parser(
        "promote", parents=[common], help="probe the target, then move the pointer"
    )
    promote.add_argument("name", metavar="NAME")
    promote.add_argument("version", metavar="VERSION")
    promote.add_argument(
        "--expected-generation",
        type=int,
        required=True,
        help="current pointer generation (0 for the first activation)",
    )
    promote.add_argument("--reason")
    promote.set_defaults(handler=_cmd_promote)

    rollback = sub.add_parser(
        "rollback", parents=[common], help="probe a previously active version, then move"
    )
    rollback.add_argument("name", metavar="NAME")
    rollback.add_argument("version", metavar="VERSION")
    rollback.add_argument(
        "--expected-generation",
        type=int,
        required=True,
        help="current pointer generation",
    )
    rollback.add_argument("--reason", required=True)
    rollback.set_defaults(handler=_cmd_rollback)

    inspect = sub.add_parser(
        "inspect", parents=[common], help="show the active contract, evidence and drift"
    )
    inspect.add_argument("name", metavar="NAME")
    inspect.add_argument(
        "--version", help="inspect this version directly via the owner route"
    )
    inspect.set_defaults(handler=_cmd_inspect)

    return parser


# ---------------------------------------------------------------------------
# shared helpers
# ---------------------------------------------------------------------------
def resolve_token(args: argparse.Namespace) -> str:
    if getattr(args, "token_file", None):
        try:
            raw = Path(args.token_file).read_text("utf-8")
        except OSError as exc:
            raise UsageError(f"cannot read token file: {exc.strerror or exc}") from exc
        token = raw.strip()
        if not token:
            raise UsageError("token file is empty")
        return token
    token = os.environ.get("TOOLOPS_TOKEN", "").strip()
    if not token:
        raise UsageError("no token: set TOOLOPS_TOKEN or pass --token-file")
    return token


def _gateway(args: argparse.Namespace) -> Gateway:
    return Gateway(
        base_url=args.url, token=resolve_token(args), timeout=args.timeout
    )


def _call(
    gateway: Gateway, method: str, path: str, body: dict | None = None
) -> Response:
    response = gateway.request(method, path, body)
    if not response.ok:
        raise HttpError(response)
    return response


def _emit(args: argparse.Namespace, response: Response, human: str) -> int:
    if args.json:
        print(response.text)
    else:
        print(human)
    return 0


def _tool_path(name: str) -> str:
    return "/tools/" + quote(name, safe="")


def _version_path(name: str, version: str) -> str:
    return _tool_path(name) + "/versions/" + quote(version, safe="")


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------
def _cmd_serve(args: argparse.Namespace) -> int:
    # R-07.2: the one accepted exception to the HTTP-only rule. Flags win over
    # the environment Settings.from_env() reads when the app starts.
    os.environ["TOOLOPS_HOST"] = args.host
    os.environ["TOOLOPS_PORT"] = str(args.port)
    from toolops.api.app import main as serve_main

    serve_main()
    return 0


def _cmd_discover(args: argparse.Namespace) -> int:
    gateway = _gateway(args)
    response = _call(gateway, "POST", "/discover", {"alias": args.alias})
    return _emit(args, response, _render_discover(_as_dict(response.payload)))


def _cmd_register(args: argparse.Namespace) -> int:
    path = Path(args.manifest)
    try:
        text = path.read_text("utf-8")
    except OSError as exc:
        raise UsageError(f"cannot read manifest: {exc.strerror or exc}") from exc
    if not text.strip():
        raise UsageError("manifest file is empty")
    try:
        document = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise UsageError(f"manifest is not valid YAML: {exc.__class__.__name__}") from exc
    if not isinstance(document, dict) or not isinstance(document.get("name"), str):
        raise UsageError("manifest must declare a string 'name'")

    gateway = _gateway(args)
    response = _call(
        gateway,
        "POST",
        _tool_path(document["name"]) + "/versions",
        {"manifest": text},
    )
    return _emit(args, response, _render_register(_as_dict(response.payload)))


def _cmd_eval(args: argparse.Namespace) -> int:
    body: dict = {}
    if args.suite:
        body["suite"] = args.suite
    gateway = _gateway(args)
    response = _call(
        gateway, "POST", _version_path(args.name, args.version) + "/evaluate", body
    )
    return _emit(args, response, _render_eval(_as_dict(response.payload)))


def _cmd_reject(args: argparse.Namespace) -> int:
    gateway = _gateway(args)
    response = _call(
        gateway,
        "POST",
        _version_path(args.name, args.version) + "/reject",
        {"reason": args.reason},
    )
    return _emit(args, response, _render_decision(_as_dict(response.payload)))


def _cmd_approve(args: argparse.Namespace) -> int:
    body: dict = {}
    if args.evaluation_id:
        body["evaluation_id"] = args.evaluation_id
    if args.reason:
        body["reason"] = args.reason
    gateway = _gateway(args)
    response = _call(
        gateway, "POST", _version_path(args.name, args.version) + "/approve", body
    )
    return _emit(args, response, _render_decision(_as_dict(response.payload)))


def _cmd_promote(args: argparse.Namespace) -> int:
    body: dict = {
        "version": args.version,
        "expected_generation": args.expected_generation,
    }
    if args.reason:
        body["reason"] = args.reason
    gateway = _gateway(args)
    response = _call(gateway, "POST", _tool_path(args.name) + "/promote", body)
    return _emit(args, response, _render_activation(_as_dict(response.payload)))


def _cmd_rollback(args: argparse.Namespace) -> int:
    body: dict = {
        "version": args.version,
        "expected_generation": args.expected_generation,
        "reason": args.reason,
    }
    gateway = _gateway(args)
    response = _call(gateway, "POST", _tool_path(args.name) + "/rollback", body)
    return _emit(args, response, _render_activation(_as_dict(response.payload)))


def inspect_target(
    gateway: Gateway, name: str, version: str | None = None
) -> tuple[Response, bool]:
    """Read the consumer route, then the owner route for the active version.

    R-07.3: when ``version`` is supplied the owner route is used directly.
    Returns the response to display and whether it is an owner-route body
    (which carries evidence, approvals and drift).
    """
    if version is not None:
        return _call(gateway, "GET", _version_path(name, version)), True

    consumer = _call(gateway, "GET", _tool_path(name))
    payload = _as_dict(consumer.payload)
    active = payload.get("active")
    active_version = active.get("version") if isinstance(active, dict) else None
    if not active_version:
        return consumer, False
    return _call(gateway, "GET", _version_path(name, active_version)), True


def _cmd_inspect(args: argparse.Namespace) -> int:
    gateway = _gateway(args)
    response, owner_view = inspect_target(gateway, args.name, args.version)
    return _emit(args, response, _render_inspect(_as_dict(response.payload), owner_view))


# ---------------------------------------------------------------------------
# human renderers
# ---------------------------------------------------------------------------
def _as_dict(payload: object | None) -> dict:
    return payload if isinstance(payload, dict) else {}


def _field(lines: list[str], key: str, value: object) -> None:
    if value is not None and value != "":
        lines.append(f"  {key}: {value}")


def _short(digest: object, length: int = 12) -> str:
    text = str(digest) if digest is not None else ""
    if not text:
        return ""
    return text[:length] + ("..." if len(text) > length else "")


def _render_discover(payload: dict) -> str:
    tools = payload.get("tools") or []
    lines = [f"discovered {len(tools)} tool(s) via {payload.get('alias')}"]
    _field(lines, "protocol", payload.get("protocol"))
    server = payload.get("server")
    if isinstance(server, dict):
        name = server.get("name") or server.get("title")
        version = server.get("version")
        server = f"{name} {version}".strip() if name else None
    _field(lines, "server", server)
    for tool in tools:
        if not isinstance(tool, dict):
            continue
        digest = tool.get("input_schema_digest")
        suffix = f" [schema {_short(digest)}]" if digest else ""
        description = tool.get("description")
        detail = f" - {description}" if description else ""
        lines.append(f"  - {tool.get('name')}{suffix}{detail}")
    return "\n".join(lines)


def _render_register(payload: dict) -> str:
    lines = [f"registered {payload.get('name')} {payload.get('version')}"]
    _field(lines, "status", payload.get("status"))
    _field(lines, "owner", payload.get("owner"))
    _field(lines, "digest", payload.get("digest"))
    return "\n".join(lines)


def _render_eval(payload: dict) -> str:
    lines = [f"evaluation {payload.get('status')}"]
    _field(lines, "run_id", payload.get("run_id"))
    _field(lines, "name", payload.get("name"))
    _field(lines, "version", payload.get("version"))
    _field(lines, "suite_revision", payload.get("suite_revision"))
    _field(lines, "digest", payload.get("digest"))
    checks = payload.get("checks") or []
    if isinstance(checks, list):
        lines.append(f"  checks: {len(checks)}")
        for check in checks:
            if not isinstance(check, dict):
                continue
            text = f"    {check.get('check')}: {check.get('status')}"
            if check.get("detail") is not None:
                text += f" - {check['detail']}"
            if check.get("latency_ms") is not None:
                text += f" ({check['latency_ms']} ms)"
            lines.append(text)
    return "\n".join(lines)


def _render_decision(payload: dict) -> str:
    lines = [f"{payload.get('status', 'recorded')} {payload.get('name')} {payload.get('version')}"]
    _field(lines, "approval_id", payload.get("approval_id"))
    _field(lines, "evaluation_id", payload.get("evaluation_id"))
    return "\n".join(lines)


def _render_activation(payload: dict) -> str:
    lines = [f"activated {payload.get('name')} {payload.get('version')}"]
    _field(lines, "generation", payload.get("generation"))
    _field(lines, "previous version", payload.get("old_version"))
    _field(lines, "previous generation", payload.get("old_generation"))
    _field(lines, "evaluation_id", payload.get("evaluation_id"))
    evidence = payload.get("evidence_id")
    probe = payload.get("probe_id")
    _field(lines, "probe_id", probe)
    if evidence and evidence != probe:
        _field(lines, "evidence_id", evidence)
    return "\n".join(lines)


def _render_inspect(payload: dict, owner_view: bool) -> str:
    lines = [f"tool: {payload.get('name')}"]
    active = payload.get("active")
    if isinstance(active, dict):
        _field(
            lines,
            "active",
            f"{active.get('version')} (generation {active.get('generation')})",
        )
    else:
        lines.append("  active: none")

    if not owner_view:
        # Consumer route only: public contract, no evidence route was called.
        _field(lines, "digest", payload.get("digest"))
        _field(lines, "side_effects", payload.get("side_effects"))
        _field(lines, "scopes", payload.get("scopes"))
        if not isinstance(active, dict):
            lines.append(f"  note: {NO_VERSION_LIST}")
        return "\n".join(lines)

    _field(lines, "version", payload.get("version"))
    _field(lines, "status", payload.get("status"))
    _field(lines, "owner", payload.get("owner"))
    _field(lines, "digest", payload.get("digest"))

    evidence = payload.get("evidence") or []
    if isinstance(evidence, list) and evidence:
        lines.append(f"  evidence: {len(evidence)}")
        for row in reversed(evidence):
            if not isinstance(row, dict):
                continue
            text = f"    {row.get('kind')} {row.get('status')} at {row.get('created_at')}"
            lines.append(text)
    else:
        lines.append("  evidence: none")

    approvals = payload.get("approvals") or []
    if isinstance(approvals, list) and approvals:
        lines.append(f"  approvals: {len(approvals)}")
        for row in approvals:
            if not isinstance(row, dict):
                continue
            text = f"    {row.get('decision')} by {row.get('actor')} at {row.get('created_at')}"
            if row.get("reason"):
                text += f" - {row['reason']}"
            lines.append(text)
    else:
        lines.append("  approvals: none")

    drift = payload.get("drift") or []
    if isinstance(drift, list) and drift:
        lines.append(f"  drift findings: {len(drift)}")
        for row in drift:
            if not isinstance(row, dict):
                continue
            text = (
                f"    {row.get('kind')} on {row.get('version')}"
                f" (generation {row.get('generation')}) at {row.get('created_at')}"
            )
            detail = row.get("detail")
            if detail:
                text += f" - {str(detail)[:200]}"
            lines.append(text)
    else:
        lines.append("  drift findings: none")
    return "\n".join(lines)


HANDLERS = {
    "serve": _cmd_serve,
    "discover": _cmd_discover,
    "register": _cmd_register,
    "eval": _cmd_eval,
    "reject": _cmd_reject,
    "approve": _cmd_approve,
    "promote": _cmd_promote,
    "rollback": _cmd_rollback,
    "inspect": _cmd_inspect,
}


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = getattr(args, "handler", None) or HANDLERS[args.command]
    try:
        return handler(args)
    except UsageError as exc:
        print(f"toolops: {exc}", file=sys.stderr)
        return exc.exit_code
    except HttpError as exc:
        if getattr(args, "json", False):
            print(exc.response.text)
        else:
            print(f"toolops: {error_message(exc.response)}", file=sys.stderr)
        return exc.exit_code
    except TransportError as exc:
        if getattr(args, "json", False):
            print(transport_payload(exc))
        else:
            print(f"toolops: transport failure: {exc}", file=sys.stderr)
        return exc.exit_code


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
