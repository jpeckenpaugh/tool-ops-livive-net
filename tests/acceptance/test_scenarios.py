"""Acceptance scenarios 2-8 and 10 against one live gateway.

Scenario 1 is recorded by ``scripts/verify.sh`` as not exercised (R-08.1).
Scenario 9 lives in ``test_periodic_sampler.py``; scenario 11 in
``test_scenario_11.py``. Scenario 9's on-demand evidence is here.
"""

from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from support import EVIDENCE, ROOT

ECHO_A = ROOT / "configs" / "manifests" / "echo-fixture-a.yaml"
ECHO_B = ROOT / "configs" / "manifests" / "echo-fixture-b.yaml"
VERDICT = ROOT / "configs" / "manifests" / "verdict-cli.yaml"
CONTROL = ROOT / "var" / "fixture-b.txt"


def _manifest(path: Path) -> str:
    return path.read_text("utf-8")


def _endpoint_file() -> Path:
    return Path(__import__("os").environ["TOOLOPS_VERIFY_ENDPOINTS"])


def _clear_control() -> None:
    CONTROL.unlink(missing_ok=True)


def _require(state: dict, key: str) -> str:
    if key not in state:
        raise AssertionError(f"prerequisite {key} absent; an earlier scenario failed")
    return state[key]


def test_scenario_02_mcp_registration(check, state):
    with check("s02-mcp-registration", "discovery-and-draft") as ev:
        discovered = ev.call("POST", "/discover", "owner", {"alias": "fixture-a"})
        assert discovered["status"] == 200, discovered
        body = discovered["body"]
        assert body["alias"] == "fixture-a"
        assert body["protocol"] == "2025-11-25"
        names = {tool["name"] for tool in body["tools"]}
        assert {"echo", "convert_time"} <= names
        assert all(tool["input_schema_digest"] for tool in body["tools"])

        registered = ev.call(
            "POST", "/tools/echo/versions", "owner", {"manifest": _manifest(ECHO_A)}
        )
        assert registered["status"] == 201, registered
        assert registered["body"]["status"] == "draft"
        assert registered["body"]["version"] == "1.0.0"

        draft = ev.call("GET", "/tools/echo/versions/1.0.0", "owner")
        assert draft["status"] == 200
        assert draft["body"]["manifest"]["binding"]["mcp"]["endpoint"] == "fixture-a"
        assert draft["body"]["digest"] == registered["body"]["digest"]

        public = ev.call("GET", "/tools/echo", "consumer")
        assert public["status"] == 200
        assert public["body"]["active"] is None

        ev.note("Registered against the qualified stdio fixture alias fixture-a.")
        ev.note("D-PM-05: the live Everything release is configured but unqualified.")
        state["echo_v1"] = "1.0.0"
        state["echo_digest"] = registered["body"]["digest"]


def test_scenario_03_cli_registration(check, state):
    with check("s03-cli-registration", "allowlisted-profile") as ev:
        registered = ev.call(
            "POST", "/tools/verdict/versions", "owner", {"manifest": _manifest(VERDICT)}
        )
        assert registered["status"] == 201, registered
        assert registered["body"]["status"] == "draft"

        inspected = ev.call("GET", "/tools/verdict/versions/1.0.0", "owner")
        assert inspected["status"] == 200
        binding = inspected["body"]["manifest"]["binding"]
        assert binding["type"] == "cli"
        assert binding["cli"]["profile"] == "verdict"
        assert binding["cli"]["profile_revision"] == "1"

        tampered = re.sub(
            r'profile_digest: "[0-9a-f]{64}"',
            'profile_digest: "' + "0" * 64 + '"',
            _manifest(VERDICT),
        ).replace("version: 1.0.0", "version: 1.0.1")
        bad = ev.call(
            "POST", "/tools/verdict/versions", "owner", {"manifest": tampered}
        )
        assert bad["status"] == 422, bad
        assert bad["body"]["error"]["code"] == "invalid_input"

        ev.note("R-08.4 token map supplies the approver and consumer principals.")
        state["verdict_version"] = "1.0.0"


