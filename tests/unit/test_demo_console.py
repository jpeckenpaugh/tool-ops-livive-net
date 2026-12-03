"""Stage 11 demo console: gating, token exchange, page content and scenarios."""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from toolops.api.app import app

REPO = Path(__file__).resolve().parents[2]
CONSOLE = "tok_console_test"
OWNER = "tok_demo_owner_test"
APPROVER = "tok_demo_approver_test"
CONSUMER = "tok_demo_consumer_test"


def _tokens() -> dict:
    return {
        CONSOLE: {"principal": "demo-console", "roles": ["demo-console"], "scopes": []},
        OWNER: {
            "principal": "demo-owner",
            "roles": ["owner", "consumer"],
            "scopes": ["fixture.echo"],
        },
        APPROVER: {
            "principal": "demo-approver",
            "roles": ["approver", "consumer"],
            "scopes": ["fixture.echo"],
        },
        CONSUMER: {
            "principal": "demo-consumer",
            "roles": ["consumer"],
            "scopes": ["fixture.echo"],
        },
    }


def _endpoints(command: str, args: list[str]) -> dict:
    return {
        "fixture-a": {
            "transport": "stdio",
            "command": command,
            "args": args,
            "qualified": True,
            "description": "test fixture",
        }
    }


def _make_client(tmp_path, monkeypatch, *, demo_ui: str, endpoints: dict) -> TestClient:
    (tmp_path / "tokens.json").write_text(json.dumps(_tokens()), "utf-8")
    (tmp_path / "audit.key").write_text("a" * 64, "utf-8")
    (tmp_path / "endpoints.json").write_text(json.dumps(endpoints), "utf-8")
    monkeypatch.setenv("TOOLOPS_DB", str(tmp_path / "toolops.db"))
    monkeypatch.setenv("TOOLOPS_TOKENS", str(tmp_path / "tokens.json"))
    monkeypatch.setenv("TOOLOPS_AUDIT_KEY", str(tmp_path / "audit.key"))
    monkeypatch.setenv("TOOLOPS_ENDPOINTS", str(tmp_path / "endpoints.json"))
    monkeypatch.setenv("TOOLOPS_SUITES", str(REPO / "configs" / "suites"))
    monkeypatch.setenv("TOOLOPS_PROBE_INTERVAL", "0")
    monkeypatch.setenv("TOOLOPS_DEMO_UI", demo_ui)
    return TestClient(app)


@pytest.fixture
def client(tmp_path, monkeypatch):
    endpoints = _endpoints(
        sys.executable, [str(REPO / "tests" / "fixtures" / "mcp_stdio_fixture.py")]
    )
    with _make_client(tmp_path, monkeypatch, demo_ui="1", endpoints=endpoints) as test_client:
        yield test_client


def _token(client: TestClient, token: str = CONSOLE) -> TestClient:
    response = client.get(f"/ui?token={token}")
    assert response.status_code == 200, response.text
    return client


def _csrf(client: TestClient) -> dict[str, str]:
    text = client.get("/ui").text
    nonce = re.search(r'name="nonce" value="([^"]+)"', text)
    proof = re.search(r'name="proof" value="([^"]+)"', text)
    assert nonce and proof
    return {"nonce": nonce.group(1), "proof": proof.group(1)}


def _page(client: TestClient) -> str:
    response = client.get("/ui")
    assert response.status_code == 200, response.text
    return response.text


def _counts(db: Path) -> tuple[int, int]:
    with sqlite3.connect(db) as conn:
        pointers = conn.execute("SELECT COUNT(*) FROM active_pointers").fetchone()[0]
        transitions = conn.execute("SELECT COUNT(*) FROM transitions").fetchone()[0]
    return pointers, transitions


# -- gating -----------------------------------------------------------------
def test_all_demo_routes_404_when_flag_unset(tmp_path, monkeypatch):
    endpoints = _endpoints(sys.executable, [str(REPO / "tests" / "fixtures" / "mcp_stdio_fixture.py")])
    with _make_client(tmp_path, monkeypatch, demo_ui="0", endpoints=endpoints) as client:
        assert client.get("/ui").status_code == 404
        assert client.post("/ui/scenarios/seed").status_code == 404
        assert client.get(f"/ui?token={CONSOLE}").status_code == 404


