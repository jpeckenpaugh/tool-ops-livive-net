"""Evaluation worker and drift probes.

A run records compatibility, a positive golden, a negative input, a failure
path and a latency budget. Evidence never stores raw invocation payloads: a
failed assertion keeps the expected literal and a hash of what was observed.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from typing import Any

import jsonschema

from ..config import ConfigStore
from ..errors import Conflict, InvalidInput, ToolOpsError
from ..policy import POLICY_REVISION
from ..registry.store import Registry


def _observed_hash(value: Any) -> str:
    return hashlib.sha256(repr(value).encode("utf-8")).hexdigest()[:16]


def validate_input(schema: dict, value: Any) -> None:
    try:
        jsonschema.Draft202012Validator(schema).validate(value)
    except jsonschema.ValidationError as exc:
        raise InvalidInput(
            "input does not satisfy the declared schema",
            detail={"path": list(exc.absolute_path)},
        ) from exc


def _matches(output: dict, expect: dict) -> tuple[bool, str]:
    for field, expected in (expect.get("equals") or {}).items():
        if output.get(field) != expected:
            return False, field
    for field, expected in (expect.get("contains") or {}).items():
        actual = output.get(field)
        if not isinstance(actual, str) or not isinstance(expected, str) or expected not in actual:
            return False, field
    return True, ""


def _case_name(case: dict, index: int) -> str:
    name = case.get("name")
    return name if isinstance(name, str) and name else f"case-{index + 1}"


class Evaluator:
    def __init__(
        self,
        *,
        registry: Registry,
        config: ConfigStore,
        adapters: dict[str, Any],
    ) -> None:
        self.registry = registry
        self.config = config
        self.adapters = adapters

    def _adapter(self, manifest: dict):
        return self.adapters[manifest["binding"]["type"]]

    async def _goldens(
        self,
        version_row: dict,
        suite: dict,
        *,
        observed_compat: list[str] | None = None,
    ) -> tuple[list[dict], float, dict | None]:
        manifest = version_row["manifest"]
        binding = manifest["binding"][manifest["binding"]["type"]]
        adapter = self._adapter(manifest)
        timeout = manifest["limits"]["timeout_seconds"]
        checks: list[dict] = []
        if observed_compat is not None:
            checks.append(
                {
                    "check": "compatibility",
                    "status": "passed" if not observed_compat else "failed",
                    "detail": "; ".join(observed_compat) if observed_compat else "no findings",
                }
            )
        max_latency = 0.0
        last_observed: dict | None = None
        golden_cases = suite.get("golden") or []
        if not golden_cases:
            checks.append(
                {"check": "golden", "status": "failed", "detail": "suite declares no golden cases"}
            )
        for index, case in enumerate(golden_cases):
            name = _case_name(case, index)
            try:
                validate_input(manifest["input_schema"], case.get("input"))
            except InvalidInput as exc:
                checks.append(
                    {"check": f"golden:{name}", "status": "failed", "detail": exc.message}
                )
                continue
            try:
                result = await adapter.invoke(
                    manifest, binding, case["input"], timeout
                )
            except ToolOpsError as exc:
                checks.append(
                    {
                        "check": f"golden:{name}",
                        "status": "failed",
                        "detail": f"{exc.code}: {exc.message}",
                    }
                )
                continue
            max_latency = max(max_latency, result.latency_ms)
            last_observed = result.observed
            matched, field = _matches(result.output, case.get("expect") or {})
            if matched:
                checks.append(
                    {"check": f"golden:{name}", "status": "passed", "latency_ms": round(result.latency_ms, 2)}
                )
            else:
                expected = (case.get("expect") or {}).get("equals", {}).get(field)
                checks.append(
                    {
                        "check": f"golden:{name}",
                        "status": "failed",
                        "detail": "golden mismatch",
                        "field": field,
                        "expected": expected,
                        "observed_sha256": _observed_hash(result.output.get(field)),
                    }
                )
        return checks, max_latency, last_observed

    async def evaluate(self, version_row: dict, suite_name: str) -> dict:
        manifest = version_row["manifest"]
        binding = manifest["binding"][manifest["binding"]["type"]]
        adapter = self._adapter(manifest)
        suite = self.config.suite(suite_name)
        timeout = manifest["limits"]["timeout_seconds"]
        checks: list[dict] = []
        observed_info: dict[str, Any] = {}

        observed_compat: list[str] | None = None
        try:
            observed = await adapter.inspect(manifest, binding, timeout)
            findings = adapter.check(binding, observed)
            observed_compat = findings
            observed_info = {
                "protocol": observed.protocol,
                "identity": observed.identity,
                "input_schema_digest": observed.schemas.get("input_schema_digest"),
            }
        except ToolOpsError as exc:
            observed_compat = [f"{exc.code}: {exc.message}"]
            checks.append(
                {"check": "inspect", "status": "failed", "detail": exc.code}
            )

        golden_checks, max_latency, _ = await self._goldens(
            version_row, suite, observed_compat=observed_compat
        )
        checks.extend(golden_checks)

        # Negative and failure path: malformed input must be refused before dispatch.
        for index, case in enumerate(suite.get("negative") or []):
            name = _case_name(case, index)
            try:
                validate_input(manifest["input_schema"], case.get("input"))
            except InvalidInput:
                checks.append(
                    {"check": f"negative:{name}", "status": "passed", "detail": "input rejected"}
                )
            else:
                checks.append(
                    {
                        "check": f"negative:{name}",
                        "status": "failed",
                        "detail": "malformed input was accepted by the schema",
                    }
                )

        budget = suite.get("latency_budget_ms")
        if budget is not None:
            status = "passed" if max_latency <= budget else "failed"
            checks.append(
                {
                    "check": "latency_budget",
                    "status": status,
                    "detail": f"max {round(max_latency, 2)} ms of {budget} ms",
                }
            )

        status = "passed" if checks and all(c["status"] == "passed" for c in checks) else "failed"
        details = {
            "suite_revision": suite["suite_revision"],
            "suite": suite_name,
            "checks": checks,
            "observed": observed_info,
            "max_latency_ms": round(max_latency, 2),
            "sample_count": len(suite.get("golden") or []),
        }
        evidence = self.registry.add_evidence(
            kind="evaluation",
            name=version_row["name"],
            version=version_row["version"],
            manifest_digest=version_row["digest"],
            suite_revision=suite["suite_revision"],
            policy_revision=POLICY_REVISION,
            status=status,
            details=details,
        )
        if status == "passed" and version_row["status"] in {"draft", "evaluated", "rejected"}:
            self.registry.set_status(version_row["name"], version_row["version"], "evaluated")
        if status == "failed":
            self._maybe_drift(version_row, evidence)
        return evidence

    def _maybe_drift(self, version_row: dict, evidence: dict) -> None:
        pointer = self.registry.pointer(version_row["name"])
        if pointer is None or pointer["version"] != version_row["version"]:
            return
        failures = [
            check for check in evidence["details"]["checks"]
            if check["status"] == "failed" and check["check"].startswith("golden:")
        ]
        if not failures:
            return
        first = failures[0]
        detail = json.dumps(
            {
                "check": first["check"],
                "field": first.get("field"),
                "expected": first.get("expected"),
                "observed_sha256": first.get("observed_sha256"),
            },
            sort_keys=True,
        )
        self.registry.add_drift(
            name=version_row["name"],
            version=version_row["version"],
            generation=pointer["generation"],
            kind="golden_regression",
            detail=detail,
            evidence_id=evidence["id"],
        )

    async def probe(
        self, version_row: dict, suite_name: str, kind: str
    ) -> dict:
        manifest = version_row["manifest"]
        binding = manifest["binding"][manifest["binding"]["type"]]
        adapter = self._adapter(manifest)
        suite = self.config.suite(suite_name)
        timeout = manifest["limits"]["timeout_seconds"]
        try:
            observed = await adapter.inspect(manifest, binding, timeout)
            findings = adapter.check(binding, observed)
            observed_info = {
                "protocol": observed.protocol,
                "identity": observed.identity,
                "input_schema_digest": observed.schemas.get("input_schema_digest"),
            }
        except ToolOpsError as exc:
            findings = [f"{exc.code}: {exc.message}"]
            observed_info = {"error": exc.code}
        checks, max_latency, _ = await self._goldens(
            version_row, suite, observed_compat=findings
        )
        status = "passed" if checks and all(c["status"] == "passed" for c in checks) else "failed"
        return self.registry.add_evidence(
            kind=kind,
            name=version_row["name"],
            version=version_row["version"],
            manifest_digest=version_row["digest"],
            suite_revision=suite["suite_revision"],
            policy_revision=POLICY_REVISION,
            status=status,
            details={
                "suite_revision": suite["suite_revision"],
                "suite": suite_name,
                "checks": checks,
                "observed": observed_info,
                "max_latency_ms": round(max_latency, 2),
            },
        )

    async def require_passing_probe(
        self, version_row: dict, suite_name: str, kind: str
    ) -> dict:
        evidence = await self.probe(version_row, suite_name, kind)
        if evidence["status"] != "passed":
            raise Conflict(
                "the target failed its live probe",
                code="probe_failed",
                detail={"evidence_id": evidence["id"]},
            )
        return evidence


async def drift_cycle(
    *,
    registry: Registry,
    evaluator: Evaluator,
    tool_names: list[str] | None = None,
) -> list[dict]:
    findings: list[dict] = []
    names = tool_names or sorted(
        {row["name"] for row in registry.db.connection.execute("SELECT name FROM active_pointers")}
    )
    for name in names:
        pointer = registry.pointer(name)
        if pointer is None:
            continue
        version_row = registry.get_version(name, pointer["version"])
        if version_row is None or version_row["status"] != "approved":
            continue
        try:
            suite = evaluator.config.suite(name)
        except ToolOpsError:
            continue
        checks, _, _ = await evaluator._goldens(version_row, suite, observed_compat=[])
        failed = [check for check in checks if check["status"] == "failed"]
        if failed:
            first = failed[0]
            detail = json.dumps(
                {
                    "check": first["check"],
                    "field": first.get("field"),
                    "expected": first.get("expected"),
                    "observed_sha256": first.get("observed_sha256"),
                },
                sort_keys=True,
            )
            findings.append(
                registry.add_drift(
                    name=name,
                    version=version_row["version"],
                    generation=pointer["generation"],
                    kind="periodic_golden_regression",
                    detail=detail,
                    evidence_id=None,
                )
            )
    return findings
