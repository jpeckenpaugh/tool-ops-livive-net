"""Prometheus text exposition derived from durable registry rows."""

from __future__ import annotations

from ..registry.store import Registry

BUCKETS = [0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]


def _labels(**labels: str) -> str:
    return "{" + ",".join(f'{key}="{value}"' for key, value in sorted(labels.items())) + "}"


def render_metrics(registry: Registry) -> str:
    snapshot = registry.metrics_snapshot()
    lines: list[str] = []

    lines.append("# HELP toolops_invocations_total Invocation attempts by bounded outcome class.")
    lines.append("# TYPE toolops_invocations_total counter")
    for row in snapshot["outcomes"]:
        lines.append(
            f"toolops_invocations_total{_labels(tool=row['tool'], outcome=row['outcome'])} {row['count']}"
        )

    lines.append("# HELP toolops_verdicts_total Completed calls by domain verdict.")
    lines.append("# TYPE toolops_verdicts_total counter")
    for row in snapshot["verdicts"]:
        lines.append(
            f"toolops_verdicts_total{_labels(tool=row['tool'], verdict=row['verdict'])} {row['count']}"
        )

    lines.append("# HELP toolops_invocation_duration_seconds Completed call latency.")
    lines.append("# TYPE toolops_invocation_duration_seconds histogram")
    totals = {row["tool"]: row for row in snapshot["latency"]}
    for tool in totals:
        observations = [
            row["latency_ms"] / 1000.0
            for row in snapshot["latencies"]
            if row["tool"] == tool and row["latency_ms"] is not None
        ]
        cumulative = 0
        for bucket in BUCKETS:
            cumulative = sum(1 for value in observations if value <= bucket)
            lines.append(
                f"toolops_invocation_duration_seconds_bucket{_labels(tool=tool, le=str(bucket))} {cumulative}"
            )
        lines.append(
            f"toolops_invocation_duration_seconds_bucket{_labels(tool=tool, le='+Inf')} {len(observations)}"
        )
        lines.append(
            f"toolops_invocation_duration_seconds_sum{_labels(tool=tool)}"
            f" {round(totals[tool]['total'] / 1000.0, 6)}"
        )
        lines.append(
            f"toolops_invocation_duration_seconds_count{_labels(tool=tool)} {totals[tool]['count']}"
        )

    lines.append("# HELP toolops_evidence_total Evidence rows by kind and status.")
    lines.append("# TYPE toolops_evidence_total counter")
    for row in snapshot["evaluations"]:
        lines.append(
            f"toolops_evidence_total{_labels(kind=row['kind'], status=row['status'])} {row['count']}"
        )

    lines.append("# HELP toolops_drift_findings_total Recorded drift findings.")
    lines.append("# TYPE toolops_drift_findings_total counter")
    for row in snapshot["drift"]:
        lines.append(
            f"toolops_drift_findings_total{_labels(tool=row['name'])} {row['count']}"
        )
    return "\n".join(lines) + "\n"
