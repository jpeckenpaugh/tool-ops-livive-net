# Tool Ops MVP architecture

Review proposal for a single-host control plane. The [concept](../concept.md) sets the lifecycle and mandates Everything and Time. The [environment notes](../environment-notes.md) define the proposed deployment and release qualification. All checks below are planned Tool Ops acceptance tests.

## Interfaces and ownership

Agents and service clients send a bearer token and JSON to `POST /tools/{name}/invoke`. The body contains `input` and an optional `version` assertion. Operators use a thin admin CLI over authenticated HTTP. Proposed commands are `register`, `eval`, `reject`, `approve`, `promote`, `rollback`, `discover`, and `inspect`. Each reports the resource ID and outcome. The proposed `serve` command starts the gateway. Discovery requires owner access to a configured endpoint. Consumers can inspect the active public contract only.

The gateway authenticates callers, snapshots the active binding, checks scope, rate and schema, and reserves a durable audit row before dispatch. Registry operations own all SQLite writes. The evaluation worker selects fixtures and records assertions. The MCP adapter owns negotiation, discovery and calls. The CLI adapter submits typed jobs to an isolated runner. Monitoring reads invocation and evaluation events. Admin mutations and consumer calls share policy and registry modules.

## Immutable manifest and adapter contract

Accept YAML, validate as a closed schema and digest canonical JSON. Require `manifest_version: 1`, name, immutable owner-assigned version, owner, description, object input and output JSON Schemas with an explicit supported dialect, side-effect class, scopes, secret reference names, positive deadline and rate budget, bounded retry count, and human approval policy. Reject duplicate keys, unknown schema revisions, unresolved references and inconsistent limits. Tool version identifies the whole governed contract. Backend identity is independently observed and recorded.

Exactly one binding is required. MCP binds an operator-configured endpoint alias, remote tool name, expected protocol, discovered schema digest and declarative output projection. CLI binds an operator-installed profile revision and digest. The profile fixes absolute binary and version, typed positional/flag slots, allowed values, working directory, environment names and JSON output parser. Freeze resolved non-secret configuration in the version digest. Secret rotation resolves the reference at call time. An owner cannot supply a destination URL, filesystem path or executable through invocation input.

Both adapters expose inspect(binding) → identity and schemas, check(binding, observed) → compatibility findings, and invoke(binding, validated input, deadline, request ID) → typed output or classified failure with timing and observed identity. MCP negotiates, pages through tools/list and invokes tools/call. Parse protocol and tool execution errors before mapping content. CLI executes an argv array directly, constructs a minimal environment and bounds output size. Kill and reap the process group on timeout. The runner repeats profile checks before spawn. Exit policy and output schema distinguish process failure from a valid negative verdict. Default retries to zero. Permit bounded transient retries only for explicitly safe read-only calls within the original deadline.

## Registry, evidence and routing

Store version rows keyed by (name, version), evaluation runs keyed by run ID, approval and rejection events, one active pointer per tool with a generation, transition history, drift findings and invocation attempts. Each evaluation binds the manifest digest, backend fingerprint, suite revision, policy revision, timestamps, compatibility, scope/secret checks, negative and golden results, and configured latency/error budgets. Fixtures declare thresholds and sample counts. Only a completed passing run can support approval. Keep failed runs inspectable. Evaluate mutating operations only against isolated test targets.

Registration creates draft. A passing run marks evaluated. A recorded human decision links the passing run and marks approved. A failed run blocks promotion, and explicit rejection records actor and reason. A revised contract gets a new version. Active is derived from the pointer. Displaced versions retain approval unless deprecated or revoked. Deprecating an active target requires atomic replacement or disabling its route. Rollback is a pointer-history event.

Promotion and rollback probe the target against its current backend, verify its exact approved digest, repeat required golden checks and record fresh evidence. In one transaction recheck approval, policy, evidence and expected pointer generation, then write the pointer, increment its generation and append actor, reason, old/new version and evidence ID. Failed probes and stale generations leave the route intact and record the failed attempt. A remote backend can change after a probe. Ongoing checks bound the time until detection.

Calls resolve the pointer once. A supplied version must match. Hold the selected immutable version and generation through completion even if an operator switches routes. Return request ID, name, resolved version, generation and either validated output or stable error code. Use 401/403 for authentication or scope, 404 for unknown tool, 409 for inactive pins or absent active binding, 422 for invalid input, 429 for quota, 502 for invalid backend output, 503 for unavailable backend and 504 for deadline. A version can be absent in evidence for pre-resolution denials.

Audit includes time, principal or anonymous marker, tool, requested and resolved version, generation, keyed hash of canonical input, dispatch status, outcome, domain verdict if defined, latency and correlation ID. Record attempts and finalize before reporting success. If durable admission fails, return 503 before dispatch. After a crash retain pending attempts as indeterminate and avoid replaying potentially mutating calls. Limit metric labels to tool and bounded outcome classes. Provide call counts, latency, validation failures, backend errors and drift counters. Keep raw inputs, outputs, tokens and CLI stderr out of logs.

## Walkthrough 1 · Activation and rollback

Use a controlled read-only echo fixture with separate endpoints A and B. Approve v1 on A. Promote approved v2 on B at generation 2. Request R1 sends “blue”, resolves v2/g2, and returns “blue”. Change only B to return “green”. Its output still passes the string schema. A sampled golden evaluation of “blue” fails exact equality, records the observed mismatch on the synthetic fixture and emits a drift finding against the approved v2 baseline.

