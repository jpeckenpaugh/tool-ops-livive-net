"""Offline tests for the ``toolops`` operator CLI.

Covers argument parsing, the fixed R-07.4 exit-code map, error rendering, token
handling, manifest pass-through, and the two-route ``inspect`` chain. No test
opens a socket: the gateway client is replaced with a recording fake.
"""

from __future__ import annotations

import json

import pytest

from toolops.cli import main as cli
from toolops.cli.client import (
    EXIT_BY_STATUS,
    Response,
    exit_code_for,
)


class FakeGateway:
    def __init__(self, responses: list[Response]) -> None:
        self.responses = list(responses)
        self.calls: list[tuple[str, str, dict | None]] = []

    def request(self, method: str, path: str, body: dict | None = None) -> Response:
        self.calls.append((method, path, body))
        if not self.responses:
            raise AssertionError(f"unexpected request: {method} {path}")
        return self.responses.pop(0)


def _response(status: int, body: object | None) -> Response:
    text = json.dumps(body) if body is not None else ""
    return Response(status=status, text=text, payload=body)


def _install(monkeypatch, fake: FakeGateway) -> FakeGateway:
    monkeypatch.setattr(cli, "_gateway", lambda args: fake)
    return fake


# -- exit-code map ----------------------------------------------------------
@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (200, 0),
        (201, 0),
        (204, 0),
        (401, 3),
        (403, 4),
        (404, 5),
        (409, 6),
        (422, 7),
        (429, 8),
        (502, 9),
        (503, 9),
        (504, 9),
        (500, 10),
        # Unlisted statuses are unclassified, never guessed from the code string.
        (400, 10),
        (405, 10),
        (418, 10),
    ],
)
def test_exit_code_map(status, expected):
    assert exit_code_for(status) == expected


def test_map_covers_every_ruling_status():
    assert set(EXIT_BY_STATUS) == {401, 403, 404, 409, 422, 429, 500, 502, 503, 504}


# -- argument parsing -------------------------------------------------------
def test_parser_accepts_every_command():
    parser = cli.build_parser()
    cases = [
        (["serve"], "serve"),
        (["discover", "-a", "fixture-a"], "discover"),
        (["register", "configs/manifests/echo-fixture-a.yaml"], "register"),
        (["eval", "echo", "1.0.0"], "eval"),
        (["reject", "echo", "1.0.0", "--reason", "bad"], "reject"),
        (["approve", "echo", "1.0.0"], "approve"),
        (["promote", "echo", "1.0.0", "--expected-generation", "0"], "promote"),
        (
            ["rollback", "echo", "1.0.0", "--expected-generation", "2", "--reason", "drift"],
            "rollback",
        ),
        (["inspect", "echo"], "inspect"),
        (["inspect", "echo", "--version", "1.0.0"], "inspect"),
    ]
    for argv, command in cases:
        args = parser.parse_args(argv)
        assert args.command == command
        assert callable(args.handler)


def test_parser_promote_requires_expected_generation():
    parser = cli.build_parser()
    with pytest.raises(SystemExit) as exc:
        parser.parse_args(["promote", "echo", "1.0.0"])
    assert exc.value.code == 2


def test_parser_reject_requires_reason():
    parser = cli.build_parser()
    with pytest.raises(SystemExit) as exc:
        parser.parse_args(["reject", "echo", "1.0.0"])
    assert exc.value.code == 2


def test_parser_defaults():
    parser = cli.build_parser()
    args = parser.parse_args(["eval", "echo", "1.0.0"])
    assert args.suite is None
    assert args.json is False
    assert args.token_file is None
    assert args.timeout == 120.0


def test_json_flag_is_per_command():
    parser = cli.build_parser()
    assert parser.parse_args(["inspect", "echo", "--json"]).json is True
    assert parser.parse_args(["inspect", "echo"]).json is False


# -- token handling ---------------------------------------------------------
def test_token_file_wins_over_environment(tmp_path, monkeypatch):
    token_file = tmp_path / "token"
    token_file.write_text("from-file\n", "utf-8")
    monkeypatch.setenv("TOOLOPS_TOKEN", "from-env")
    parser = cli.build_parser()
    args = parser.parse_args(["inspect", "echo", "--token-file", str(token_file)])
    assert cli.resolve_token(args) == "from-file"


def test_missing_token_is_a_usage_error(monkeypatch, capsys):
    monkeypatch.delenv("TOOLOPS_TOKEN", raising=False)
    assert cli.main(["inspect", "echo"]) == 2
    assert "TOOLOPS_TOKEN" in capsys.readouterr().err


def test_empty_token_file_is_a_usage_error(tmp_path, capsys):
    token_file = tmp_path / "token"
    token_file.write_text("  \n", "utf-8")
    assert cli.main(["inspect", "echo", "--token-file", str(token_file)]) == 2
    assert "empty" in capsys.readouterr().err


# -- manifest pass-through --------------------------------------------------
def test_register_sends_yaml_verbatim_and_derives_path(tmp_path, monkeypatch):
    text = (
        "manifest_version: 1\n"
        "name: echo\n"
        "version: 9.9.9\n"
        "owner: alice\n"
    )
    manifest = tmp_path / "echo.yaml"
    manifest.write_text(text, "utf-8")
    fake = _install(
        monkeypatch,
        FakeGateway([_response(201, {"name": "echo", "version": "9.9.9", "status": "draft"})]),
    )

    assert cli.main(["register", str(manifest)]) == 0
    method, path, body = fake.calls[0]
    assert (method, path) == ("POST", "/tools/echo/versions")
    assert body == {"manifest": text}


