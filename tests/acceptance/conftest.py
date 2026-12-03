"""Shared fixtures for the Stage 08 acceptance suite.

The suite runs against a live gateway started by ``scripts/verify.sh``. It
never starts the gateway itself. Evidence is written under
``var/verify08/<scenario>/<check>/`` as approved by R-08.7-08.11.

Redaction rules for evidence: bearer tokens are never written; invocation
inputs and manifest text are stored as SHA-256 digests, not raw payloads.
Gateway response bodies are stored as returned.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import pytest

from support import BASE_URL, DB_PATH, EVIDENCE, ROOT

TOKENS = {
    "owner": os.environ.get("TOOLOPS_VERIFY_OWNER_TOKEN", ""),
    "approver": os.environ.get("TOOLOPS_VERIFY_APPROVER_TOKEN", ""),
    "consumer": os.environ.get("TOOLOPS_VERIFY_CONSUMER_TOKEN", ""),
    "dual": os.environ.get("TOOLOPS_VERIFY_DUAL_TOKEN", ""),
    "other_approver": os.environ.get("TOOLOPS_VERIFY_OTHER_APPROVER_TOKEN", ""),
}
PRINCIPALS = {
    "owner": "alice",
    "approver": "bob",
    "consumer": "carol",
    "dual": "erin",
    "other_approver": "dave",
}


def _digest(value: object) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _sanitize(value):
    """Redact manifest text and invocation input from stored evidence."""
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key == "manifest" and isinstance(item, str):
                out["manifest_sha256"] = hashlib.sha256(item.encode("utf-8")).hexdigest()
                out["manifest_bytes"] = len(item.encode("utf-8"))
            elif key == "input":
                out["input_sha256"] = _digest(item)
            else:
                out[key] = _sanitize(item)
        return out
    if isinstance(value, list):
        return [_sanitize(item) for item in value]
    return value


def _request_id(body) -> str | None:
    if not isinstance(body, dict):
        return None
    if isinstance(body.get("request_id"), str):
        return body["request_id"]
    error = body.get("error")
    if isinstance(error, dict) and isinstance(error.get("request_id"), str):
        return error["request_id"]
    return None


@dataclass
class Api:
    base_url: str = BASE_URL
    tokens: dict = field(default_factory=lambda: dict(TOKENS))

    def call(self, method: str, path: str, role: str = "consumer", body=None) -> dict:
        headers = {"Authorization": f"Bearer {self.tokens[role]}", "Accept": "application/json"}
        with httpx.Client(timeout=60.0) as client:
            response = client.request(method, self.base_url + path, json=body, headers=headers)
        try:
            payload = response.json()
        except json.JSONDecodeError:
            payload = {"_non_json_bytes": len(response.content)}
        return {
            "method": method,
            "path": path,
            "role": role,
            "principal": PRINCIPALS[role],
            "status": response.status_code,
            "body": payload,
        }


def _attempt_rows(request_ids: list[str]) -> list[dict]:
    if not request_ids or not DB_PATH.exists():
        return []
    connection = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        rows = []
        for request_id in request_ids:
            row = connection.execute(
                "SELECT request_id, occurred_at, principal, tool, requested_version,"
                " resolved_version, generation, input_hash, dispatch_status, outcome,"
                " verdict, latency_ms, correlation_id"
                " FROM invocation_attempts WHERE request_id = ?",
                (request_id,),
            ).fetchone()
            rows.append(dict(row) if row else {"request_id": request_id, "missing": True})
        return rows
    finally:
        connection.close()


def _query(sql: str, params: tuple = ()) -> list[dict]:
    if not DB_PATH.exists():
        return []
    connection = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in connection.execute(sql, params).fetchall()]
    finally:
        connection.close()


class Evidence:
    """One check directory: request, response, audit, metrics, node, result."""

    def __init__(self, api: Api, scenario: str, check: str, nodeid: str) -> None:
        self.api = api
        self.directory = EVIDENCE / scenario / check
        self.nodeid = nodeid
        self.exchanges: list[dict] = []
        self.audit_extra: list[dict] = []
        self.metrics_lines: list[str] = []
        self.notes: list[str] = []
        self.error: str | None = None

    def call(self, method: str, path: str, role: str = "consumer", body=None) -> dict:
        exchange = self.api.call(method, path, role=role, body=body)
        self.exchanges.append(exchange)
        return exchange

    def note(self, text: str) -> None:
        self.notes.append(text)

    def add_audit(self, rows: list[dict]) -> None:
        self.audit_extra.extend(rows)

    def capture_metrics(self, needles: list[str]) -> None:
        with httpx.Client(timeout=30.0) as client:
            response = client.get(self.api.base_url + "/metrics")
        response.raise_for_status()
        for line in response.text.splitlines():
            if any(needle in line for needle in needles) or line.startswith("#"):
                self.metrics_lines.append(line)

    def __enter__(self) -> "Evidence":
        return self

    def __exit__(self, exc_type, exc, traceback) -> bool:
        if exc is not None:
            self.error = f"{exc_type.__name__}: {exc}"
        self._write()
        return False

    def _write(self) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        responses = [
            {"status": item["status"], "body": _sanitize(item["body"])}
            for item in self.exchanges
        ]
        requests_payload = [
            {
                "method": item["method"],
                "path": item["path"],
                "role": item["role"],
                "principal": item["principal"],
                "body": _sanitize(item.get("body")),
            }
            for item in self.exchanges
        ]
        (self.directory / "request.json").write_text(
            json.dumps(requests_payload, indent=2, sort_keys=True) + "\n", "utf-8"
        )
        (self.directory / "response.json").write_text(
            json.dumps(responses, indent=2, sort_keys=True) + "\n", "utf-8"
        )
        request_ids = [
            rid for rid in (_request_id(item["body"]) for item in self.exchanges) if rid
        ]
        audit = {
            "attempts": _attempt_rows(request_ids),
            "queries": self.audit_extra,
        }
        (self.directory / "audit.json").write_text(
            json.dumps(audit, indent=2, sort_keys=True) + "\n", "utf-8"
        )
        if self.metrics_lines:
            (self.directory / "metrics.txt").write_text(
                "\n".join(self.metrics_lines) + "\n", "utf-8"
            )
        (self.directory / "node.txt").write_text(self.nodeid + "\n", "utf-8")
        (self.directory / "notes.txt").write_text(
            "\n".join(self.notes) + "\n", "utf-8"
        )
        (self.directory / "result.txt").write_text(
            ("FAIL: " + self.error if self.error else "PASS") + "\n", "utf-8"
        )


@pytest.fixture(scope="session")
def api() -> Api:
    if not all(TOKENS.values()):
        pytest.fail("verification token environment is incomplete; run scripts/verify.sh")
    with httpx.Client(timeout=10.0) as client:
        health = client.get(BASE_URL + "/healthz")
    if health.status_code != 200:
        pytest.fail(f"gateway not healthy at {BASE_URL}: {health.status_code}")
    return Api()


@pytest.fixture(scope="session")
def state() -> dict:
    return {}


@pytest.fixture
def check(api, request):
    def make(scenario: str, name: str) -> Evidence:
        return Evidence(api, scenario, name, request.node.nodeid)

    return make


@pytest.fixture(scope="session")
def db_query():
    return _query