def test_scenario_04_evaluation(check, state):
    with check("s04-evaluation", "contract-golden-evidence") as ev:
        version = _require(state, "echo_v1")
        evaluated = ev.call(
            "POST", f"/tools/echo/versions/{version}/evaluate", "owner", {}
        )
        assert evaluated["status"] == 200, evaluated
        body = evaluated["body"]
        assert body["status"] == "passed", body
        assert body["suite_revision"] == "echo-v1"
        names = [item["check"] for item in body["checks"]]
        assert names == [
            "compatibility",
            "golden:blue",
            "negative:missing-message",
            "negative:wrong-type",
            "latency_budget",
        ], names
        assert all(item["status"] == "passed" for item in body["checks"])

        inspected = ev.call("GET", f"/tools/echo/versions/{version}", "owner")
        assert inspected["status"] == 200
        evidence = inspected["body"]["evidence"]
        evaluation = next(row for row in evidence if row["id"] == body["run_id"])
        assert evaluation["kind"] == "evaluation"
        assert evaluation["status"] == "passed"
        assert evaluation["manifest_digest"] == inspected["body"]["digest"]
        assert evaluation["suite_revision"] == "echo-v1"
        assert evaluation["policy_revision"]

        ev.add_audit([])
        state["echo_eval_id"] = body["run_id"]


def test_scenario_05_failure_and_unsafe_cli(check, state):
    with check("s05-rejection-and-unsafe-cli", "failed-eval-and-policy-denial") as ev:
        _clear_control()
        candidate = re.sub(
            r"(?m)^name: echo$", "name: candidate", _manifest(ECHO_B)
        ).replace("version: 2.0.0", "version: 1.0.0")
        registered = ev.call(
            "POST", "/tools/candidate/versions", "owner", {"manifest": candidate}
        )
        assert registered["status"] == 201, registered

        passing = ev.call(
            "POST", "/tools/candidate/versions/1.0.0/evaluate", "owner", {"suite": "echo"}
        )
        assert passing["status"] == 200
        assert passing["body"]["status"] == "passed", passing

        CONTROL.write_text("green\n", "utf-8")
        failing = ev.call(
            "POST", "/tools/candidate/versions/1.0.0/evaluate", "owner", {"suite": "echo"}
        )
        assert failing["status"] == 200
        assert failing["body"]["status"] == "failed", failing
        golden = next(
            item for item in failing["body"]["checks"] if item["check"] == "golden:blue"
        )
        assert golden["status"] == "failed"
        assert golden["expected"] == "blue"
        assert golden.get("observed_sha256")

        promoted = ev.call(
            "POST",
            "/tools/candidate/promote",
            "approver",
            {"version": "1.0.0", "expected_generation": 0, "reason": "blocked"},
        )
        assert promoted["status"] == 409, promoted
        assert promoted["body"]["error"]["code"] == "not_approved"

        rejected = ev.call(
            "POST",
            "/tools/candidate/versions/1.0.0/reject",
            "approver",
            {"reason": "golden:blue failed after a controlled backend change"},
        )
        assert rejected["status"] == 200, rejected
        assert rejected["body"]["status"] == "rejected"

        # Activate the CLI fixture, then attempt a profile-forbidden value.
        verdict_version = _require(state, "verdict_version")
        evaluated = ev.call(
            "POST", f"/tools/verdict/versions/{verdict_version}/evaluate", "owner", {}
        )
        assert evaluated["status"] == 200 and evaluated["body"]["status"] == "passed"
        approved = ev.call(
            "POST",
            f"/tools/verdict/versions/{verdict_version}/approve",
            "approver",
            {"evaluation_id": evaluated["body"]["run_id"]},
        )
        assert approved["status"] == 200, approved
        promoted_cli = ev.call(
            "POST",
            "/tools/verdict/promote",
            "approver",
            {"version": verdict_version, "expected_generation": 0},
        )
        assert promoted_cli["status"] == 200, promoted_cli
        assert promoted_cli["body"]["generation"] == 1

        denied = ev.call(
            "POST", "/tools/verdict/invoke", "consumer", {"input": {"value": "forbidden"}}
        )
        assert denied["status"] == 403, denied
        error = denied["body"]["error"]
        assert error["code"] == "policy_denied"
        assert error.get("request_id")
        assert error.get("version") == verdict_version
        assert error.get("generation") == 1
        state["verdict_denied_request"] = error["request_id"]

        _clear_control()
        ev.note("Zero child starts: tests/unit/test_cli_safety.py::test_policy_denial_never_calls_popen")
        ev.note("Unit JUnit XML: var/verify08/junit-unit.xml")
        state["candidate_version"] = "1.0.0"


