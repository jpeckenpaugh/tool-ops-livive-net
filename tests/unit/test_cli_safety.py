"""CLI policy and runner safety: denials must not spawn a process."""

import json
import subprocess

import pytest

from toolops.errors import DeadlineExceeded, PolicyDenied
from toolops.policy import validate_cli_input
from toolops.runner.sandbox import run_cli


def _profile(binary: str, working_dir: str) -> dict:
    return {
        "name": "verdict",
        "revision": "1",
        "binary": binary,
        "working_dir": working_dir,
        "env": ["PATH"],
        "timeout_seconds": 5,
        "max_output_bytes": 65536,
        "args": [
            {
                "kind": "flag",
                "name": "value",
                "flag": "--value",
                "required": True,
                "type": "enum",
                "allowed": ["blue", "unfavorable"],
            }
        ],
    }


def _executable(tmp_path, body: str) -> str:
    script = tmp_path / "tool.py"
    script.write_text("#!/usr/bin/env python3\n" + body, "utf-8")
    script.chmod(0o755)
    return str(script)


def test_policy_denies_value_outside_the_profile():
    profile = _profile("/bin/true", "/tmp")
    with pytest.raises(PolicyDenied):
        validate_cli_input(profile, {"value": "forbidden"})


def test_policy_denial_never_calls_popen(monkeypatch, tmp_path):
    profile = _profile(_executable(tmp_path, "print('{}')\n"), str(tmp_path))
    calls = []

    def guarded(*args, **kwargs):
        calls.append(args)
        raise AssertionError("a denied request must not spawn a process")

    monkeypatch.setattr(subprocess, "Popen", guarded)
    with pytest.raises(PolicyDenied):
        run_cli(profile, {"value": "forbidden"}, timeout_seconds=2)
    assert calls == []


def test_allowed_value_runs_and_returns_json(tmp_path):
    profile = _profile(
        _executable(tmp_path, "import json; print(json.dumps({'verdict': 'unfavorable'}))\n"),
        str(tmp_path),
    )
    result = run_cli(profile, {"value": "blue"}, timeout_seconds=5)
    assert result.exit_code == 0
    assert json.loads(result.stdout) == {"verdict": "unfavorable"}


def test_timeout_kills_the_process_group(tmp_path):
    profile = _profile(
        _executable(tmp_path, "import time; time.sleep(10)\n"), str(tmp_path)
    )
    with pytest.raises(DeadlineExceeded):
        run_cli(profile, {"value": "blue"}, timeout_seconds=0.3)
