# Reference projects

These six Git submodules preserve specific revisions of independent sister projects. Each offers evidence for a design decision or code worth studying. Including a reference does not make it part of the Tool Ops runtime or grant permission to copy its contents.

| Design question | Where to start |
|---|---|
| How can competing promotions be serialized and a previous version restored? | ModelOps Lab implements [promotion](mo-lab-livive-net/src/modelops_lab/promotion.py) and [rollback](mo-lab-livive-net/src/modelops_lab/rollback.py). Its [serving and rollback integration tests](mo-lab-livive-net/tests/integration/test_serving_rollback_postgres.py) show how a model lifecycle can inform the tool lifecycle. |
| Where could expected facts and traceable evaluation inputs come from? | The RAG corpus generator maintains a [fact ledger](rag-data-synthesizer/corpus/fact-ledger.yaml) and a [PDF renderer](rag-data-synthesizer/scripts/render_pdfs.py). Pick a ledger fact with a supporting document when designing a retrieval fixture. |
| How might we check that a retrieval tool still finds the supporting passage? | Follow the [browser vector store](rag-poc/src/engine/vectorStore.ts) to see how retrieval works. The [standalone Node check](rag-poc/scripts/test-engine.mjs) reproduces engine algorithms independently. Verifying retrieval through the browser requires exercising the browser path. |
| How should a CLI adapter represent process completion and the tool's own verdict? | Snap Cite's [CLI entry point](snap-cite-livive-net/snapcite/__main__.py) and [evaluation engine](snap-cite-livive-net/snapcite/engine.py) show where exit status and structured citation evidence are produced. |
| How might permissions differ for tool invocation and approval? | Snow CUAD’s [database grants](snow-cuad/sql/08_grants.sql) limit the shared Snowflake session. Its five user logins share that database role and are handled by the [application authentication code](snow-cuad/app/auth.py). Tool Ops roles remain a separate design decision. |
| How can a concept become a reviewable architecture? | Open Code Workflows supplies the [build stages](open-code-workflows/instructions/build/00-README.md) and [architect brief](open-code-workflows/instructions/build/05-architecture.md) as process references. |

The planned MCP integration suite uses two separately launched test dependencies, the official Everything and Time servers. Their upstream sources and intended checks are in the [MCP test scenarios](../concept.md#mcp-test-backends).

## Inspecting and citing a revision

From the repository root, run `git submodule status` to see checkout revisions. A leading space means the checkout matches the parent index, a minus means it needs initialization, and a plus means it differs. Use `git submodule status --cached` to read the pins directly from the index. Initialize an individual checkout with `git submodule update --init references/<repository-name>`.

When a reference informs a Tool Ops change, cite the upstream repository, exact commit, and file path. See the [agent instructions](../AGENTS.md) for adapting code and recording verification.
