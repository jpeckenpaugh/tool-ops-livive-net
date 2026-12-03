"""Registry operations. All SQLite writes for Tool Ops go through this module."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

from ..errors import Conflict, NotFound, StaleGeneration
from .db import Database


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _row(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def _rows(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
    return [dict(row) for row in rows]


class Registry:
    def __init__(self, db: Database) -> None:
        self.db = db

    # -- versions -------------------------------------------------------
    def register(
        self,
        *,
        name: str,
        version: str,
        digest: str,
        manifest_json: dict,
        owner: str,
    ) -> dict:
        try:
            with self.db.transaction() as conn:
                conn.execute(
                    "INSERT INTO tool_versions (name, version, digest, manifest_json, owner, status, created_at)"
                    " VALUES (?, ?, ?, ?, ?, 'draft', ?)",
                    (name, version, digest, json.dumps(manifest_json, sort_keys=True), owner, _now()),
                )
        except sqlite3.IntegrityError as exc:
            raise Conflict(
                "version already registered", code="version_exists"
            ) from exc
        return self.get_version(name, version)

    def get_version(self, name: str, version: str) -> dict | None:
        row = self.db.connection.execute(
            "SELECT * FROM tool_versions WHERE name = ? AND version = ?", (name, version)
        ).fetchone()
        result = _row(row)
        if result is not None:
            result["manifest"] = json.loads(result["manifest_json"])
        return result

    def list_versions(self, name: str) -> list[dict]:
        return _rows(
            self.db.connection.execute(
                "SELECT name, version, digest, owner, status, created_at FROM tool_versions"
                " WHERE name = ? ORDER BY created_at",
                (name,),
            ).fetchall()
        )

    def versions_for(self, name: str) -> list[dict]:
        """Version rows for the demo console (no manifest payload)."""
        return self.list_versions(name)

    def find_version_by_digest(self, name: str, digest: str) -> dict | None:
        row = self.db.connection.execute(
            "SELECT version FROM tool_versions WHERE name = ? AND digest = ?"
            " ORDER BY created_at LIMIT 1",
            (name, digest),
        ).fetchone()
        if row is None:
            return None
        return self.get_version(name, row["version"])

    def list_tools_with_active(self) -> list[dict]:
        """Every registered tool with its pointer, status and read-only counts."""
        return _rows(
            self.db.connection.execute(
                "SELECT t.name AS name,"
                " p.version AS active_version, p.generation AS generation,"
                " (SELECT tv.status FROM tool_versions tv"
                "   WHERE tv.name = t.name AND tv.version = p.version) AS status,"
                " (SELECT COUNT(*) FROM evidence e WHERE e.name = t.name) AS evidence_count,"
                " (SELECT COUNT(*) FROM drift_findings d WHERE d.name = t.name) AS drift_count"
                " FROM (SELECT DISTINCT name FROM tool_versions) t"
                " LEFT JOIN active_pointers p ON p.name = t.name"
                " ORDER BY t.name"
            ).fetchall()
        )

    def tool_exists(self, name: str) -> bool:
        return (
            self.db.connection.execute(
                "SELECT 1 FROM tool_versions WHERE name = ? LIMIT 1", (name,)
            ).fetchone()
            is not None
        )

    def set_status(self, name: str, version: str, status: str) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE tool_versions SET status = ? WHERE name = ? AND version = ?",
                (status, name, version),
            )

    # -- pointer --------------------------------------------------------
    def pointer(self, name: str) -> dict | None:
        return _row(
            self.db.connection.execute(
                "SELECT * FROM active_pointers WHERE name = ?", (name,)
            ).fetchone()
        )

    def commit_pointer(
        self,
        *,
        name: str,
        target_version: str,
        expected_generation: int,
        actor: str,
        reason: str,
        evidence_id: str,
    ) -> dict:
        with self.db.transaction() as conn:
            target = conn.execute(
                "SELECT * FROM tool_versions WHERE name = ? AND version = ?",
                (name, target_version),
            ).fetchone()
            if target is None:
                raise NotFound("target version is unknown", code="unknown_version")
            if target["status"] != "approved":
                raise Conflict("target version is not approved", code="not_approved")
            approval = conn.execute(
                "SELECT * FROM approvals WHERE name = ? AND version = ? AND decision = 'approved'"
                " ORDER BY created_at DESC LIMIT 1",
                (name, target_version),
            ).fetchone()
            if approval is None:
                raise Conflict("target version has no recorded approval", code="not_approved")
            evidence = conn.execute(
                "SELECT * FROM evidence WHERE id = ?", (evidence_id,)
            ).fetchone()
            if (
                evidence is None
                or evidence["status"] != "passed"
                or evidence["manifest_digest"] != target["digest"]
            ):
                raise Conflict(
                    "evidence does not match the approved manifest", code="evidence_mismatch"
                )
            pointer = conn.execute(
                "SELECT * FROM active_pointers WHERE name = ?", (name,)
            ).fetchone()
            current_generation = pointer["generation"] if pointer else 0
            if expected_generation != current_generation:
                raise StaleGeneration(
                    "expected generation does not match the active pointer",
                    generation=current_generation,
                )
            old_version = pointer["version"] if pointer else None
            if old_version == target_version:
                raise Conflict("version is already active", code="already_active")
            new_generation = current_generation + 1
            conn.execute(
                "INSERT INTO active_pointers (name, version, generation, updated_at)"
                " VALUES (?, ?, ?, ?)"
                " ON CONFLICT(name) DO UPDATE SET version = excluded.version,"
                " generation = excluded.generation, updated_at = excluded.updated_at",
                (name, target_version, new_generation, _now()),
            )
            conn.execute(
                "INSERT INTO transitions (id, name, old_version, new_version, old_generation,"
                " new_generation, actor, reason, evidence_id, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    uuid.uuid4().hex,
                    name,
                    old_version,
                    target_version,
                    current_generation,
                    new_generation,
                    actor,
                    reason,
                    evidence_id,
                    _now(),
                ),
            )
        return {
            "name": name,
            "version": target_version,
            "generation": new_generation,
            "old_version": old_version,
            "old_generation": current_generation,
            "evidence_id": evidence_id,
        }

    def was_active(self, name: str, version: str) -> bool:
        return (
            self.db.connection.execute(
                "SELECT 1 FROM transitions WHERE name = ? AND new_version = ? LIMIT 1",
                (name, version),
            ).fetchone()
            is not None
        )

    def transitions(self, name: str) -> list[dict]:
        return _rows(
            self.db.connection.execute(
                "SELECT * FROM transitions WHERE name = ? ORDER BY new_generation", (name,)
            ).fetchall()
        )

    # -- evidence -------------------------------------------------------
    def add_evidence(
        self,
        *,
        kind: str,
        name: str,
        version: str,
        manifest_digest: str,
        suite_revision: str | None,
        policy_revision: str | None,
        status: str,
        details: dict,
    ) -> dict:
        evidence_id = uuid.uuid4().hex
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO evidence (id, kind, name, version, manifest_digest, suite_revision,"
                " policy_revision, status, details_json, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    evidence_id,
                    kind,
                    name,
                    version,
                    manifest_digest,
                    suite_revision,
                    policy_revision,
                    status,
                    json.dumps(details, sort_keys=True),
                    _now(),
                ),
            )
        return self.get_evidence(evidence_id)

    def get_evidence(self, evidence_id: str) -> dict | None:
        result = _row(
            self.db.connection.execute(
                "SELECT * FROM evidence WHERE id = ?", (evidence_id,)
            ).fetchone()
        )
        if result is not None:
            result["details"] = json.loads(result["details_json"])
        return result

    def latest_passing_evaluation(self, name: str, version: str, digest: str) -> dict | None:
        result = _row(
            self.db.connection.execute(
                "SELECT * FROM evidence WHERE name = ? AND version = ? AND kind = 'evaluation'"
                " AND status = 'passed' AND manifest_digest = ? ORDER BY created_at DESC LIMIT 1",
                (name, version, digest),
            ).fetchone()
        )
        if result is not None:
            result["details"] = json.loads(result["details_json"])
        return result

    def evidence_for(self, name: str, version: str) -> list[dict]:
        rows = _rows(
            self.db.connection.execute(
                "SELECT * FROM evidence WHERE name = ? AND version = ? ORDER BY created_at",
                (name, version),
            ).fetchall()
        )
        for row in rows:
            row["details"] = json.loads(row["details_json"])
        return rows

    def all_evidence(self) -> list[dict]:
        """All evidence rows, parsed, for the demo console's counts and lists."""
        rows = _rows(
            self.db.connection.execute(
                "SELECT * FROM evidence ORDER BY created_at"
            ).fetchall()
        )
        for row in rows:
            row["details"] = json.loads(row["details_json"])
        return rows

    # -- approvals ------------------------------------------------------
    def add_approval(
        self,
        *,
        name: str,
        version: str,
        evidence_id: str | None,
        actor: str,
        decision: str,
        reason: str,
    ) -> dict:
        approval_id = uuid.uuid4().hex
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO approvals (id, name, version, evidence_id, actor, decision, reason, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (approval_id, name, version, evidence_id, actor, decision, reason, _now()),
            )
            conn.execute(
                "UPDATE tool_versions SET status = ? WHERE name = ? AND version = ?",
                ("approved" if decision == "approved" else "rejected", name, version),
            )
        return {
            "id": approval_id,
            "name": name,
            "version": version,
            "evidence_id": evidence_id,
            "actor": actor,
            "decision": decision,
            "reason": reason,
        }

    def approvals_for(self, name: str, version: str) -> list[dict]:
        return _rows(
            self.db.connection.execute(
                "SELECT * FROM approvals WHERE name = ? AND version = ? ORDER BY created_at",
                (name, version),
            ).fetchall()
        )

    # -- invocation attempts -------------------------------------------
    def reserve_attempt(
        self,
        *,
        request_id: str,
        principal: str,
        tool: str,
        requested_version: str | None,
        resolved_version: str,
        generation: int,
        input_hash: str,
        correlation_id: str | None = None,
    ) -> None:
        try:
            with self.db.transaction() as conn:
                conn.execute(
                    "INSERT INTO invocation_attempts (request_id, occurred_at, principal, tool,"
                    " requested_version, resolved_version, generation, input_hash,"
                    " dispatch_status, outcome, verdict, latency_ms, correlation_id)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', NULL, NULL, NULL, ?)",
                    (
                        request_id,
                        _now(),
                        principal,
                        tool,
                        requested_version,
                        resolved_version,
                        generation,
                        input_hash,
                        correlation_id,
                    ),
                )
        except sqlite3.Error as exc:
            from ..errors import ToolOpsError

            raise ToolOpsError(
                "durable admission failed", code="admission_failed", status=503
            ) from exc

    def reject_attempt(
        self,
        *,
        request_id: str,
        principal: str,
        tool: str,
        requested_version: str | None,
        resolved_version: str | None,
        generation: int | None,
        input_hash: str,
        outcome: str,
    ) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO invocation_attempts (request_id, occurred_at, principal,"
                " tool, requested_version, resolved_version, generation, input_hash,"
                " dispatch_status, outcome, verdict, latency_ms, correlation_id)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'rejected', ?, NULL, 0, NULL)",
                (
                    request_id,
                    _now(),
                    principal,
                    tool,
                    requested_version,
                    resolved_version,
                    generation,
                    input_hash,
                    outcome,
                ),
            )

    def finalize_attempt(
        self,
        *,
        request_id: str,
        dispatch_status: str,
        outcome: str,
        verdict: str | None,
        latency_ms: float,
    ) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE invocation_attempts SET dispatch_status = ?, outcome = ?, verdict = ?,"
                " latency_ms = ? WHERE request_id = ?",
                (dispatch_status, outcome, verdict, latency_ms, request_id),
            )

    def attempt(self, request_id: str) -> dict | None:
        return _row(
            self.db.connection.execute(
                "SELECT * FROM invocation_attempts WHERE request_id = ?", (request_id,)
            ).fetchone()
        )

    # -- drift ----------------------------------------------------------
    def add_drift(
        self,
        *,
        name: str,
        version: str,
        generation: int | None,
        kind: str,
        detail: str,
        evidence_id: str | None,
    ) -> dict:
        drift_id = uuid.uuid4().hex
        with self.db.transaction() as conn:
            conn.execute(
                "INSERT INTO drift_findings (id, name, version, generation, kind, detail,"
                " evidence_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (drift_id, name, version, generation, kind, detail, evidence_id, _now()),
            )
        return {
            "id": drift_id,
            "name": name,
            "version": version,
            "generation": generation,
            "kind": kind,
            "detail": detail,
            "evidence_id": evidence_id,
        }

    def drift_for(self, name: str) -> list[dict]:
        return _rows(
            self.db.connection.execute(
                "SELECT * FROM drift_findings WHERE name = ? ORDER BY created_at", (name,)
            ).fetchall()
        )

    def all_drift(self) -> list[dict]:
        return _rows(
            self.db.connection.execute(
                "SELECT * FROM drift_findings ORDER BY created_at"
            ).fetchall()
        )

    # -- metrics --------------------------------------------------------
    def metrics_snapshot(self) -> dict:
        conn = self.db.connection
        outcomes = _rows(
            conn.execute(
                "SELECT tool, outcome, COUNT(*) AS count FROM invocation_attempts"
                " WHERE outcome IS NOT NULL GROUP BY tool, outcome"
            ).fetchall()
        )
        verdicts = _rows(
            conn.execute(
                "SELECT tool, verdict, COUNT(*) AS count FROM invocation_attempts"
                " WHERE verdict IS NOT NULL GROUP BY tool, verdict"
            ).fetchall()
        )
        latency = _rows(
            conn.execute(
                "SELECT tool, COUNT(*) AS count, COALESCE(SUM(latency_ms), 0) AS total"
                " FROM invocation_attempts WHERE dispatch_status = 'completed' GROUP BY tool"
            ).fetchall()
        )
        buckets = _rows(
            conn.execute(
                "SELECT tool, latency_ms FROM invocation_attempts"
                " WHERE dispatch_status = 'completed' AND latency_ms IS NOT NULL"
            ).fetchall()
        )
        evaluations = _rows(
            conn.execute(
                "SELECT kind, status, COUNT(*) AS count FROM evidence"
                " GROUP BY kind, status"
            ).fetchall()
        )
        drift = _rows(
            conn.execute(
                "SELECT name, COUNT(*) AS count FROM drift_findings GROUP BY name"
            ).fetchall()
        )
        return {
            "outcomes": outcomes,
            "verdicts": verdicts,
            "latency": latency,
            "latencies": buckets,
            "evaluations": evaluations,
            "drift": drift,
        }