An operator issues one rollback command targeting v1 with generation 2 and the drift finding as reason. Probe A, verify compatibility and the “blue” golden, then commit v1/g3. R2 returns “blue” from v1/g3. R1 retains v2/g2 even if it finished after the switch. Inspect both request records, approvals, failed evaluation and transition. If A and B share the regression, the target golden fails and generation 2 stays in place.

## Walkthrough 2 · MCP interchangeability

Configure Everything at endpoint alias everything-http. Use Tool Ops discovery to negotiate and list tools. Select the proposed echo binding if the pinned release advertises it, capture its actual input schema, and configure a projection for its declared result shape. Register, evaluate a fixed “blue” case, approve, promote and call via the gateway. Verify tools/call targeted the discovered name, normalized output contains the expected echo, and the audit version equals the promoted version.

Use a separate Time process at time-http. Change the endpoint alias and remote binding to the discovered time-conversion tool, with its advertised argument schema and result projection. Its own fixture supplies 09:00 UTC and Asia/Tokyo and expects 18:00 local time. Repeat discovery, registration, evaluation, approval, activation and gateway invocation. Inspect remote call identity and the normalized time. Both runs use the same adapter binary and protocol path. Engineering must qualify the two pinned releases and any HTTP transport bridge.

## Walkthrough 3 · Failure and audit

| Case | Caller sees | Evidence |
|---|---|---|
| Validly shaped CLI request selects a forbidden argument value under the executable profile | 403 policy_denied, request ID and resolved version | Principal, input hash, version/generation, rejected before dispatch, zero child starts. Confirm using an independent runner spawn counter. |
| MCP endpoint unreachable after resolution | 503 backend_unavailable with request ID and version | Dispatch attempted, endpoint alias, attempt count, elapsed time and transport outcome. Increment backend-error count. |
| CLI exits successfully and returns valid JSON with verdict unfavorable | 200 with validated output and unfavorable verdict | Dispatch completed, exit success, verdict unfavorable, latency and request ID. Count completed calls separately from unfavorable verdicts. |

## Acceptance trace

| Concept scenario | Feature brief | Proposed verification |
|---|---|---|
| 1 | [Reproduce the lifecycle locally](../features/briefs/07-local-demo.md) | Start Compose from a clean clone and empty volume. Wait for gateway readiness and both MCP discovery probes. |
| 2 | [Register a version](../features/briefs/01-registration.md) | Discover Everything via Tool Ops, register the advertised schema and inspect its draft digest. |
| 3 | [Register a version](../features/briefs/01-registration.md) | Register a permitted CLI profile, then submit an unknown executable and verify rejection. |
| 4 | [Evaluate a candidate](../features/briefs/02-evaluation.md) | Run the versioned suite and compare individual contract and golden assertions with stored evidence. |
| 5 | [Evaluate a candidate](../features/briefs/02-evaluation.md) | Force a golden failure and submit a forbidden CLI argument. Verify rejection reason, zero unsafe starts and denied promotion. |
| 6 | [Approve and activate](../features/briefs/03-promotion.md) | Approve the passing run, activate, then race two updates with one expected generation. Only one commits. |
| 7 | [Invoke the active binding](../features/briefs/04-invocation.md) | Invoke by name through HTTP and verify the resolved version and normalized output. An inactive assertion returns 409. |
| 8 | [Inspect calls and detect drift](../features/briefs/05-observation.md) | Join success, denial and timeout records by request ID. Check counters, latency histogram and payload redaction. |
| 9 | [Inspect calls and detect drift](../features/briefs/05-observation.md) | Change a fixture result without changing its schema. Inspect the golden mismatch and drift event. |
| 10 | [Restore an approved version](../features/briefs/06-rollback.md) | Run rollback with a reason, compare calls across generations, then exercise a failed target probe. |
| 11 | [Reproduce the lifecycle locally](../features/briefs/07-local-demo.md) | Repeat the complete public-entry-point demo on another fresh volume, including Everything, Time and CLI. Compare expected results and state history. |

## Decisions for review

D1. Routing and consumers. Prefer an agent/service HTTP API, owner-only live discovery and one global active pointer per tool. Explicit inactive pins return 409. This keeps rollback effective for every new call and excludes per-team canaries.

D2. Persistence and contracts. Prefer SQLite, single gateway writer and immutable v1 manifests with versioned binding snapshots. This makes local transitions transactional and requires a migration for replicated deployment or a new schema dialect.

D3. Trust and approval. Prefer scoped static tokens from mounted secrets, separate owner and human approver identities, and explicit activation. Mutating tools need isolated evaluation targets. This requires local credential provisioning and an available second identity.

D4. Fixture and delivery order. Build MCP first using Everything echo and Time conversion, then a tiny read-only JSON verdict CLI with an operator-owned executable profile. This proves interchangeability early and limits the CLI safety claim to the tested sandbox. Qualify exact releases and transport support during engineering.

D5. Evidence and operations. Require one positive golden, negative input, failure path, compatibility and safety checks, plus per-tool budget checks. Probe read-only tools every five minutes and before a route change. Surface drift in inspect and metrics. Retain invocation details for 30 days and keep promotion evidence for the version lifetime. This trades bounded local storage and probe traffic for a possible five-minute detection delay.

D6. Recovery. Require a passing live target probe and golden before rollback, preferably against independently addressable backend revisions. During shared outages rollback may be refused. Operators then need to restore a compatible backend before routing can recover.
