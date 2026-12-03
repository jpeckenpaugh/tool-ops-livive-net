"""Server-rendered HTML for the demo console.

No template dependency and no external assets: plain string composition with
``html.escape`` on every interpolated value (R-11.2, R-11.21).
"""

from __future__ import annotations

import html
import json
from typing import Any

STYLE = """
body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
       margin: 2rem auto; max-width: 72rem; padding: 0 1rem; color: #1d2430; }
h1 { font-size: 1.5rem; margin-bottom: 0.25rem; }
h2 { font-size: 1.1rem; margin-top: 2rem; border-bottom: 1px solid #d7dce4; padding-bottom: 0.3rem; }
table { border-collapse: collapse; width: 100%; margin-top: 0.75rem; font-size: 0.9rem; }
th, td { border: 1px solid #d7dce4; padding: 0.35rem 0.5rem; text-align: left; vertical-align: top; }
th { background: #f2f5f9; }
code, pre { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.85rem; }
pre { background: #f6f8fb; border: 1px solid #d7dce4; padding: 0.6rem; overflow-x: auto; }
.banner { background: #fff4d6; border: 1px solid #e6c15a; padding: 0.6rem 0.8rem; margin: 1rem 0; }
.muted { color: #5b6675; }
.ok { color: #166534; font-weight: 600; }
.down { color: #b91c1c; font-weight: 600; }
form { display: inline-block; margin: 0.5rem 0.75rem 0.5rem 0; padding: 0.75rem;
       border: 1px solid #d7dce4; border-radius: 6px; vertical-align: top; }
label { display: block; font-size: 0.85rem; margin-bottom: 0.25rem; }
input[type=text] { width: 14rem; padding: 0.3rem; }
button { padding: 0.35rem 0.7rem; margin-top: 0.4rem; }
"""


def _e(value: Any) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    return html.escape(value, quote=True)


def _json(value: Any) -> str:
    return _e(json.dumps(value, indent=2, sort_keys=True, default=str))


def _v(value: Any) -> str:
    return "&mdash;" if value is None or value == "" else _e(value)


def _endpoint_rows(endpoints: list[dict]) -> str:
    rows = []
    for endpoint in endpoints:
        state = (
            f'<span class="ok">up</span>'
            if endpoint.get("state") == "up"
            else f'<span class="down">down</span>'
        )
        if endpoint.get("error"):
            state += f' <span class="muted">({_e(endpoint["error"])})</span>'
        rows.append(
            "<tr>"
            f"<td>{_e(endpoint['alias'])}</td>"
            f"<td>{_v(endpoint.get('transport'))}</td>"
            f"<td>{'yes' if endpoint.get('qualified') else 'no'}</td>"
            f"<td>{state}</td>"
            f"<td>{_v(endpoint.get('protocol'))}</td>"
            f"<td>{_v(', '.join(endpoint.get('tools') or []))}</td>"
            "</tr>"
        )
    return (
        "<table><thead><tr><th>Alias</th><th>Transport</th><th>Qualified</th>"
        "<th>State</th><th>Protocol</th><th>Advertised tools</th></tr></thead>"
        f"<tbody>{''.join(rows) or '<tr><td colspan=\"6\">no aliases configured</td></tr>'}</tbody></table>"
    )


def _tool_rows(tools: list[dict]) -> str:
    rows = []
    for tool in tools:
        rows.append(
            "<tr>"
            f"<td>{_e(tool['name'])}</td>"
            f"<td>{_v(tool.get('active_version'))}</td>"
            f"<td>{_v(tool.get('generation'))}</td>"
            f"<td>{_v(tool.get('status'))}</td>"
            f"<td>{_v(tool.get('evidence_count'))}</td>"
            f"<td>{_v(tool.get('drift_count'))}</td>"
            "</tr>"
        )
    return (
        "<table><thead><tr><th>Tool</th><th>Active version</th><th>Generation</th>"
        "<th>Status</th><th>Evidence</th><th>Drift</th></tr></thead>"
        f"<tbody>{''.join(rows) or '<tr><td colspan=\"6\">no tools registered</td></tr>'}</tbody></table>"
    )