def test_register_rejects_manifest_without_name(tmp_path, capsys):
    manifest = tmp_path / "broken.yaml"
    manifest.write_text("manifest_version: 1\n", "utf-8")
    assert cli.main(["register", str(manifest)]) == 2
    assert "name" in capsys.readouterr().err


# -- error mapping through main --------------------------------------------
def test_conflict_maps_to_exit_6_and_is_not_retried(monkeypatch, capsys):
    envelope = {
        "error": {
            "code": "stale_generation",
            "message": "expected generation does not match",
            "generation": 3,
        }
    }
    fake = _install(monkeypatch, FakeGateway([_response(409, envelope)]))

    code = cli.main(
        ["promote", "echo", "1.0.0", "--expected-generation", "2"]
    )
    assert code == 6
    err = capsys.readouterr().err
    assert "409" in err and "stale_generation" in err and "generation=3" in err
    assert len(fake.calls) == 1  # no automatic retry


def test_error_json_prints_server_body_verbatim(monkeypatch, capsys):
    envelope = {"error": {"code": "policy_denied", "message": "no", "request_id": "r1"}}
    _install(monkeypatch, FakeGateway([_response(403, envelope)]))

    assert cli.main(["inspect", "verdict", "--json"]) == 4
    captured = capsys.readouterr()
    assert captured.out.strip() == json.dumps(envelope)
    assert captured.err == ""


def test_transport_failure_maps_to_exit_1(monkeypatch, capsys):
    from toolops.cli.client import TransportError

    class Broken:
        def request(self, method, path, body=None):
            raise TransportError("ConnectError: refused")

    monkeypatch.setattr(cli, "_gateway", lambda args: Broken())
    assert cli.main(["inspect", "echo"]) == 1
    assert "transport failure" in capsys.readouterr().err


# -- inspect chaining -------------------------------------------------------
def test_inspect_chains_consumer_then_owner_route(monkeypatch, capsys):
    consumer = {
        "name": "echo",
        "active": {"version": "1.0.0", "generation": 3, "digest": "d" * 64},
    }
    owner = {
        "name": "echo",
        "version": "1.0.0",
        "active": {"version": "1.0.0", "generation": 3},
        "digest": "d" * 64,
        "status": "approved",
        "owner": "alice",
        "evidence": [
            {"kind": "evaluation", "status": "passed", "created_at": "t1"},
            {"kind": "promotion_probe", "status": "passed", "created_at": "t2"},
        ],
        "approvals": [
            {"decision": "approved", "actor": "bob", "created_at": "t1", "reason": "ok"}
        ],
        "drift": [
            {"kind": "golden_regression", "version": "1.0.0", "generation": 2,
             "created_at": "t3", "detail": "blue != green"}
        ],
    }
    fake = _install(
        monkeypatch, FakeGateway([_response(200, consumer), _response(200, owner)])
    )

    assert cli.main(["inspect", "echo"]) == 0
    assert [call[1] for call in fake.calls] == [
        "/tools/echo",
        "/tools/echo/versions/1.0.0",
    ]
    out = capsys.readouterr().out
    assert "generation 3" in out
    assert "evidence: 2" in out
    assert "drift findings: 1" in out
    assert "golden_regression" in out


def test_inspect_without_active_version_uses_one_route(monkeypatch, capsys):
    fake = _install(
        monkeypatch,
        FakeGateway([_response(200, {"name": "echo", "active": None})]),
    )

    assert cli.main(["inspect", "echo"]) == 0
    assert len(fake.calls) == 1
    out = capsys.readouterr().out
    assert "active: none" in out
    assert "version-list route" in out


def test_inspect_with_explicit_version_skips_consumer_route(monkeypatch, capsys):
    owner = {
        "name": "echo",
        "version": "2.0.0",
        "active": None,
        "evidence": [{"kind": "evaluation", "status": "failed", "created_at": "t1"}],
        "approvals": [],
        "drift": [],
    }
    fake = _install(monkeypatch, FakeGateway([_response(200, owner)]))

    assert cli.main(["inspect", "echo", "--version", "2.0.0"]) == 0
    assert [call[1] for call in fake.calls] == ["/tools/echo/versions/2.0.0"]
    out = capsys.readouterr().out
    assert "evidence: 1" in out
    assert "evaluation failed" in out


def test_inspect_does_not_chain_when_active_version_unknown(monkeypatch):
    fake = _install(
        monkeypatch,
        FakeGateway([_response(200, {"name": "echo", "active": {"generation": 1}})]),
    )

    assert cli.main(["inspect", "echo"]) == 0
    assert len(fake.calls) == 1


# -- server success body passthrough ---------------------------------------
def test_json_success_prints_body_verbatim(monkeypatch, capsys):
    body = {"name": "echo", "version": "1.0.0", "status": "approved",
            "approval_id": "a1", "evaluation_id": "e1"}
    _install(monkeypatch, FakeGateway([_response(200, body)]))

    assert cli.main(["approve", "echo", "1.0.0", "--json"]) == 0
    assert capsys.readouterr().out.strip() == json.dumps(body)
