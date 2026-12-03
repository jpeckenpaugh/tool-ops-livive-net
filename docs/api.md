# Tool Ops gateway HTTP API

Fixed route table per PM ruling R-06.1. The admin CLI in stage 07 consumes exactly these paths; there is no catch-all admin route.

All responses are JSON except `/metrics`. Authentication is a bearer token from `configs/tokens.json` (runtime file; `configs/tokens.example.json` is the committed example). Roles are `owner`, `approver` and `consumer`. A token carries scopes that must cover the manifest's `scopes` on invocation.

## Routes

| Method | Path | Role | Purpose |
|---|---|---|---|
| `GET` | `/healthz` | none | Liveness and registry reachability |
| `GET` | `/metrics` | none | Prometheus text exposition |
| `POST` | `/discover` | owner | Negotiate with an endpoint alias and page `tools/list` |
| `POST` | `/tools/{name}/versions` | owner | Register an immutable manifest as a draft |
| `GET` | `/tools/{name}` | consumer | Inspect the active public contract only |
| `GET` | `/tools/{name}/versions/{version}` | owner | Inspect a version, its evidence, approvals and drift |
| `POST` | `/tools/{name}/versions/{version}/evaluate` | owner | Run the pinned suite and record evaluation evidence |
| `POST` | `/tools/{name}/versions/{version}/reject` | approver | Record a rejection with a reason |
| `POST` | `/tools/{name}/versions/{version}/approve` | approver | Link a passing evaluation to a human approval |
| `POST` | `/tools/{name}/promote` | approver | Probe the target, then move the pointer |
| `POST` | `/tools/{name}/rollback` | approver | Probe a previously active version, then move the pointer |
| `POST` | `/tools/{name}/invoke` | consumer | Resolve the pointer once and dispatch |

## Bodies

### `POST /discover`

```json
{"alias": "fixture-a"}
```

Returns `{"alias", "protocol", "server", "tools": [{"name", "description", "input_schema", "input_schema_digest"}]}`.

### `POST /tools/{name}/versions`

```json
{"manifest": "<YAML text>"}
```

`name` must equal `manifest.name`. `201` returns `{"name", "version", "digest", "owner", "status"}`.

### `POST .../evaluate`

```json
{"suite": "echo"}
```

`suite` defaults to the tool name and names a file in `configs/suites/`. Returns `{"run_id", "name", "version", "status", "suite_revision", "checks", "digest"}`.

### `POST .../approve`

```json
{"evaluation_id": "<run id>", "reason": "optional"}
```

The evaluation must be passing and bound to the version digest. The approver may not be the manifest owner. If the manifest lists `approvers`, the principal must appear there.

### `POST .../reject`

```json
{"reason": "why this candidate is refused"}
```

### `POST /tools/{name}/promote`

```json
{"version": "1.0.0", "expected_generation": 0, "reason": "optional"}
```

`expected_generation` is the *current* pointer generation (`0` for the first activation; PM ruling R-06.5). The target must be approved with a passing evaluation for its exact digest. A live probe is recorded as separate `promotion_probe` evidence, then the pointer moves atomically.

### `POST /tools/{name}/rollback`

```json
{"version": "1.0.0", "expected_generation": 2, "reason": "required"}
```

The target must be approved and have been active before. A `rollback_probe` row is recorded first.

### `POST /tools/{name}/invoke`

```json
{"input": {"message": "blue"}, "version": "1.0.0"}
```

`version` is an optional assertion. A mismatch with the pointer is `409 inactive_version_pin`; an unknown version is `404 unknown_version`. Success returns:

```json
{"request_id": "...", "name": "echo", "version": "1.0.0", "generation": 1, "output": {"message": "blue"}, "verdict": "unfavorable"}
```

`verdict` appears only when the backend output carries one (A2).

## Error mapping

| Status | Code | Condition |
|---|---|---|
| 401 | `unauthenticated` | Missing or invalid bearer token |
| 403 | `forbidden`, `insufficient_scope`, `policy_denied`, `not_an_approver` | Role, scope, approver-list or executable-profile denial |
| 404 | `unknown_tool`, `unknown_version`, `unknown_suite` | Resource absent |
| 409 | `inactive_version_pin`, `no_active_binding`, `stale_generation`, `not_approved`, `not_evaluated`, `evidence_mismatch`, `probe_failed`, `version_exists`, `already_active`, `not_previously_active`, `self_approval` | State conflict; route untouched |
| 422 | `invalid_request`, `invalid_input` | Body or tool input invalid |
| 429 | `quota_exceeded` | Rate budget exhausted |
| 502 | `backend_invalid_output`, `backend_process_failed`, `protocol_error`, `tool_execution_error`, `tool_not_found` | Backend returned an unusable result |
| 503 | `backend_unavailable`, `admission_failed` | Backend unreachable or durable admission failed before dispatch |
| 504 | `deadline_exceeded` | Manifest deadline elapsed |

`self_approval` is 409, not 403: the actor is already authorized to approve, but the conflict-of-interest rule makes their own decision a state conflict (PM ruling).

Envelope: `{"error": {"code", "message", "request_id"?, "version"?, "generation"?, "detail"?}}`.

Per A1, resolution happens before policy checks: a 401/403 raised before resolution omits `version`/`generation`; a denial after resolution includes both. Success responses always carry `request_id`, `version` and `generation`.
