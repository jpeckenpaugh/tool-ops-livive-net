#!/usr/bin/env python3
"""Curl-equivalent lifecycle demo. Run against a gateway with a fresh registry."""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = os.environ.get("TOOLOPS_URL", "http://127.0.0.1:8080")
OWNER = os.environ.get("TOOLOPS_OWNER_TOKEN", "tok_owner_example")
APPROVER = os.environ.get("TOOLOPS_APPROVER_TOKEN", "tok_approver_example")
CONSUMER = os.environ.get("TOOLOPS_CONSUMER_TOKEN", "tok_consumer_example")
ROOT = Path.cwd()


def call(method: str, path: str, token: str | None = None, body: dict | None = None, expect: int | None = None):
    request = urllib.request.Request(
        BASE + path,
        method=method,
        data=json.dumps(body).encode("utf-8") if body is not None else None,
    )
    request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as exc:
        status, raw = exc.code, exc.read()
    content_type = ""
    payload: object = {}
    if raw:
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = raw.decode("utf-8", "replace")
    if expect is not None and status != expect:
        raise SystemExit(f"FAIL {method} {path}: expected {expect}, got {status}: {payload}")
    return status, payload


def step(name: str) -> None:
    print(f"\n== {name}")


def manifest(path: str) -> str:
    return (ROOT / path).read_text("utf-8")


