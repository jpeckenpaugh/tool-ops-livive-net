"""Approval authorization vs. conflict-of-interest status codes."""

import json

import pytest
from fastapi.testclient import TestClient

from toolops.api.app import app

MANIFEST = """
manifest_version: 1
name: echo
version: 1.0.0
owner: alice
description: approval-code fixture
side_effects: read_only
scopes: []
secret_refs: []
limits:
  timeout_seconds: 5
  retries: 0
  rate_limit:
    requests: 10
    window_seconds: 60
approval:
  required: true
  approvers: [bob]
input_schema:
  $schema: https://json-schema.org/draft/2020-12/schema
  type: object
  properties:
    message: {type: string}
  required: [message]
  additionalProperties: false
output_schema:
  $schema: https://json-schema.org/draft/2020-12/schema
  type: object
  properties:
    message: {type: string}
  required: [message]
  additionalProperties: false
binding:
  type: mcp
  mcp:
    endpoint: fixture-a
    tool_name: echo
    protocol_version: "2025-11-25"
    projection:
      message: message
"""


@pytest.fixture
def client(tmp_path, monkeypatch):
    tokens = {
        # alice owns the manifest and also holds the approver role.
        "tok_owner": {"principal": "alice", "roles": ["owner", "approver"], "scopes": []},
        # dave may approve in general, but is not on this tool's approver list.
        "tok_other_approver": {"principal": "dave", "roles": ["approver"], "scopes": []},
    }
    (tmp_path / "tokens.json").write_text(json.dumps(tokens), "utf-8")
    (tmp_path / "audit.key").write_text("a" * 64, "utf-8")
    (tmp_path / "endpoints.json").write_text(
        json.dumps({"fixture-a": {"transport": "stdio", "command": "/bin/true"}}), "utf-8"
    )
    monkeypatch.setenv("TOOLOPS_DB", str(tmp_path / "toolops.db"))
    monkeypatch.setenv("TOOLOPS_TOKENS", str(tmp_path / "tokens.json"))
    monkeypatch.setenv("TOOLOPS_AUDIT_KEY", str(tmp_path / "audit.key"))
    monkeypatch.setenv("TOOLOPS_ENDPOINTS", str(tmp_path / "endpoints.json"))
    monkeypatch.setenv("TOOLOPS_PROBE_INTERVAL", "0")
    with TestClient(app) as test_client:
        yield test_client


def _register(client: TestClient) -> None:
    response = client.post(
        "/tools/echo/versions",
        json={"manifest": MANIFEST},
        headers={"Authorization": "Bearer tok_owner"},
    )
    assert response.status_code == 201, response.text


def _approve(client: TestClient, token: str):
    return client.post(
        "/tools/echo/versions/1.0.0/approve",
        json={},
        headers={"Authorization": f"Bearer {token}"},
    )


def test_non_approver_gets_403(client):
    _register(client)
    response = _approve(client, "tok_other_approver")
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "not_an_approver"


def test_self_approval_still_gets_409(client):
    _register(client)
    response = _approve(client, "tok_owner")
    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "self_approval"
