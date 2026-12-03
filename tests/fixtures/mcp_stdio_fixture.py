#!/usr/bin/env python3
"""Deterministic stdio MCP fixture used by Tool Ops tests and the local demo.

Exposes ``echo`` and ``convert_time``. Behavior can be perturbed without
changing the tool schemas: set ``TOOLOPS_FIXTURE_ECHO_OVERRIDE`` or point
``TOOLOPS_FIXTURE_CONTROL`` at a file whose contents replace the echo value.
That is how the demo and verification stages simulate a live backend change.

This fixture is not an official MCP server; it exists so acceptance does not
depend on network access (PM ruling D-PM-05).
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from mcp.server.mcpserver import MCPServer

server = MCPServer("toolops-fixture", version="0.1.0")


def _echo_value(message: str) -> str:
    override = os.environ.get("TOOLOPS_FIXTURE_ECHO_OVERRIDE")
    if override is not None:
        return override
    control = os.environ.get("TOOLOPS_FIXTURE_CONTROL")
    if control:
        try:
            value = Path(control).read_text("utf-8").strip()
        except OSError:
            value = ""
        if value:
            return value
    return message


@server.tool()
def echo(message: str) -> dict:
    """Return the supplied message, subject to the controlled drift override."""
    return {"message": _echo_value(message)}


@server.tool()
def convert_time(time: str, source_timezone: str, target_timezone: str) -> dict:
    """Convert a HH:MM wall time from one IANA zone to another."""
    parsed = datetime.strptime(time, "%H:%M")
    source = parsed.replace(
        year=2026, month=12, day=2, tzinfo=ZoneInfo(source_timezone)
    )
    target = source.astimezone(ZoneInfo(target_timezone))
    return {
        "time": target.strftime("%H:%M"),
        "source_timezone": source_timezone,
        "target_timezone": target_timezone,
    }


if __name__ == "__main__":
    server.run(transport="stdio")
