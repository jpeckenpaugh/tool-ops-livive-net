"""The MCP adapter is exercised end to end against the stdio fixture."""

import pytest

from toolops.adapters.mcp.adapter import MCPAdapter
from toolops.config import ConfigStore
from toolops.settings import Settings

OUTPUT_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {
        "message": {"type": "string"},
        "time": {"type": "string"},
        "source_timezone": {"type": "string"},
        "target_timezone": {"type": "string"},
    },
    "required": [],
}

ECHO_BINDING = {
    "endpoint": "fixture-a",
    "tool_name": "echo",
    "protocol_version": "2025-11-25",
    "projection": {"message": "message"},
}


@pytest.fixture
def adapter() -> MCPAdapter:
    return MCPAdapter(ConfigStore(Settings.from_env()))


async def test_discovery_pages_the_fixture_tools(adapter):
    discovered = await adapter.discover("fixture-a", 20)
    names = {tool["name"] for tool in discovered["tools"]}
    assert {"echo", "convert_time"} <= names
    assert discovered["protocol"] == "2025-11-25"
    assert discovered["server"]["name"] == "toolops-fixture"


async def test_inspect_is_compatible_and_invoke_returns_projected_output(adapter):
    manifest = {"output_schema": OUTPUT_SCHEMA}
    observed = await adapter.inspect(manifest, ECHO_BINDING, 20)
    assert adapter.check(ECHO_BINDING, observed) == []
    assert observed.schemas["input_schema_digest"]

    result = await adapter.invoke(manifest, ECHO_BINDING, {"message": "blue"}, 20)
    assert result.output == {"message": "blue"}
    assert result.verdict is None
    assert result.latency_ms > 0


async def test_convert_time_through_the_same_adapter(adapter):
    manifest = {"output_schema": OUTPUT_SCHEMA}
    binding = {
        "endpoint": "fixture-a",
        "tool_name": "convert_time",
        "protocol_version": "2025-11-25",
        "projection": {
            "time": "time",
            "source_timezone": "source_timezone",
            "target_timezone": "target_timezone",
        },
    }
    result = await adapter.invoke(
        manifest,
        binding,
        {"time": "09:00", "source_timezone": "UTC", "target_timezone": "Asia/Tokyo"},
        20,
    )
    assert result.output["time"] == "18:00"
    assert result.output["target_timezone"] == "Asia/Tokyo"
