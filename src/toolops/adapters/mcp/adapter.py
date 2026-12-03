"""MCP adapter: negotiate, page tools/list, invoke tools/call.

Transport is selected by the operator-configured endpoint alias (stdio or
Streamable HTTP). Protocol errors are separated from tool execution errors.
"""

from __future__ import annotations

import asyncio
import json
import time
from contextlib import AsyncExitStack
from typing import Any

import jsonschema
from mcp import ClientSession, types
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.exceptions import MCPError

from ...canonical import sha256_hex
from ...config import ConfigStore
from ...errors import BackendInvalidOutput, BackendUnavailable, DeadlineExceeded, ToolOpsError
from ...policy import extract_verdict
from ...projection import apply_projection, compile_projection
from ..base import InvokeResult, Observed


class MCPAdapter:
    def __init__(self, config: ConfigStore) -> None:
        self.config = config

    async def _connect(self, alias: str, timeout_seconds: float):
        endpoint = self.config.endpoint(alias)
        stack = AsyncExitStack()
        try:
            async with asyncio.timeout(timeout_seconds):
                transport = endpoint.get("transport")
                if transport == "stdio":
                    params = StdioServerParameters(
                        command=endpoint["command"],
                        args=endpoint.get("args") or [],
                        env=endpoint.get("env") or None,
                        cwd=endpoint.get("cwd") or None,
                    )
                    read, write = await stack.enter_async_context(stdio_client(params))
                elif transport in {"streamable_http", "http"}:
                    read, write = await stack.enter_async_context(
                        streamable_http_client(endpoint["url"])
                    )
                else:
                    raise BackendUnavailable(
                        "endpoint alias has an unsupported transport",
                        detail={"alias": alias},
                    )
                session = await stack.enter_async_context(ClientSession(read, write))
                init = await session.initialize()
        except BaseException as exc:
            await stack.aclose()
            if isinstance(exc, ToolOpsError):
                raise
            raise self._transport_error(exc, alias) from exc
        return stack, session, init

    @staticmethod
    def _transport_error(exc: BaseException, alias: str) -> ToolOpsError:
        if isinstance(exc, (asyncio.TimeoutError, TimeoutError)):
            return DeadlineExceeded(
                "MCP negotiation exceeded the deadline", detail={"alias": alias}
            )
        if isinstance(exc, MCPError):
            return BackendInvalidOutput(
                "MCP protocol error during negotiation",
                code="protocol_error",
                detail={"alias": alias},
            )
        return BackendUnavailable(
            "MCP backend is unreachable",
            detail={"alias": alias, "error": type(exc).__name__},
        )

    async def _list_tools(self, session: ClientSession) -> list[Any]:
        tools: list[Any] = []
        cursor: str | None = None
        while True:
            params = (
                types.PaginatedRequestParams(cursor=cursor) if cursor is not None else None
            )
            result = await session.list_tools(params=params)
            tools.extend(result.tools)
            cursor = result.next_cursor
            if not cursor:
                return tools

    async def _discover(self, session: ClientSession, tool_name: str):
        tools = await self._list_tools(session)
        for tool in tools:
            if tool.name == tool_name:
                return tool
        raise BackendInvalidOutput(
            "MCP server does not advertise the bound tool",
            code="tool_not_found",
            detail={"tool": tool_name},
        )

    async def inspect(self, manifest: dict, binding: dict, timeout_seconds: float) -> Observed:
        stack, session, init = await self._connect(binding["endpoint"], timeout_seconds)
        try:
            async with asyncio.timeout(timeout_seconds):
                tool = await self._discover(session, binding["tool_name"])
        finally:
            await stack.aclose()
        input_schema = tool.input_schema
        server_info = init.server_info.model_dump() if init.server_info else {}
        return Observed(
            identity={
                "server": server_info,
                "tool": tool.name,
                "protocol": init.protocol_version,
            },
            protocol=init.protocol_version,
            schemas={
                "input_schema": input_schema,
                "output_schema": tool.output_schema,
                "input_schema_digest": sha256_hex(input_schema),
            },
        )

    def check(self, binding: dict, observed: Observed) -> list[str]:
        findings: list[str] = []
        if observed.protocol != binding.get("protocol_version"):
            findings.append(
                f"negotiated protocol {observed.protocol} differs from the approved "
                f"{binding.get('protocol_version')}"
            )
        expected_digest = binding.get("schema_digest")
        observed_digest = observed.schemas.get("input_schema_digest")
        if expected_digest and observed_digest != expected_digest:
            findings.append("advertised input schema digest differs from the approved binding")
        return findings

    async def discover(self, alias: str, timeout_seconds: float = 10.0) -> dict:
        stack, session, init = await self._connect(alias, timeout_seconds)
        try:
            async with asyncio.timeout(timeout_seconds):
                tools = await self._list_tools(session)
        finally:
            await stack.aclose()
        return {
            "alias": alias,
            "protocol": init.protocol_version,
            "server": init.server_info.model_dump() if init.server_info else {},
            "tools": [
                {
                    "name": tool.name,
                    "description": tool.description or "",
                    "input_schema": tool.input_schema,
                    "input_schema_digest": sha256_hex(tool.input_schema),
                }
                for tool in tools
            ],
        }

    async def invoke(
        self, manifest: dict, binding: dict, input_value: dict, timeout_seconds: float
    ) -> InvokeResult:
        started = time.monotonic()
        stack, session, init = await self._connect(binding["endpoint"], timeout_seconds)
        try:
            async with asyncio.timeout(timeout_seconds):
                result = await session.call_tool(binding["tool_name"], input_value)
        except TimeoutError as exc:
            raise DeadlineExceeded("MCP call exceeded the deadline") from exc
        except ToolOpsError:
            raise
        except Exception as exc:
            raise BackendInvalidOutput(
                "MCP protocol error during tools/call",
                code="protocol_error",
                detail={"error": type(exc).__name__},
            ) from exc
        finally:
            await stack.aclose()
        if not isinstance(result, types.CallToolResult):
            raise BackendInvalidOutput(
                "MCP tools/call returned a non-call result",
                code="protocol_error",
                detail={"result": type(result).__name__},
            )
        if result.is_error:
            raise BackendInvalidOutput(
                "MCP tool reported an execution error", code="tool_execution_error"
            )
        raw = self._payload(result)
        if not isinstance(raw, dict):
            raw = {"text": raw}
        compiled = compile_projection(binding.get("projection") or {})
        output = apply_projection(raw, compiled)
        try:
            jsonschema.Draft202012Validator(manifest["output_schema"]).validate(output)
        except jsonschema.ValidationError as exc:
            raise BackendInvalidOutput(
                "MCP output does not satisfy the declared projection schema",
                detail={"path": list(exc.absolute_path)},
            ) from exc
        return InvokeResult(
            output=output,
            observed={
                "server": init.server_info.model_dump() if init.server_info else {},
                "tool": binding["tool_name"],
                "protocol": init.protocol_version,
            },
            latency_ms=(time.monotonic() - started) * 1000,
            verdict=extract_verdict(output),
        )

    @staticmethod
    def _payload(result: types.CallToolResult) -> Any:
        if isinstance(result.structured_content, dict):
            return result.structured_content
        texts = [
            block.text
            for block in result.content
            if getattr(block, "type", None) == "text" and isinstance(getattr(block, "text", None), str)
        ]
        if not texts:
            return {}
        text = "\n".join(texts)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"text": text}
