"""Regression tests for the two adapter defects found in stage 10 (R-10.12).

Defect 1: the negotiation error mapper referenced ``types.McpError``, which does
not exist in mcp 2.3.0, so protocol errors were reported as unreachable
backends. Defect 2: ``tools/call`` can return a ``types.Result`` (or another
non-``CallToolResult``) and the adapter read ``is_error`` unconditionally.
"""

from __future__ import annotations

import pytest

from mcp import types
from mcp.shared.exceptions import MCPError

from toolops.adapters.mcp.adapter import MCPAdapter
from toolops.config import ConfigStore
from toolops.errors import BackendInvalidOutput
from toolops.settings import Settings

MANIFEST = {
    "output_schema": {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "properties": {"message": {"type": "string"}},
        "required": ["message"],
    }
}
BINDING = {
    "endpoint": "fixture-a",
    "tool_name": "echo",
    "protocol_version": "2025-11-25",
    "projection": {"message": "message"},
}


def test_mcp_error_maps_to_protocol_error():
    adapter = MCPAdapter(ConfigStore(Settings.from_env()))
    mapped = adapter._transport_error(MCPError(-32602, "bad params"), "fixture-a")
    assert isinstance(mapped, BackendInvalidOutput)
    assert mapped.code == "protocol_error"


@pytest.mark.asyncio
async def test_invoke_rejects_non_calltool_result(monkeypatch):
    adapter = MCPAdapter(ConfigStore(Settings.from_env()))

    class FakeStack:
        async def aclose(self) -> None:
            return None

    class FakeSession:
        async def call_tool(self, name, arguments):
            return types.Result(meta=None)

    async def fake_connect(alias, timeout_seconds):
        return FakeStack(), FakeSession(), None

    monkeypatch.setattr(adapter, "_connect", fake_connect)
    with pytest.raises(BackendInvalidOutput) as excinfo:
        await adapter.invoke(MANIFEST, BINDING, {"message": "blue"}, 5)
    assert excinfo.value.code == "protocol_error"