def test_missing_token_returns_401_without_dashboard(client):
    response = client.get("/ui")
    assert response.status_code == 401
    assert "token is required" in response.text
    assert "Registered tools" not in response.text


def test_invalid_token_returns_401(client):
    response = client.get("/ui?token=nope")
    assert response.status_code == 401


def test_token_exchange_sets_cookie_and_redirects(client):
    response = client.get(f"/ui?token={CONSOLE}", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/ui"
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert response.headers["referrer-policy"] == "no-referrer"
    assert response.headers["cache-control"] == "no-store"
    assert _page(client)


def test_console_token_is_rejected_on_api_routes(client):
    response = client.post(
        "/tools/echo/invoke",
        json={"input": {"message": "blue"}},
        headers={"Authorization": f"Bearer {CONSOLE}"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_csrf_nonce_is_required(client):
    _token(client)
    response = client.post("/ui/scenarios/invoke", data={"message": "blue"})
    assert response.status_code == 403
    assert "CSRF" in response.text


# -- page content -----------------------------------------------------------
def test_page_lists_gateway_endpoints_and_tools(client):
    _token(client)
    text = _page(client)
    assert "Tool Ops demo console" in text
    assert "mutates this gateway" in text
    assert "fixture-a" in text
    assert "up" in text
    assert "echo" in text
    assert "Seed and activate" in text
    assert "scripts/demo.sh" in text
    for name in ("Tokyo", "external", "cdn"):
        assert name not in text.lower()


def test_down_backend_does_not_break_page(tmp_path, monkeypatch):
    endpoints = {
        "broken": {
            "transport": "streamable_http",
            "url": "http://127.0.0.1:1/mcp",
            "qualified": True,
        }
    }
    with _make_client(tmp_path, monkeypatch, demo_ui="1", endpoints=endpoints) as client:
        _token(client)
        text = _page(client)
        assert "broken" in text
        assert "down" in text


# -- scenarios --------------------------------------------------------------
def _post(client: TestClient, path: str, fields: dict[str, str]):
    return client.post(path, data={**_csrf(client), **fields})


def test_seed_is_idempotent_and_invoke_runs(client, tmp_path):
    _token(client)
    first = _post(client, "/ui/scenarios/seed", {})
    assert first.status_code == 200, first.text
    assert "reuse version" not in first.text
    assert "already active" not in first.text
    assert "demo-1.0.0" in first.text

    pointers, transitions = _counts(tmp_path / "toolops.db")
    assert (pointers, transitions) == (1, 1)

    second = _post(client, "/ui/scenarios/seed", {})
    assert second.status_code == 200
    assert "reuse version" in second.text
    assert "already active" in second.text
    assert "generation unchanged" in second.text
    assert _counts(tmp_path / "toolops.db") == (1, 1)

    invoked = _post(client, "/ui/scenarios/invoke", {"message": "blue"})
    assert invoked.status_code == 200
    assert "demo-1.0.0" in invoked.text
    assert "blue" in invoked.text
    with sqlite3.connect(tmp_path / "toolops.db") as conn:
        rows = conn.execute(
            "SELECT principal, resolved_version FROM invocation_attempts"
        ).fetchall()
    assert rows and rows[-1] == ("demo-consumer", "demo-1.0.0")


def test_promote_v2_then_rollback(client, tmp_path):
    _token(client)
    _post(client, "/ui/scenarios/seed", {})
    response = _post(client, "/ui/scenarios/promote-rollback", {})
    assert response.status_code == 200
    assert "promote v2" in response.text
    assert "rollback v1" in response.text
    assert "demo-2.0.0" in response.text
    pointers, transitions = _counts(tmp_path / "toolops.db")
    assert transitions == 3  # seed, promote v2, rollback v1
    with sqlite3.connect(tmp_path / "toolops.db") as conn:
        version, generation = conn.execute(
            "SELECT version, generation FROM active_pointers WHERE name = 'echo'"
        ).fetchone()
    assert version == "demo-1.0.0"
    assert generation == 3


def test_invoke_rejects_message_over_128_characters(client):
    _token(client)
    response = _post(client, "/ui/scenarios/invoke", {"message": "x" * 129})
    assert response.status_code == 200
    assert "exceeds 128" in response.text
