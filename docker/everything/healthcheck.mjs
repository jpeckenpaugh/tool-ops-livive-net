#!/usr/bin/env node
// MCP readiness probe: a JSON-RPC initialize handshake, not a TCP check (R-10.15).
// Works for both plain JSON and SSE responses. Ends the session it opened.
const url = process.argv[2] || "http://127.0.0.1:3001/mcp";
const REQUEST = {
  jsonrpc: "2.0",
  id: 1,
  method: "initialize",
  params: {
    protocolVersion: "2025-11-25",
    capabilities: {},
    clientInfo: { name: "toolops-healthcheck", version: "1" },
  },
};
const HEADERS = {
  "content-type": "application/json",
  accept: "application/json, text/event-stream",
};

function fail(message) {
  console.error(`not ready: ${message}`);
  process.exit(1);
}

function parsePayload(text) {
  const candidates = [];
  for (const line of text.split(/\r?\n/)) {
    if (line.startsWith("data:")) candidates.push(line.slice(5).trim());
  }
  candidates.push(text.trim());
  for (const candidate of candidates) {
    if (!candidate) continue;
    try {
      const parsed = JSON.parse(candidate);
      if (parsed && typeof parsed === "object" && parsed.result) return parsed;
    } catch {
      // SSE framing or partial body; try the next candidate.
    }
  }
  return null;
}

const controller = new AbortController();
const timer = setTimeout(() => controller.abort(), 4000);
let sessionId = null;
try {
  const response = await fetch(url, {
    method: "POST",
    headers: HEADERS,
    body: JSON.stringify(REQUEST),
    signal: controller.signal,
  });
  sessionId = response.headers.get("mcp-session-id");
  const text = await response.text();
  clearTimeout(timer);
  if (!response.ok) fail(`HTTP ${response.status}`);
  const payload = parsePayload(text);
  if (!payload) fail("no JSON-RPC result in initialize response");
  if (!payload.result || typeof payload.result.protocolVersion !== "string") {
    fail("initialize result carries no protocolVersion");
  }
  if (sessionId) {
    try {
      await fetch(url, {
        method: "DELETE",
        headers: { ...HEADERS, "mcp-session-id": sessionId },
        signal: AbortSignal.timeout(2000),
      });
    } catch {
      // Session cleanup is best-effort; readiness already proven.
    }
  }
  console.log(`ready: MCP ${payload.result.protocolVersion}`);
} catch (error) {
  clearTimeout(timer);
  fail(error && error.name ? error.name : String(error));
}
