# Stage 04 · Local environment proposal

| Compose process | Responsibility and access |
|---|---|
| Gateway | Single Python 3.12 / FastAPI process owns SQLite migrations, registry, evidence and audit on one persistent volume. Expose its HTTP port on loopback. Admin CLI and agents use this API. |
| CLI runner | Internal authenticated service starts only installed executable profiles. Run unprivileged with read-only root, bounded CPU, memory and process count, ephemeral per-call workspace and restricted network. Only gateway can submit calls. |
| Everything and Time | Separate integration-profile services, each with a distinct Streamable HTTP endpoint. Tool names, output mappings, endpoint aliases and credentials live in binding configuration. |
| Test driver | One-shot Pytest process waits for readiness, then drives admin and invocation APIs. Controlled fixtures supply deterministic drift, outage and cancellation. |

Gateway owns orchestration for both evaluation and invocation. A bounded evaluation worker in the gateway process uses the same adapters, independent deadlines and test credentials. A restart marks unfinished evaluations interrupted. Mount secrets as runtime files. Publish only aggregate metrics and protect operator-facing evidence.

Choose SQLite for one host and modest write concurrency. Files alone complicate atomic evidence and pointer changes. PostgreSQL is an option for multiple writers or replicas. Start demo runs on new named volumes and separately verify persistence after restarting the gateway.

Engineering must record exact Everything and Time package releases, image digests, MCP client and negotiated protocol, CLI executable digest, runtime dependencies and suite hashes. Check native Streamable HTTP support at the selected releases. If Time requires stdio, pin a transport bridge alongside Time and test the exposed HTTP endpoint through Tool Ops. Surface an incompatible pairing as a fixture failure. No release pairing has been tested here.

Assume a local Compose engine with capacity for both fixtures and the runner. Readiness requires a writable registry and fixture-specific discovery or CLI version probes. Proposed clean-checkout verification includes both positive and negative gateway calls, durable evidence and a second run with fresh state. CLI fixture selection and host isolation support remain review items.
