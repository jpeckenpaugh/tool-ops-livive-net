"""HTTP transport and exit-code mapping for the operator CLI.

Exit codes are fixed by PM ruling R-07.4 and map from the HTTP status only.
The bearer token is held by :class:`Gateway` and is never printed: transport
errors reproduce exception text, and httpx does not include request headers in
its messages.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

import httpx

# R-07.4: stable exit-code map, keyed by gateway status.
EXIT_OK = 0
EXIT_TRANSPORT = 1
EXIT_USAGE = 2
EXIT_BY_STATUS = {
    401: 3,
    403: 4,
    404: 5,
    409: 6,
    422: 7,
    429: 8,
    500: 10,
    502: 9,
    503: 9,
    504: 9,
}
EXIT_UNCLASSIFIED = 10


def exit_code_for(status: int) -> int:
    """Map a gateway HTTP status to the CLI exit code (never parse the code)."""
    if 200 <= status < 300:
        return EXIT_OK
    return EXIT_BY_STATUS.get(status, EXIT_UNCLASSIFIED)


class CliError(Exception):
    """Base class for failures that carry an exit code and a message."""

    exit_code = EXIT_UNCLASSIFIED


class UsageError(CliError):
    exit_code = EXIT_USAGE


class TransportError(CliError):
    exit_code = EXIT_TRANSPORT


@dataclass(frozen=True)
class Response:
    status: int
    text: str
    payload: object | None

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300


class HttpError(CliError):
    """A non-2xx gateway response. The body is preserved for ``--json``."""

    def __init__(self, response: Response) -> None:
        super().__init__(f"gateway returned {response.status}")
        self.response = response
        self.exit_code = exit_code_for(response.status)


class Gateway:
    """Minimal authenticated JSON client for one gateway base URL."""

    def __init__(
        self,
        *,
        base_url: str,
        token: str,
        timeout: float = 120.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self._transport = transport

    def request(self, method: str, path: str, body: dict | None = None) -> Response:
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
        }
        try:
            with httpx.Client(
                timeout=self.timeout, transport=self._transport
            ) as client:
                raw = client.request(
                    method,
                    self.base_url + path,
                    json=body if body is not None else None,
                    headers=headers,
                )
        except httpx.HTTPError as exc:
            raise TransportError(f"{type(exc).__name__}: {exc}") from exc

        text = raw.text
        try:
            payload: object | None = json.loads(text) if text else None
        except json.JSONDecodeError:
            payload = None
        return Response(status=raw.status_code, text=text, payload=payload)


def error_message(response: Response) -> str:
    """Render a gateway error envelope for humans, without inventing fields."""
    payload = response.payload
    envelope = payload.get("error") if isinstance(payload, dict) else None
    if not isinstance(envelope, dict):
        snippet = response.text.strip().splitlines()[0][:300] if response.text.strip() else ""
        return f"error {response.status}: {snippet}" if snippet else f"error {response.status}"

    parts = [f"error {response.status}"]
    if envelope.get("code"):
        parts.append(str(envelope["code"]))
    head = " ".join(parts)
    message = envelope.get("message")
    line = f"{head}: {message}" if message else head

    extras: list[str] = []
    for key in ("version", "generation", "request_id"):
        if envelope.get(key) is not None:
            extras.append(f"{key}={envelope[key]}")
    detail = envelope.get("detail")
    if detail:
        extras.append(f"detail={json.dumps(detail, sort_keys=True)}")
    if extras:
        line += " (" + ", ".join(extras) + ")"
    return line


def transport_payload(exc: TransportError) -> str:
    """A machine-readable client-side failure for ``--json`` consumers.

    No server body exists for a transport failure, so the CLI emits this one
    local envelope; it is not a gateway response shape.
    """
    return json.dumps(
        {"error": {"code": "transport_error", "message": str(exc)}},
        sort_keys=True,
    )
