"""Scenario 9 secondary evidence: the periodic drift sampler (R-08.6).

Runs against a dedicated gateway started with TOOLOPS_PROBE_INTERVAL=2 and a
separate database by ``scripts/verify.sh``.
"""

from __future__ import annotations

import time
from pathlib import Path

from support import ROOT

ECHO_B = ROOT / "configs" / "manifests" / "echo-fixture-b.yaml"
CONTROL = ROOT / "var" / "fixture-b.txt"


def test_scenario_09_periodic_sampler(check):
    with check("s09-drift", "periodic-sampler") as ev:
        CONTROL.unlink(missing_ok=True)
        manifest = ECHO_B.read_text("utf-8").replace("version: 2.0.0", "version: 1.0.0")
        registered = ev.call(
            "POST", "/tools/echo/versions", "owner", {"manifest": manifest}
        )
        assert registered["status"] == 201, registered

        evaluated = ev.call(
            "POST", "/tools/echo/versions/1.0.0/evaluate", "owner", {}
        )
        assert evaluated["status"] == 200 and evaluated["body"]["status"] == "passed", evaluated
        approved = ev.call(
            "POST",
            "/tools/echo/versions/1.0.0/approve",
            "approver",
            {"evaluation_id": evaluated["body"]["run_id"]},
        )
        assert approved["status"] == 200, approved
        promoted = ev.call(
            "POST",
            "/tools/echo/promote",
            "approver",
            {"version": "1.0.0", "expected_generation": 0, "reason": "sampler fixture"},
        )
        assert promoted["status"] == 200, promoted
        assert promoted["body"]["generation"] == 1

        CONTROL.write_text("green\n", "utf-8")
        deadline = time.monotonic() + 25
        findings: list[dict] = []
        inspected = None
        while time.monotonic() < deadline:
            inspected = ev.call("GET", "/tools/echo/versions/1.0.0", "owner")
            assert inspected["status"] == 200
            findings = inspected["body"]["drift"]
            if findings:
                break
            time.sleep(1)
        CONTROL.unlink(missing_ok=True)

        assert findings, "periodic sampler recorded no drift finding within 25s"
        finding = findings[-1]
        assert finding["kind"] == "periodic_golden_regression", finding
        assert finding["version"] == "1.0.0"
        assert finding["generation"] == 1
        assert finding["evidence_id"] is None
        assert '"expected": "blue"' in finding["detail"]

        ev.capture_metrics(
            ['toolops_drift_findings_total{tool="echo"}']
        )
        assert (
            'toolops_drift_findings_total{tool="echo"}' in "\n".join(ev.metrics_lines)
        )
        ev.note("Gateway ran with TOOLOPS_PROBE_INTERVAL=2 and its own database.")
        ev.note("On-demand evidence is in var/verify08/s09-drift/on-demand-golden-regression/.")
