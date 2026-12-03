"""Scenario 11: reproduce the lifecycle from a real clone of the verified snapshot.

Runs without the main gateway. ``scripts/verify.sh`` invokes this module as its
own pytest phase after stopping the scenario gateway.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import sqlite3
import subprocess
import time
from pathlib import Path

from support import EVIDENCE, ROOT

REQUESTED = os.environ.get("TOOLOPS_VERIFY_SNAPSHOT", "").strip()
PORT = int(os.environ.get("TOOLOPS_VERIFY_CLONE_PORT", "8097"))
DIRECTORY = EVIDENCE / "s11-clean-clone" / "clone-demo"


def _git(*args: str, cwd: Path = ROOT) -> str:
    return subprocess.check_output(
        ["git", "-C", str(cwd), *args], text=True
    ).strip()


def _write(name: str, text: str) -> None:
    (DIRECTORY / name).write_text(text, "utf-8")


def _port_closed(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1)
        return sock.connect_ex(("127.0.0.1", port)) != 0


def _state_counts(db: Path) -> dict:
    if not db.exists():
        return {}
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        return {
            table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in (
                "tool_versions",
                "evidence",
                "approvals",
                "transitions",
                "invocation_attempts",
                "drift_findings",
            )
        }
    finally:
        connection.close()


def test_scenario_11_clean_checkout_clone():
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    clone_root = EVIDENCE / "clean"
    repo = clone_root / "repo"
    error: str | None = None
    try:
        requested = REQUESTED or _git("rev-parse", "HEAD")
        _write("snapshot.txt", f"requested={requested}\n")

        if repo.exists():
            shutil.rmtree(repo)
        clone_root.mkdir(parents=True, exist_ok=True)
        cloned = subprocess.run(
            ["git", "clone", "--quiet", str(ROOT), str(repo)],
            capture_output=True,
            text=True,
            timeout=180,
        )
        _write("clone.log", cloned.stdout + cloned.stderr)
        assert cloned.returncode == 0, "git clone failed"

        cloned_head = _git("rev-parse", "HEAD", cwd=repo)
        if cloned_head != requested:
            checkout = subprocess.run(
                ["git", "-C", str(repo), "checkout", "--quiet", requested],
                capture_output=True,
                text=True,
                timeout=120,
            )
            _write("checkout.log", checkout.stdout + checkout.stderr)
            assert checkout.returncode == 0, f"git checkout {requested} failed"
        actual = _git("rev-parse", "HEAD", cwd=repo)
        _write("snapshot.txt", f"requested={requested}\nactual={actual}\n")
        assert actual == requested, f"clone HEAD {actual} is not the requested snapshot {requested}"
        assert not (repo / "var" / "toolops.db").exists(), "clone carried a database"

        install = subprocess.run(
            ["./scripts/install.sh"],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=900,
        )
        _write("install.log", install.stdout + install.stderr)
        assert install.returncode == 0, "scripts/install.sh failed in the clean clone"

        environment = dict(os.environ)
        for name in (
            "TOOLOPS_DB",
            "TOOLOPS_TOKENS",
            "TOOLOPS_ENDPOINTS",
            "TOOLOPS_PROFILES",
            "TOOLOPS_SUITES",
            "TOOLOPS_AUDIT_KEY",
            "TOOLOPS_PROBE_INTERVAL",
            "TOOLOPS_VERIFY_URL",
            "TOOLOPS_VERIFY_EVIDENCE",
        ):
            environment.pop(name, None)
        environment["TOOLOPS_PORT"] = str(PORT)
        environment["TOOLOPS_URL"] = f"http://127.0.0.1:{PORT}"

        demo = subprocess.run(
            ["./scripts/demo.sh"],
            cwd=repo,
            capture_output=True,
            text=True,
            timeout=600,
            env=environment,
        )
        _write("demo.log", demo.stdout + "\n--- stderr ---\n" + demo.stderr)
        assert demo.returncode == 0, "scripts/demo.sh failed in the clean clone"
        assert "Demo complete." in demo.stdout
        assert "policy_denied" in demo.stdout
        assert "18:00" in demo.stdout, "Time conversion result missing from demo output"

        time.sleep(1)
        assert _port_closed(PORT), f"clone demo left port {PORT} listening"

        counts = _state_counts(repo / "var" / "toolops.db")
        _write("audit.json", json.dumps({"state_counts": counts}, indent=2, sort_keys=True) + "\n")
        assert counts.get("transitions", 0) >= 4, counts
        assert counts.get("drift_findings", 0) >= 1, counts
        assert counts.get("invocation_attempts", 0) >= 5, counts
        _write(
            "notes.txt",
            "Real clone of the verified snapshot; fresh database; local uv path "
            "(D-PM-04). Stdio MCP fixtures only (D-PM-05).\n",
        )
    except BaseException as exc:
        error = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        _write("result.txt", ("FAIL: " + error if error else "PASS") + "\n")
