# Tool Ops build through architecture

Start with the [local stage manager](../meta/00-stage-manager.md). This is the Tool Ops adaptation of the [upstream build workflow](../../references/open-code-workflows/instructions/build/00-README.md). The deliverable is a reviewable architecture for the MVP described in the [concept](../../concept.md). All output paths below are relative to the Tool Ops root.

| Stage | Inputs and work | Handoff |
|---|---|---|
| 01 · Concept | Use the existing human-owned concept as the seed. Flag contradictions for review. If the seed is missing, ask for it. | Existing `concept.md` |
| 02 · Features | Decompose the concept into observable lifecycle outcomes. Cover registration, evaluation, approval and activation, invocation, monitoring and drift, and rollback. Map each feature to the concept’s acceptance scenarios. | One `features/NN-name.md` per feature |
| 03 · Feature briefs | Expand each feature into actors, inputs, outcomes, failure cases, and acceptance checks. Cover MCP and CLI where behavior differs. Identify ambiguities such as a caller requesting an inactive version. | One matching `features/briefs/NN-name.md` per feature |
| 04 · System engineering | From the briefs and proposed stack, document Compose services, process boundaries, test dependencies, release pinning, storage options, and assumptions. Defer dependency installation, lockfiles, startup scripts, and service scaffolding until engineering. | `environment-notes.md` |
| 05 · Architecture | Use the concept, briefs, and environment notes to specify module boundaries, the manifest, adapter contracts, state transitions, active-version resolution, gateway responses, and audit evidence. Describe the admin CLI and gateway clients. Trace requirements to the proposed design and flag unresolved choices. | `docs/architecture.md` and the review handoff below |

Keep a short handoff for each completed design stage (02–05) in `summaries/NN-name.md`, listing outputs, decisions, and open questions. Cite pinned sister-project sources when borrowing a design. Everything and Time are planned MCP test processes. The choice of CLI fixture remains open.

## Architecture review handoff

In the architecture document, give each numbered acceptance scenario from the concept a row with its feature brief and proposed verification method. Flag any scenario that lacks coverage. Include these three walkthroughs in the same document. For unresolved behavior, present the proposed choice and its consequence to the reviewer.

- **Activation and rollback.** Follow a request before and after rollback. Identify the active pointer, the version actually invoked, and the evidence retained. Introduce a controlled change to a backend’s output and show which evaluation detects the drift before rollback.
- **MCP interchangeability.** Follow discovery, evaluation, and invocation against Everything, then show which endpoint and tool-binding settings change for Time using the same adapter.
- **Failure and audit.** Show the caller response and audit record for a disallowed CLI invocation rejected before the binary starts, an unreachable backend, and a completed invocation with an unfavorable tool verdict.

Use `summaries/05-architecture.md` as the review record. Link the architecture, identify the reviewed contents by commit or by file hash for uncommitted work (`git hash-object docs/architecture.md`), and list open decisions. Record review status and subsequent human approval against that snapshot. This ends the design run. The [stage manager](../meta/00-stage-manager.md) handles revisions and approval before a separately requested engineering phase.