def test_scenario_06_promotion_and_race(check, state, db_query, api):
    with check("s06-promotion", "race-and-authorization") as ev:
        version = _require(state, "echo_v1")
        approved = ev.call(
            "POST",
            f"/tools/echo/versions/{version}/approve",
            "approver",
            {"evaluation_id": _require(state, "echo_eval_id"), "reason": "goldens pass"},
        )
        assert approved["status"] == 200, approved

        promoted = ev.call(
            "POST",
            "/tools/echo/promote",
            "approver",
            {"version": version, "expected_generation": 0, "reason": "first activation"},
        )
        assert promoted["status"] == 200, promoted
        assert promoted["body"]["generation"] == 1

        _clear_control()
        v2 = _manifest(ECHO_B)
        registered = ev.call("POST", "/tools/echo/versions", "owner", {"manifest": v2})
        assert registered["status"] == 201, registered
        evaluated = ev.call(
            "POST", "/tools/echo/versions/2.0.0/evaluate", "owner", {}
        )
        assert evaluated["status"] == 200 and evaluated["body"]["status"] == "passed"
        approved2 = ev.call(
            "POST",
            "/tools/echo/versions/2.0.0/approve",
            "approver",
            {"evaluation_id": evaluated["body"]["run_id"]},
        )
        assert approved2["status"] == 200, approved2

        def promote_once():
            return api.call(
                "POST",
                "/tools/echo/promote",
                role="approver",
                body={
                    "version": "2.0.0",
                    "expected_generation": 1,
                    "reason": "concurrent activation",
                },
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(promote_once), pool.submit(promote_once)]
            results = [future.result(timeout=90) for future in futures]
        for result in results:
            ev.exchanges.append(
                {
                    "method": "POST",
                    "path": "/tools/echo/promote",
                    "role": "approver",
                    "principal": "bob",
                    "status": result["status"],
                    "body": result["body"],
                }
            )
        statuses = sorted(result["status"] for result in results)
        assert statuses == [200, 409], [(r["status"], r["body"]) for r in results]
        conflict = next(result for result in results if result["status"] == 409)
        assert conflict["body"]["error"]["code"] == "stale_generation"

        pointer = ev.call("GET", "/tools/echo", "consumer")
        assert pointer["status"] == 200
        assert pointer["body"]["active"]["version"] == "2.0.0"
        assert pointer["body"]["active"]["generation"] == 2

        # R-08.4: self-approval and approver-list refusals over live HTTP.
        self_manifest = re.sub(
            r"(?m)^name: echo$", "name: selfcheck", _manifest(ECHO_A)
        ).replace("owner: alice", "owner: erin")
        self_registered = ev.call(
            "POST", "/tools/selfcheck/versions", "dual", {"manifest": self_manifest}
        )
        assert self_registered["status"] == 201, self_registered
        self_denied = ev.call(
            "POST", "/tools/selfcheck/versions/1.0.0/approve", "dual", {}
        )
        assert self_denied["status"] == 409, self_denied
        assert self_denied["body"]["error"]["code"] == "self_approval"

        list_manifest = re.sub(
            r"(?m)^name: echo$", "name: listcheck", _manifest(ECHO_A)
        )
        list_registered = ev.call(
            "POST", "/tools/listcheck/versions", "owner", {"manifest": list_manifest}
        )
        assert list_registered["status"] == 201, list_registered
        list_denied = ev.call(
            "POST", "/tools/listcheck/versions/1.0.0/approve", "other_approver", {}
        )
        assert list_denied["status"] == 403, list_denied
        assert list_denied["body"]["error"]["code"] == "not_an_approver"

        transitions = db_query(
            "SELECT old_version, new_version, old_generation, new_generation, actor,"
            " reason FROM transitions WHERE name = 'echo' ORDER BY new_generation"
        )
        ev.add_audit({"transitions": transitions})
        assert [(row["new_version"], row["new_generation"]) for row in transitions] == [
            ("1.0.0", 1),
            ("2.0.0", 2),
        ]
        state["echo_v2"] = "2.0.0"


def test_scenario_07_invocation(check, state):
    with check("s07-invocation", "normalized-response-and-pin") as ev:
        invoked = ev.call(
            "POST", "/tools/echo/invoke", "consumer", {"input": {"message": "blue"}}
        )
        assert invoked["status"] == 200, invoked
        body = invoked["body"]
        assert body["output"] == {"message": "blue"}
        assert body["version"] == "2.0.0"
        assert body["generation"] == 2
        assert body["request_id"]

        pinned = ev.call(
            "POST",
            "/tools/echo/invoke",
            "consumer",
            {"input": {"message": "blue"}, "version": "1.0.0"},
        )
        assert pinned["status"] == 409, pinned
        error = pinned["body"]["error"]
        assert error["code"] == "inactive_version_pin"
        assert error.get("version") == "2.0.0"
        assert error.get("generation") == 2
        ev.note(
            "409 inactive_version_pin carries version and generation; docs/api.md marks "
            "request_id optional on errors, so its absence is recorded, not failed."
        )

        unknown = ev.call(
            "POST",
            "/tools/echo/invoke",
            "consumer",
            {"input": {"message": "blue"}, "version": "9.9.9"},
        )
        assert unknown["status"] == 404, unknown
        assert unknown["body"]["error"]["code"] == "unknown_version"

        state["invoke_request"] = body["request_id"]


