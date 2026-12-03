"""CLI adapter: typed job, operator-owned profile, isolated runner."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import jsonschema

from ...config import ConfigStore
from ...errors import BackendInvalidOutput, BackendUnavailable
from ...policy import extract_verdict
from ...runner.sandbox import binary_metadata, require_profile, run_cli
from ..base import InvokeResult, Observed


class CLIAdapter:
    def __init__(self, config: ConfigStore) -> None:
        self.config = config

    def _profile(self, binding: dict) -> dict[str, Any]:
        profile = self.config.profile(binding["profile"])
        require_profile(profile, binding)
        return profile

    async def inspect(self, manifest: dict, binding: dict, timeout_seconds: float) -> Observed:
        profile = self._profile(binding)
        identity = binary_metadata(profile)
        identity["profile_digest"] = self.config.profile_digest(profile)
        return Observed(identity=identity, protocol="cli-profile-v1", schemas={})

    def check(self, binding: dict, observed: Observed) -> list[str]:
        findings: list[str] = []
        if observed.identity.get("profile_digest") != binding.get("profile_digest"):
            findings.append("installed profile digest differs from the approved binding")
        if observed.identity.get("revision") != binding.get("profile_revision"):
            findings.append("installed profile revision differs from the approved binding")
        if not observed.identity.get("binary_sha256"):
            findings.append("executable digest could not be observed")
        return findings

    async def invoke(
        self, manifest: dict, binding: dict, input_value: dict, timeout_seconds: float
    ) -> InvokeResult:
        profile = self._profile(binding)
        if self.config.profile_digest(profile) != binding.get("profile_digest"):
            raise BackendUnavailable("installed CLI profile no longer matches the binding")
        result = await asyncio.to_thread(
            run_cli, profile, input_value, timeout_seconds=timeout_seconds
        )
        if result.exit_code != 0:
            raise BackendInvalidOutput(
                "CLI process exited unsuccessfully",
                code="backend_process_failed",
                detail={"exit_code": result.exit_code},
            )
        if len(result.stdout) > int(profile.get("max_output_bytes", 65536)):
            raise BackendInvalidOutput("CLI output exceeded the bounded size")
        try:
            output = json.loads(result.stdout.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BackendInvalidOutput("CLI output is not UTF-8 JSON") from exc
        if not isinstance(output, dict):
            raise BackendInvalidOutput("CLI output must be a JSON object")
        try:
            jsonschema.Draft202012Validator(manifest["output_schema"]).validate(output)
        except jsonschema.ValidationError as exc:
            raise BackendInvalidOutput(
                "CLI output does not satisfy the declared schema",
                detail={"path": list(exc.absolute_path)},
            ) from exc
        return InvokeResult(
            output=output,
            observed={"binary": profile["binary"], "binary_sha256": binary_metadata(profile)["binary_sha256"]},
            latency_ms=result.duration_ms,
            verdict=extract_verdict(output),
        )