def main() -> int:
    step("health")
    _, health = call("GET", "/healthz", expect=200)
    print(health)

    status, _ = call("GET", "/tools/echo", OWNER)
    if status != 404:
        raise SystemExit("registry already contains 'echo'; use a fresh var/toolops.db")

    run = str(int(time.time()))
    v1, v2 = f"1.0.{run}", f"2.0.{run}"

    step(f"register echo v1 ({v1})")
    _, registered = call(
        "POST", "/tools/echo/versions", OWNER,
        {"manifest": manifest("configs/manifests/echo-fixture-a.yaml").replace("1.0.0", v1)},
        expect=201,
    )
    print(registered)

    step("evaluate, approve, promote v1")
    _, evaluation = call("POST", f"/tools/echo/versions/{v1}/evaluate", OWNER, {}, expect=200)
    print("evaluation:", evaluation["status"], evaluation["run_id"])
    for check in evaluation["checks"]:
        print("  ", check["check"], check["status"])
    if evaluation["status"] != "passed":
        raise SystemExit("v1 evaluation did not pass")
    _, approval = call(
        "POST", f"/tools/echo/versions/{v1}/approve", APPROVER,
        {"evaluation_id": evaluation["run_id"], "reason": "goldens pass"}, expect=200,
    )
    print(approval)
    _, promotion = call(
        "POST", "/tools/echo/promote", APPROVER,
        {"version": v1, "expected_generation": 0, "reason": "first activation"}, expect=200,
    )
    print(promotion)

    step("invoke blue on v1")
    _, invoked = call(
        "POST", "/tools/echo/invoke", CONSUMER, {"input": {"message": "blue"}}, expect=200
    )
    print(invoked)
    if invoked["output"] != {"message": "blue"} or invoked["version"] != v1:
        raise SystemExit("v1 invocation mismatch")
    request_v1 = invoked["request_id"]

    step(f"register echo v2 ({v2}) on fixture-b")
    call(
        "POST", "/tools/echo/versions", OWNER,
        {"manifest": manifest("configs/manifests/echo-fixture-b.yaml").replace("2.0.0", v2)},
        expect=201,
    )
    _, evaluation2 = call("POST", f"/tools/echo/versions/{v2}/evaluate", OWNER, {}, expect=200)
    if evaluation2["status"] != "passed":
        raise SystemExit("v2 evaluation did not pass")
    call(
        "POST", f"/tools/echo/versions/{v2}/approve", APPROVER,
        {"evaluation_id": evaluation2["run_id"], "reason": "goldens pass"}, expect=200,
    )
    _, promotion2 = call(
        "POST", "/tools/echo/promote", APPROVER,
        {"version": v2, "expected_generation": 1, "reason": "second backend"}, expect=200,
    )
    print(promotion2)
    _, invoked2 = call(
        "POST", "/tools/echo/invoke", CONSUMER, {"input": {"message": "blue"}}, expect=200
    )
    print(invoked2)
    if invoked2["version"] != v2 or invoked2["generation"] != 2:
        raise SystemExit("v2 invocation mismatch")

    step("simulate backend drift on fixture-b and evaluate the active version")
    control = ROOT / "var" / "fixture-b.txt"
    control.parent.mkdir(parents=True, exist_ok=True)
    control.write_text("green\n", "utf-8")
    _, drifted = call("POST", f"/tools/echo/versions/{v2}/evaluate", OWNER, {}, expect=200)
    print("evaluation after drift:", drifted["status"])
    if drifted["status"] != "failed":
        raise SystemExit("drift was not detected")
    _, version_info = call("GET", f"/tools/echo/versions/{v2}", OWNER, expect=200)
    print("drift findings:", version_info["drift"])
    if not version_info["drift"]:
        raise SystemExit("drift finding was not recorded")

    step("stale generation is refused")
    status, stale = call(
        "POST", "/tools/echo/rollback", APPROVER,
        {"version": v1, "expected_generation": 1, "reason": "stale attempt"}, expect=409,
    )
    print(stale)
    if stale["error"]["code"] != "stale_generation":
        raise SystemExit("wrong stale-generation code")

    step("rollback to v1 with a reason")
    _, rollback = call(
        "POST", "/tools/echo/rollback", APPROVER,
        {"version": v1, "expected_generation": 2, "reason": "golden regression on v2"},
        expect=200,
    )
    print(rollback)
    _, invoked3 = call(
        "POST", "/tools/echo/invoke", CONSUMER, {"input": {"message": "blue"}}, expect=200
    )
    print(invoked3)
    if invoked3["version"] != v1 or invoked3["generation"] != 3:
        raise SystemExit("rollback invocation mismatch")

    step("register, evaluate and activate convert-time")
    call(
        "POST", "/tools/convert-time/versions", OWNER,
        {"manifest": manifest("configs/manifests/convert-time.yaml").replace("1.0.0", v1)},
        expect=201,
    )
    _, time_eval = call("POST", f"/tools/convert-time/versions/{v1}/evaluate", OWNER, {}, expect=200)
    if time_eval["status"] != "passed":
        raise SystemExit("convert-time evaluation did not pass")
    call(
        "POST", f"/tools/convert-time/versions/{v1}/approve", APPROVER,
        {"evaluation_id": time_eval["run_id"]}, expect=200,
    )
    call(
        "POST", "/tools/convert-time/promote", APPROVER,
        {"version": v1, "expected_generation": 0}, expect=200,
    )
    _, conversion = call(
        "POST", "/tools/convert-time/invoke", CONSUMER,
        {"input": {"time": "09:00", "source_timezone": "UTC", "target_timezone": "Asia/Tokyo"}},
        expect=200,
    )
    print(conversion)
    if conversion["output"]["time"] != "18:00":
        raise SystemExit("time conversion mismatch")

    step("register, evaluate and activate the CLI verdict tool")
    call(
        "POST", "/tools/verdict/versions", OWNER,
        {"manifest": manifest("configs/manifests/verdict-cli.yaml").replace("1.0.0", v1)},
        expect=201,
    )
    _, cli_eval = call("POST", f"/tools/verdict/versions/{v1}/evaluate", OWNER, {}, expect=200)
    print("evaluation:", cli_eval["status"])
    if cli_eval["status"] != "passed":
        raise SystemExit("CLI evaluation did not pass")
    call(
        "POST", f"/tools/verdict/versions/{v1}/approve", APPROVER,
        {"evaluation_id": cli_eval["run_id"]}, expect=200,
    )
    call(
        "POST", "/tools/verdict/promote", APPROVER,
        {"version": v1, "expected_generation": 0}, expect=200,
    )

    step("CLI call with an unfavorable domain verdict")
    _, unfavorable = call(
        "POST", "/tools/verdict/invoke", CONSUMER, {"input": {"value": "unfavorable"}}, expect=200
    )
    print(unfavorable)
    if unfavorable.get("verdict") != "unfavorable":
        raise SystemExit("unfavorable verdict missing")

    step("CLI call with a policy-denied argument value")
    status, denied = call(
        "POST", "/tools/verdict/invoke", CONSUMER, {"input": {"value": "forbidden"}}, expect=403
    )
    print(denied)
    if denied["error"]["code"] != "policy_denied":
        raise SystemExit("policy denial code mismatch")

    step("audit and metrics")
    status, metrics = call("GET", "/metrics", expect=200)
    text = metrics if isinstance(metrics, str) else json.dumps(metrics)
    print("metrics include invocations:", "toolops_invocations_total" in text)
    if "toolops_invocations_total" not in text:
        raise SystemExit("metrics output missing counters")

    control.unlink(missing_ok=True)
    print("\nDemo complete.")
    print(f"v1 request {request_v1} and the rollback are visible in /tools/echo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