def test_scenario_09_on_demand_drift(check, state, db_query):
    with check("s09-drift", "on-demand-golden-regression") as ev:
        _require(state, "echo_v2")
        CONTROL.write_text("green\n", "utf-8")
        evaluated = ev.call(
            "POST", "/tools/echo/versions/2.0.0/evaluate", "owner", {}
        )
        assert evaluated["status"] == 200
        assert evaluated["body"]["status"] == "failed", evaluated
        golden = next(
            item for item in evaluated["body"]["checks"] if item["check"] == "golden:blue"
        )
        assert golden["status"] == "failed"
        assert golden["expected"] == "blue"
        assert golden.get("observed_sha256")

        inspected = ev.call("GET", "/tools/echo/versions/2.0.0", "owner")
        assert inspected["status"] == 200
        findings = inspected["body"]["drift"]
        assert findings, inspected["body"]
        finding = findings[-1]
        assert finding["kind"] == "golden_regression"
        assert finding["version"] == "2.0.0"
        assert finding["generation"] == 2
        detail = json.loads(finding["detail"])
        assert detail["expected"] == "blue"
        assert detail["observed_sha256"]
        assert finding["evidence_id"] == evaluated["body"]["run_id"]

        persisted = db_query(
            "SELECT kind, version, generation, evidence_id FROM drift_findings"
            " WHERE name = 'echo' ORDER BY created_at"
        )
        ev.add_audit({"drift_findings": persisted})
        state["drift_finding_id"] = finding["id"]
        state["drift_evidence_id"] = evaluated["body"]["run_id"]
        # Control file stays perturbed for scenario 10's failed target probe.


def test_scenario_10_rollback(check, state, db_query):
    with check("s10-rollback", "pointer-history-and-failed-probe") as ev:
        reason = f"rollback after {_require(state, 'drift_finding_id')} golden regression"
        rolled = ev.call(
            "POST",
            "/tools/echo/rollback",
            "approver",
            {"version": "1.0.0", "expected_generation": 2, "reason": reason},
        )
        assert rolled["status"] == 200, rolled
        assert rolled["body"]["version"] == "1.0.0"
        assert rolled["body"]["generation"] == 3

        invoked = ev.call(
            "POST", "/tools/echo/invoke", "consumer", {"input": {"message": "blue"}}
        )
        assert invoked["status"] == 200, invoked
        assert invoked["body"]["version"] == "1.0.0"
        assert invoked["body"]["generation"] == 3

        failed_probe = ev.call(
            "POST",
            "/tools/echo/rollback",
            "approver",
            {"version": "2.0.0", "expected_generation": 3, "reason": "probe should fail"},
        )
        assert failed_probe["status"] == 409, failed_probe
        assert failed_probe["body"]["error"]["code"] == "probe_failed"

        pointer = ev.call("GET", "/tools/echo", "consumer")
        assert pointer["status"] == 200
        assert pointer["body"]["active"]["version"] == "1.0.0"
        assert pointer["body"]["active"]["generation"] == 3

        transitions = db_query(
            "SELECT old_version, new_version, old_generation, new_generation, actor,"
            " reason FROM transitions WHERE name = 'echo' ORDER BY new_generation"
        )
        ev.add_audit({"transitions": transitions})
        assert [(row["new_version"], row["new_generation"]) for row in transitions] == [
            ("1.0.0", 1),
            ("2.0.0", 2),
            ("1.0.0", 3),
        ]
        assert reason in transitions[-1]["reason"]
        _clear_control()


