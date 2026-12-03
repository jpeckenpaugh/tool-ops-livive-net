# Tool Ops stage manager

Use the [local build workflow](../build/00-README.md) when asked to run a Tool Ops build through architecture. Its stage inputs, outputs, and stopping point govern this run. The [pinned upstream meta role](../../references/open-code-workflows/instructions/meta/00-stage-manager.md) provides background on stage handoffs.

1. Start in the Tool Ops root. Read the concept, agent instructions, working-tree status, and any existing stage outputs. On a resumed run, check those outputs against the current concept and identify the first incomplete or affected stage.
2. Execute one in-scope stage at a time. Check that each output covers its input requirements and that decisions have either supporting reasoning or an explicit open question. Return incomplete work to the stage that owns it. Preserve existing user edits.
3. Hand the next stage the accepted artifacts and outstanding questions. Keep generated work in the parent repository. A stage handoff requires inspectable local files. Commits and pushes are separate actions requiring a user request.
4. At the end of Stage 05, present the architecture, the three review walkthroughs, and decisions needing an owner. Mark the handoff **Awaiting architecture review** and end the run. On review feedback, revise the affected artifacts and present them again.
5. Record explicit architecture approval when given. Engineering starts only on a separate request defining the implementation scope. Apply the same gate when resuming a run whose architecture already exists.