def _results(results: list[dict]) -> str:
    if not results:
        return '<p class="muted">No scenario has run in this request.</p>'
    blocks = []
    for result in results:
        body = result.get("payload")
        rendered_body = f"<pre>{_json(body)}</pre>" if body is not None else ""
        status = result.get("status")
        blocks.append(
            "<tr>"
            f"<td>{_e(result.get('label'))}</td>"
            f"<td>{_v(status)}</td>"
            f"<td><code>{_v(result.get('request_id'))}</code></td>"
            f"<td>{_v(result.get('version'))}</td>"
            f"<td>{_v(result.get('generation'))}</td>"
            f"<td>{_e(result.get('note') or '')}{rendered_body}</td>"
            "</tr>"
        )
    return (
        '<table><thead><tr><th>Step</th><th>HTTP</th><th>Request ID</th>'
        "<th>Version</th><th>Generation</th><th>Result</th></tr></thead>"
        f"<tbody>{''.join(blocks)}</tbody></table>"
    )


def error_page(message: str, status: int) -> str:
    return (
        "<!doctype html><html><head><meta charset=\"utf-8\">"
        "<title>Tool Ops demo console</title>"
        f"<style>{STYLE}</style></head><body>"
        "<h1>Tool Ops demo console</h1>"
        f'<div class="banner">{_e(message)}</div>'
        f"<p class=\"muted\">HTTP {int(status)}</p>"
        "</body></html>"
    )


def page(
    *,
    gateway: dict,
    endpoints: list[dict],
    tools: list[dict],
    csrf: dict[str, str],
    results: list[dict],
) -> str:
    nonce = _e(csrf["nonce"])
    proof = _e(csrf["proof"])
    counts = gateway.get("counts") or {}
    count_line = ", ".join(
        f"{_e(name)}: {_v(value)}" for name, value in counts.items()
    )
    return (
        "<!doctype html><html><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>Tool Ops demo console</title>"
        f"<style>{STYLE}</style></head><body>"
        "<h1>Tool Ops demo console</h1>"
        '<div class="banner"><strong>This page mutates this gateway\'s registry and is '
        "not the API.</strong> Scenarios run as fixed demo principals; the browser "
        "token only opens this page.</div>"
        "<h2>Gateway</h2>"
        f"<p>Status: <span class=\"ok\">{_e(gateway.get('status'))}</span><br>"
        f"Database: <code>{_e(gateway.get('db_path'))}</code><br>"
        f"Counts: {count_line or '&mdash;'}</p>"
        "<h2>Endpoints</h2>"
        f"{_endpoint_rows(endpoints)}"
        "<h2>Registered tools</h2>"
        f"{_tool_rows(tools)}"
        "<h2>Scenarios</h2>"
        '<form method="post" action="/ui/scenarios/seed">'
        f'<input type="hidden" name="nonce" value="{nonce}">'
        f'<input type="hidden" name="proof" value="{proof}">'
        "<strong>1. Seed and activate</strong>"
        '<p class="muted">Register, evaluate, approve and promote a demo echo '
        "version. Re-running with the same digest reuses it.</p>"
        "<button type=\"submit\">Seed and activate</button></form>"
        '<form method="post" action="/ui/scenarios/invoke">'
        f'<input type="hidden" name="nonce" value="{nonce}">'
        f'<input type="hidden" name="proof" value="{proof}">'
        "<strong>2. Invoke</strong>"
        '<label for="message">Message (max 128 characters)</label>'
        '<input type="text" id="message" name="message" maxlength="128" value="blue">'
        "<button type=\"submit\">Invoke active echo</button></form>"
        '<form method="post" action="/ui/scenarios/promote-rollback">'
        f'<input type="hidden" name="nonce" value="{nonce}">'
        f'<input type="hidden" name="proof" value="{proof}">'
        "<strong>3. Promote v2, then roll back</strong>"
        '<p class="muted">Prepares a second approved version, promotes it, then '
        "rolls back to the first.</p>"
        "<button type=\"submit\">Promote and roll back</button></form>"
        "<h2>Scenario results</h2>"
        f"{_results(results)}"
        "<h2>Drift</h2>"
        '<p class="muted">Drift is not a console scenario: the live servers offer '
        "no mutation knob. Run <code>scripts/demo.sh</code> for the drift "
        "walkthrough.</p>"
        "</body></html>"
    )