def test_scenario_08_audit_outcomes_and_metrics(check, state, db_query):
    with check("s08-audit-metrics", "three-outcomes") as ev:
        success = ev.call(
            "POST", "/tools/echo/invoke", "consumer", {"input": {"message": "blue"}}
        )
        assert success["status"] == 200, success
        assert success["body"]["version"] == "1.0.0"
        assert success["body"]["generation"] == 3

        unfavorable = ev.call(
            "POST", "/tools/verdict/invoke", "consumer", {"input": {"value": "unfavorable"}}
        )
        assert unfavorable["status"] == 200, unfavorable
        assert unfavorable["body"]["verdict"] == "unfavorable"

        invalid = ev.call(
            "POST", "/tools/echo/invoke", "consumer", {"input": {"message": 42}}
        )
        assert invalid["status"] == 422, invalid
        assert invalid["body"]["error"]["code"] == "invalid_input"

        # Rewrite only the generated verify endpoint map; configs/ is untouched.
        endpoint_path = _endpoint_file()
        original = endpoint_path.read_text("utf-8")
        try:
            endpoints = json.loads(original)
            endpoints["fixture-a"]["command"] = "/nonexistent/toolops-fixture"
            endpoints["fixture-a"]["args"] = []
            endpoint_path.write_text(json.dumps(endpoints, indent=2), "utf-8")
            unavailable = ev.call(
                "POST", "/tools/echo/invoke", "consumer", {"input": {"message": "blue"}}
            )
            assert unavailable["status"] == 503, unavailable
            assert unavailable["body"]["error"]["code"] == "backend_unavailable"
            assert unavailable["body"]["error"].get("version") == "1.0.0"
            assert unavailable["body"]["error"].get("request_id")
        finally:
            endpoint_path.write_text(original, "utf-8")

        rows = db_query(
            "SELECT request_id, principal, tool, requested_version, resolved_version,"
            " generation, input_hash, dispatch_status, outcome, verdict, latency_ms,"
            " correlation_id FROM invocation_attempts ORDER BY occurred_at"
        )
        ev.add_audit({"attempts_all": rows})
        by_request = {row["request_id"]: row for row in rows if row["request_id"]}
        outcomes = {
            "success": success,
            "unfavorable": unfavorable,
            "invalid": invalid,
            "unavailable": unavailable,
        }
        rids = {}
        for label, item in outcomes.items():
            rid = item["body"].get("request_id") or item["body"]["error"].get("request_id")
            rids[label] = rid
            assert rid in by_request, (rid, by_request.keys())
            assert by_request[rid]["resolved_version"]
            assert len(by_request[rid]["input_hash"]) == 64
        assert by_request[rids["success"]]["dispatch_status"] == "completed"
        assert by_request[rids["success"]]["outcome"] == "completed"
        assert by_request[rids["unfavorable"]]["verdict"] == "unfavorable"
        assert by_request[rids["invalid"]]["outcome"] == "invalid_input"
        assert by_request[rids["unavailable"]]["outcome"] == "backend_unavailable"
        denied_id = _require(state, "verdict_denied_request")
        assert by_request[denied_id]["outcome"] == "policy_denied"
        assert by_request[denied_id]["dispatch_status"] == "rejected"

        # No bearer token appears in the registry file.
        token_bytes = [
            token.encode("utf-8")
            for token in (
                __import__("os").environ["TOOLOPS_VERIFY_OWNER_TOKEN"],
                __import__("os").environ["TOOLOPS_VERIFY_APPROVER_TOKEN"],
                __import__("os").environ["TOOLOPS_VERIFY_CONSUMER_TOKEN"],
            )
        ]
        database = Path(__import__("os").environ["TOOLOPS_DB"]).read_bytes()
        assert all(token not in database for token in token_bytes)

        ev.capture_metrics(
            [
                'toolops_invocations_total{outcome="completed",tool="echo"}',
                'toolops_invocations_total{outcome="backend_unavailable",tool="echo"}',
                'toolops_invocations_total{outcome="invalid_input",tool="echo"}',
                'toolops_invocations_total{outcome="policy_denied",tool="verdict"}',
                'toolops_verdicts_total{tool="verdict",verdict="unfavorable"}',
                "toolops_invocation_duration_seconds_bucket",
                'toolops_drift_findings_total{tool="echo"}',
            ]
        )
        metrics_text = "\n".join(ev.metrics_lines)
        assert 'toolops_invocations_total{outcome="completed",tool="echo"}' in metrics_text
        assert 'outcome="backend_unavailable"' in metrics_text
        assert 'outcome="invalid_input"' in metrics_text
        assert 'outcome="policy_denied"' in metrics_text
        assert 'toolops_verdicts_total{tool="verdict",verdict="unfavorable"}' in metrics_text
        assert 'toolops_drift_findings_total{tool="echo"} 1' in metrics_text
        assert "toolops_invocation_duration_seconds_bucket" in metrics_text
        ev.note("Three outcomes kept distinct: 200 completed, 403 policy_denied, 503 backend_unavailable.")
        ev.note("Metrics are the gateway's Prometheus text exposition; no raw inputs or tokens.")
