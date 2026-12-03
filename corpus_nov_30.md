Corpus Synthesis: 14 Months of Agentic & Deterministic Systems (github.com/jpeckenpaugh)

About This Document and Its Cast

This overview describes the public GitHub work of Jarad Peckenpaugh. Three parties are involved:

- Jarad Peckenpaugh — the human who built the corpus described here; referred to in the third person throughout.
- Gemini — the AI agent that produced the original draft of this overview.
- DeepSeek — a second AI agent, reviewing and revising that draft.

"The corpus" refers to Jarad's collected public repositories, and "Jarad's work" to the projects catalogued below.

IMPORTANT

The Central Arc in One Sentence: Across 80 public repositories (79 created between September 29, 2025 and November 30, 2026, including 44 custom-domain deployments across livive.net, seekdepth.org, and seekdepth.net), Jarad's work is not a collection of disconnected side projects—it is a single, continuous empirical investigation into where stochastic neural models belong (offline at build time, or at the outer I/O edge) and where deterministic, inspectable state machines must take over (at the runtime core, executing 100% client-side in the browser).

1. Portfolio Telemetry at a Glance
Metric	Count / Span	Notes
Total Public Repositories	80 (78 original + 2 forks)	Pre-agentic baseline dwarf (2024-09-11), followed by 79 repos from 2025-09-29 → 2026-11-30 (67 built in Aug–Nov 2026 alone).
Live Static Deployments	63 GitHub Pages repos (44 w/ custom CNAMEs)	41 *.livive.net subdomains (www.livive.net hub generated from private backend-livive-net), plus seekdepth.org, seekdepth.net, and wasm-fb.livive.net.
Models & Harnesses Audited in the Wild	15+ explicitly benchmarked or orchestrated	Gemini CLI, OpenCode (cot / doc / code / serve), Claude Code, Codex; DeepSeek R1 / V4 Flash / V4.1-Flash, GPT-4 / GPT-5 / o3 / GPT-5.5 / GPT-6.1-Sol, Fable 5.2, Opus 5.5, Gemini 2.5 Pro / 3.5 Extended Thinking / 4 Neon, Llama 3.2 / 4 Scout, Gemma 2 / 4, Qwen 2.5, SmolLM2, Kokoro v1.0, Supertonic 3, Chatterbox.
Runtime Compression Trajectory	143 MB → < 200 KiB	From Pygbag/Pyodide Python-in-WASM (63–143 MB) down to zero-dependency #![no_std] Rust/WASM (157–600 KiB in wasm-fb, 1,939 B ONNX in trot, 380 KB DOS transformer in tiny-rs).
2. The Evolutionary Helix — Ceilings, Cross-Sections, and Reflections

The word "spiral" survives here only as a shorthand. Time in the corpus runs in one direction: Act I through Act VI, one frontier model succeeding the last. What recurs is not the calendar but the cross-section. Each era strikes a ceiling — context decay in 1M-token CLI agents, role collapse in multi-agent factories, static hosting on GitHub Pages, stochastic reviewers rubber-stamping plausible flaws, fragile third-party WASM wrappers — and that ceiling forces the next era to be built one layer higher. Read along the axis, the story is linear; read across it, and the same problems return at greater capability. The shape is a helix, not a circle.

Three properties make the helix legible.

Axis — every ceiling births the next era. The constitutions of Act I answer context decay; sm3's SQLite state machine answers role collapse; the zero-backend migration of Act III answers hosting limits; 31_cde answers the verification crisis; the from-scratch #![no_std] Rust of Act V answers wrapper fragility; WEFT and LOOM answer the need to run many of those substrates at once.

Cross-section — recurring motifs. The same domains are re-solved each turn, which is what makes the eras comparable at all. Tic-Tac-Toe runs from vibe-tic-tac-toe ($0.15, static JS) through fast-ttt (curl/ASCII) and p2p-ttt (WebRTC + sql.js OPFS) to the park tiles of pp-livive-net. Minesweeper runs from a 9-checkpoint ONNX arcade through the no_std bitboard and Burnside collapse of mines-sm to the 488-voxel Godot shell of gm-livive-net. Chess and Checkers run from chk's WebGPU banter through gemini-chess to the no_std Minimax and AutoPilot of wasm-fb. Governance runs from the gemini_bootstrap constitution through sm3, the open-code-workflows 9-stage line, the YODAYAT seatbelt, snap-cite's Touchstones, and the AGENTS.md orientation maps.

Reflections — the view from the tip. The frontier agent standing at the latest point can look back down the axis and see its predecessors still legible in the layers beneath it, not as history but as structure. The corpus enacts this literally: wasm-fb mounts mines-sm, mines, gm, chk, and chs inside its Files app; tiny-rs runs TINY 2.1, "Written by Fable 5.2 and trained by Opus 5.5"; dgen's 1,404 Kokoro clips and rasp's phase-vocoder voices play inside pp-livive-net. Each later layer encloses the earlier one.

What the helix is not: a loop. Nothing returns to an earlier state, Act VI does not restart Act I, and no era re-runs its predecessor. The resemblance between turns is procedural — the same motif re-solved with a better substrate — never a cycle in time. The "spiral" is only the shape a recurring cross-section makes when it is extruded along a one-way axis.

3. Six Chronological Acts
Act I — CLI Constitutions, Closed Worlds & Context Guardrails (Sep 2025 – Jun 2026 · Repos #02–#11)

Long before multi-agent swarms, Jarad's earliest repos established three instincts that never changed:

Prefer small, inspectable rules over opaque neural rewrites (02_nexttext, Sep 2025): Uses deterministic longest-first regex + lexicons with zero runtime dependencies and a flag_only=True human-review marker ([[nexttext:review ...]]) rather than trusting an LLM to rewrite text silently.
Wrap CLI agents in explicit constitutions (03_gemini_bootstrap, Oct 2025): Diagnoses five failure modes of 1M-context CLI agents—Context Decay ("Amnesia"), Role Drift ("Overzealous Helper"), State Desync, Operational Instability, and Directive Sprawl—and counters them with Snapshot/Undo, Git session logs, and adversarial self-review directives (*vet*, *arg*).
Shape execution substrates & external APIs for bounded context (#04–#11, Jan–Jun 2026):
04_ai_chat_distil_01 enforces SavedModel↔LiteRT (int8/int16) --parity on closed-vocabulary speech.
05_lokarta locks UI output to a non-scrolling 100×30 character grid decoupled from JSON content packs.
08_apertiasm-en-es compiles full C++ Apertium to Emscripten WASM with a 10-phrase zero-mismatch TSV gate.
09_EuchreGame (euchre.livive.net, Apr 2026) foreshadows wasm-fb by six months: running a deterministic Euchre engine in-browser (Pyodide), exposing a God View vs. Masked Player 0–3 semantic JSON inspector alongside WebLLM Gemma, and generating gold JSONL trajectories for student distillation.
11_roblox-api-database (Jun 2026) pins a >4 MB engine API dump in Git while banning agents from reading the raw JSON directly—forcing queries through zero-dependency Python stdlib CLI tools (query_api.py, validate_api.py) to prevent both API hallucination and context-window blowout.
Act II — Recursive State Machines, Mythic Namespaces & Software Factories (Jul – Aug 2026 · Repos #12–#20)

In July and August 2026, Jarad pushed multi-agent software orchestration to its structural limit:

Philosophical & Mechanical Fulcrum (12_seekdepth.org & 13_sm3 / seekdepth.net, Jul 4–6):
seekdepth.org traces the shift from coding to curating, introduces the mode-1 (immersed role) vs. mode-2 (detached meta-awareness / Guanjia) distinction, and establishes the Moon-in-Water Policy + four lenses (Useful Falsity, Pragmatism, Aparigraha, Map ≠ Territory).
sm3 implements a SQLite SDLC state machine (BACKLOG → … → SHIP) gated at every step by deterministic filesystem VERIFY + git commit (with hard-reset rollback on failure), and solves recursive role collapse by forking a shared origin context into orthogonal archetypes (Swan/Saraswati spec, Fish/Matsya implementation, Tortoise/Kurma witness, Origin/Brahma human)—validated when an accidental write-only permission bug proved blind forks still converged through shared origin context.
Scientific Control Variables & Token Telemetry (#15–#19, Aug 18–29):
Holds Tic-Tac-Toe constant to benchmark pure static JS (16_vibe-tic-tac-toe: $0.15, 33 mins, 99.7% cache-read ratio in OpenCode + DeepSeek V4 Flash) vs. zero-browser curl/ASCII/FastAPI (15_fast-ttt).
Tracks multi-session token economics in 17_vibe-hindi-language-tutor ($0.28 across 4 DeepSeek V4 Flash sessions, proving agentic work is dominated by cache reads and tool verification rather than giant prompts).
The Industrialized 9-Stage Factory (20_open-code-workflows & 19_hebrew-language-tutor, Aug 29):
Codifies a 9-stage build, 10-stage enhancements, and 3-stage debug role pipeline (00-stage-manager.md), benchmarked head-to-head against a single-pass POC in hebrew-language-tutor/COMPARISON.md, and introduces the rule that simplifications must be documented, never silently hidden.
Act III — Peak Factory Velocity & "Look Ma, No Backend!" (Sep 2 – Sep 8, 2026 · Repos #21–#29)

Over a single week, open-code-workflows stamped out full-stack apps (22_company-hub with RBAC + agent@localhost API agents, 23_executive-assistant, 27_robot-motion-studio scoring 85/86 PASS without fudging the 1 failure). Then, between Sep 6 and Sep 8, hosting constraints on static GitHub Pages triggered a permanent architectural inversion—moving the entire backend inside the browser:

25_p2p-ttt (p2p-ttt.livive.net, Sep 7): Completes the Tic-Tac-Toe Trilogy with WebRTC RTCDataChannel (#z... deflate-compressed SDP links / QR codes) + a Web Worker running WASM SQLite (sql.js) backed by OPFS.
26_vid-factory, 28_threat-sweep, 29_lokarta-v2 (Sep 8): Retrofits FastAPI apps with 100% browser-native primary runtimes (Web Worker authority + sql.js OPFS + client-side kokoro-js WebGPU TTS in vid-factory) while preserving the FastAPI backend at zero diff for parity testing.
Act IV — The "Who Verifies the Verifier?" Watershed & Compiled Domain Expertise (Sep 9 – Oct 8, 2026 · Repos #30–#40)

Right after running 9- and 10-stage agent pipelines at peak scale on Sep 8, Jarad hit the wall documented in 31_cde: stochastic reviewer agents were passing plausible but subtly flawed artifacts (silent successes). Stacking stochastic verifiers on stochastic builders only moved uncertainty in a circle.

Within 11 days (Sep 9–20), both his AI architecture and his agent workflow pivoted sharply:

Empirical Concept Bottlenecks (30_qsbc, Sep 9): Uses locked-down cot agents (DeepSeek V4 Flash at temp=0.05, "*": deny + local Gemma 4) offline to extract 11,666 atomic thoughts across C3PA privacy policies, clustering them to 8,706 medoids and proving that 83.8% singleton ablation (1,408 shared concepts) preserves +9.10 pts over text-only LR (-0.72 pt cost)—while exp4 candidly exposes the Phase 3 runtime extraction wall (0.915 train → 0.098 test Recall@3).
Compiled Domain Expertise & YODAYAT.md (31_cde, Sep 11):
Formalizes the 5-Tier Taxonomy (CDE → EKC → QSBA → DIS → QSBC): use frontier LLMs offline as compilers, strip the continuous weights (Aparigraha), and ship a compact, integer-only Domain Instruction Set with exact attribution and loud out-of-domain syntax halts.
Replaces autonomous stage-chaining with YODAYAT.md ("You Only Do As You Are Told — Vibe Coding with a Seatbelt"): a 3-tier chain of command (User → Parent Lead → Isolated Sub-Agents) enforcing mandatory pre-mutation probing (BOOTSTRAP → READ → PROBE → REPORT → WAIT → EXECUTE → VERIFY).
Deterministic Corpus & Browser Parity Rigor (#32–#33, #37–#40):
32_c3pa-sentence-label-parser & 33_c3pa-explorer: Deterministic 3-tier span-to-sentence alignment (quarantining ambiguity) + dual-runtime FastAPI↔sql.js Web Worker explorer verified by dual SHA-256 hashes (builds.json).
37_tc-livive-org (tc.livive.net): Zero-black-box Training vs. Inference lab shipping a 1,939-byte trot.onnx model executed by a dependency-free JS protobuf parser (onnx.js) verified within 1e-7 of Rust.
39_rag-data-synthesizer → 40_rag-poc: Bounded Coordinator/Author/Reviewer agents anchored to fact-ledger.yaml generate 21 PDFs ingested into a 100% in-browser WebGPU RAG (564 KB Float32Array <2 ms dot-product scan + 5 hot-swappable WebLLMs + Vector Math Inspector).
Act V — Glass-Box Rust/WASM, Kinematics & Split-Compute (Oct 10 – Oct 28, 2026 · Repos #41–#68)

October 2026 is an extraordinary 19-day burst (28 repositories) where third-party browser wrappers (pygbag, Pyodide, onnxruntime-web) were systematically audited (52_wasm-livive-net, Oct 18) and replaced with from-scratch #![no_std] Rust/WASM, orthogonal multi-lens projections, and offline-bake / static-edge pipelines:

Bare-Metal #![no_std] State Machines for RL & Search:
46_mines-livive-net (9 lockstep ONNX RL checkpoints) → 48_mines-sm (mines-sm.livive.net, Oct 16): pure #![no_std] u64-bitboard Minesweeper with SplitMix64, [f32; 64] tensor/mask ABI, and exhaustive 1- & 2-bomb verification collapsed via Burnside's Lemma to 278 canonical geometries.
62_cc-livive-net (cc.livive.net, Oct 24): scales #![no_std] Rust to the 
4.32
×
10
19
4.32×10
19
-state 3×3×3 cube—eliminating any JS mirror, shipping Thistlethwaite (0.118 ms median) & Kociemba solvers in WASM, recording spec bug fixes inline (Amendment D011), and proving bit-reproducible WASM builds across /work and /alt Docker paths.
66_gm-livive-net (gm.livive.net, Oct 27): 3D geode-claim Minesweeper in Godot 4.7.2 WebGL over a 488-voxel cube shell with dual manifold neighbor graphs, 7 headless suites, and a 15-invariant AGENTS.md.
Glass-Box From-Scratch ML & Orthogonal Lenses:
54_trot-livive-net (trot.livive.net, Oct 19): pure Rust MLP trainer (no ndarray, no burn, no autodiff) with a ~200-line hand-rolled protobuf .onnx encoder (onnx.rs).
55_ocr-livive-net (ocr.livive.net, Oct 20): Centroid, k-NN, Perceptron, and 784→32→10 backprop MLP written from scratch in Rust/WASM training live on 10k MNIST digits in a Web Worker.
56_fourcast-livive-net (fourcast.livive.net, Oct 20) & 51_yds-livive-net (yds.livive.net, Oct 18): project one underlying input/conversation state across multiple simultaneous paradigms/channels (HOG+SVM vs. CNN vs. ResNet vs. DINOv2/CLIP in fourcast; Hint/Dialogue/Gloss + Supertonic 3 speaker-preserving TTS in yds).
The CDE Hourglass Applied to Human Kinematics (#58, #59, #64, #65, Oct 22–25):
64_lexd-sl-src & 65_lexd-livive-net notarize ASL-LEX 2.0 videos into SHA-signed 480²/240² dyadic WebP stills in an ACID SQLite witness (lexd.db) with Frame 0 coronal lock.
58_rigd-livive-net solves 100 ASL signs offline via bidirectional Hermite RL rollout (
Δ
≤
12
∘
/
frame
Δ≤12
∘
/frame) across 4 simultaneous 2D camera views.
59_ckpe-livive-net (ckpe.livive.net) ships 109 compiled DIS pose sequences into a 0-dep Canvas SPA—complete with a cross-repo CDE Hourglass synthesis and a self-retracting Appendix mathematically retracting front-view 3D depth claims.
Split-Compute Audio & Anti-"Vanity Machine" Governance:
53_chtbx-livive-net (Jarad's cloned voice for www.livive.net headers), 67_dgen-livive-net (1,404 Kokoro .weba clips across 8 languages baked in 4 Docker GHA shards), and 68_rasp-livive-net (Rust→WASM AudioWorklet formant-preserving phase vocoder) combine inside 61_pp-livive-net (Play Park) for zero-network NPC voice synthesis.
57_snap-cite-livive-net (sc.livive.net): Touchstone citation engine for Luau/Roblox (3 Green / 2 Yellow / 1 Red mined agent leans, zero LLM meta-validators) + 63_mo-lab-livive-net (6-wave MLOps lifecycle reference separating data, concept, and performance drift) + 47_snow-compliance-demo & 50_snow-cuad (CUAD governance over 510 SEC contracts).
Act VI — Entangled Hypervisors (WEFT & LOOM) & Frontier Rosetta Stones (Oct 29 – Nov 30, 2026 · Repos #69–#80)

Everything built in Acts I–V converges directly into the final month:

69_wasm-fb-livive-net (wasm-fb.livive.net, Oct 29 – Nov 30) & 70_app-livive-net (WEFT & LOOM, Nov 2):
Born Oct 29 as a C11/Emscripten framebuffer PoC for NetSurf (17.8 MiB), inverted within 48 hours into a ~157–600 KiB #![no_std] Rust/WASM bare-metal appliance (WEFT) orchestrated by a multi-instance browser hypervisor, immutable build registry (v0.2.0 → v0.3.3), Checkers/Chess/Minesweeper + Minimax, SQLite/SSE Match Broker, Multi-Res Matrix, and AutoPilot causal trajectory engine (LOOM)—mounting earlier sibling repos (mines-sm, mines, gm, chk, chs) right inside its Files app!
Bare-Metal Transformers & November Frontier Benchmarks (#71–#80, Nov 2 – Nov 30):
78_tiny-rs-livive-net (tiny.livive.net, Nov 25): ports TINY 2.1—a 367K-parameter, 380 KB INT8 (TINY.BIN) DOS floppy-disk Q&A transformer ("Written by Fable 5.2 and trained by Opus 5.5")—to Rust + WASM in the browser.
Rapid single-day zero-build apps benchmarking late-2026 frontier models and family gameplay: 71_chs-livive-net (Chess + WebGPU LLM banter), 73_gemini-chess (Gemini AI Studio), 74_cupcake-livive-net (6-theme offline 2048), 79_vt-livive-net (Vacuum Town built with GPT-6.1-Sol + node --test), 72_kor-livive-net, 75_pri-livive-net, 76_rj-livive-net, 77_kpi-livive-net, and 80_wwyd-livive-net (shipped today, Nov 30).
4. Four Unmistakable Architectural Signatures Across the Corpus
"Rosetta Stone" Control Variables: Jarad repeatedly holds a well-known domain constant so the architecture is the only moving variable:
Tic-Tac-Toe: $0.15 static JS (vibe-tic-tac-toe) → pure curl/ASCII/FastAPI (fast-ttt) → serverless WebRTC + sql.js OPFS (p2p-ttt) → in-world park tiles (pp-livive-net).
Minesweeper: 9-checkpoint ONNX RL arcade (mines-livive-net) → #![no_std] bitboard + Burnside's Lemma (mines-sm) → 3D 488-voxel cube manifold (gm-livive-net) → 2P turn-based Wasm mailbox (wasm-fb).
Checkers & Chess: WebGPU LLM banter + Godot 3D (chk / chs) → Gemini AI Studio (gemini-chess) → #![no_std] Rust Minimax + AutoPilot multi-head cockpit (wasm-fb).
Split-Compute Static Sovereignty: Heavy, stochastic, or GPU-bound work (qsbc probing, dgen 1,404-clip Kokoro synthesis, lexd/rigd ASL RL solving, aom sprite atlas packing) is quarantined offline or in CI, emitting hash-pinned static artifacts (.wasm, .onnx, .weba, sql.js snapshots) to zero-server GitHub Pages with graceful local fallbacks (Mode: Local).
Evolution of Agentic Governance (Constitutions → Pipelines → Seatbelts → Grounding Maps): gemini_bootstrap.md (Oct '25) → sm3 SQLite + Swan/Fish/Tortoise (Jul '26) → open-code-workflows 9-stage assembly line (Aug '26) → cde/YODAYAT.md pre-mutation probing seatbelt (Sep '26) → snap-cite zero-LLM-adjudicator Touchstones (Oct '26) → gm & wasm-fb AGENTS.md orientation maps (Oct–Nov '26).
Radical Epistemic Honesty ("No Vanity Machines"): Across all 80 repos, unachieved targets, minor test failures (85/86), Phase 3 extraction collapses (0.098 Recall@3), and geometric overreaches (ckpe Appendix) are left visibly documented as scars rather than papered over.
5. Complete 80-Repository Chronological Index
#	Created	Repository	Live Domain / Pages	Stack	One-Line Role in Corpus
01	2024-09-11	dwarf	(Fork)	Go / gRPC	Pre-agentic O(1) Redis/gRPC URL shortener baseline.
02	2025-09-29	nexttext	github.io/nexttext	Python / Pyodide	Deterministic regex/lexicon text debiasing with flag_only human gate.
03	2025-10-05	gemini_bootstrap	—	Markdown DSL	Persistent CLI agent constitution (*vet*, *arg*, Snapshot/Undo).
04	2026-01-11	ai_chat_distil_01	—	Python / LiteRT	Closed-vocabulary int8/int16 waveform synthesis w/ TFLite parity check.
05	2026-01-26	lokarta	—	Python CLI	Deterministic 100×30 ASCII RPG grid decoupled from JSON content packs.
06	2026-01-29	jpeckenpaugh.github.io	jpeckenpaugh.github.io	Python	Clean OO skeleton restart (GameSession / Renderer separation) of lokarta.
07	2026-02-08	python_classes	—	Python	7-step OOP teaching curriculum modeling domain preconditions & invariants.
08	2026-03-02	apertiasm-en-es	—	C++ / Emscripten	Full no-shim WASM port of Apertium eng-spa MT w/ zero-mismatch TSV gate.
09	2026-04-17	EuchreGame	euchre.livive.net	Pyodide / WebLLM	Browser Euchre w/ God-View vs. Masked Player 0–3 JSON & gold distillation.
10	2026-06-11	game-pending	gp.livive.net	ES6 / Canvas 2D	Zero-build modular platformer built for AI extension + Playwright showcase.
11	2026-06-24	roblox-api-database	—	Python stdlib	Version-pinned >4MB Roblox API truth behind context-safe CLI query/lint tools.
12	2026-07-05	seekdepth.org	seekdepth.org	Markdown	Treatise from LLM/MoE mechanics to mode-2 (Guanjia) & Moon-in-Water.
13	2026-07-06	sm3	seekdepth.net	Python / SQLite	VERIFY→COMMIT SDLC state machine + forked Swan / Fish / Tortoise roles.
14	2026-08-15	docker-sql-lessons	—	Python / Docker	Self-contained SQLite daemon & FastAPI CRUD training labs.
15	2026-08-18	fast-ttt	—	FastAPI / SQLite	Tic-Tac-Toe Trilogy Act II: pure curl + ASCII HTTP (zero HTML/JS/JSON).
16	2026-08-18	vibe-tic-tac-toe	v-ttt.livive.net	Vanilla JS	Tic-Tac-Toe Trilogy Act I: $0.15 / 33m DeepSeek V4 Flash control baseline.
17	2026-08-19	vibe-hindi-language-tutor	hindi.livive.net	Vanilla JS / TTS	35-lesson Hindi/Kannada tutor built across 4 DeepSeek sessions for $0.28.
18	2026-08-19	sd-langtutor.github.io	—	(Empty)	Same-day placeholder superseded by custom *.livive.net CNAME pattern.
19	2026-08-29	hebrew-language-tutor	Pages (deploy.yml)	FastAPI / JS	A/B benchmark comparing 9-stage role pipeline vs. single-pass static POC.
20	2026-08-29	open-code-workflows	—	Markdown	Reusable 9-stage build / 10-stage enhancements multi-agent factory.
21	2026-08-31	herons-fountain	fountain.livive.net	Vanilla JS / Canvas	Deterministic 2D polytropic trapped-air & orifice-flow physics simulation.
22	2026-09-02	company-hub	—	FastAPI / SQLAlchemy	Multi-sprint firm hub w/ RBAC, SSO, PDF export & agent@localhost API agents.
23	2026-09-02	executive-assistant	Pages (deploy.yml)	FastAPI / Jinja2	Productivity hub built via open-code-workflows (candid pre-Stage-8 snapshot).
24	2026-09-06	ch	Pages (pages.yml)	JS / FastAPI	Static GitHub Pages continuation fork of company-hub (Sep 6 pivot).
25	2026-09-07	p2p-ttt	p2p-ttt.livive.net	WebRTC / sql.js	Tic-Tac-Toe Trilogy Act III: serverless P2P DataChannel + WASM SQLite/OPFS.
26	2026-09-08	vid-factory	Pages (deploy.yml)	sql.js / Kokoro	Video script & WebGPU TTS factory migrated to 100% browser WASM SQLite+OPFS.
27	2026-09-08	robot-motion-studio	Pages (deploy.yml)	FastAPI / Canvas 2D	Multi-robot Arduino PWM timeline & 2D servo simulator (85/86 PASS audited).
28	2026-09-08	threat-sweep	t-sweep.livive.net	Web Worker / IDB	Tactical cyber puzzle w/ dual offline Browser Worker & FastAPI+React editions.
29	2026-09-08	lokarta-v2	Pages (deploy.yml)	TypeScript / Vite	Headless 10 Hz TS dungeon crawler w/ dynamic LOS lighting & 28/28 test gate.
30	2026-09-09	qsbc	—	Python / Postgres	C3PA concept-bottleneck prototype (+9.8pt lift, 84% pruning, Exp 4 wall).
31	2026-09-11	cde	—	Python / Spec	Compiled Domain Expertise master spec (EKC/QSBA/DIS) + YODAYAT.md.
32	2026-09-18	c3pa-sentence-label-parser	—	Python / spaCy	Deterministic 3-tier HTML-to-sentence C3PA parser w/ ambiguity quarantine.
33	2026-09-20	c3pa-explorer	github.io/c3pa-explorer	FastAPI / sql.js	Dual-runtime C3PA explorer w/ SHA-256 builds.json & Python↔WASM parity tests.
34	2026-09-27	lokarta-v3	Pages (deploy.yml)	JS / Web Worker	Zero-dep 10 Hz Worker / 60 FPS Canvas 2D roguelike RPG (17 RPC handlers).
35	2026-10-04	tech-livive-net	tech.livive.net	JavaScript	Static livive.net tech showcase deployment.
36	2026-10-06	lokarta-v4	lk.livive.net (badge)	JS / Web Worker	Expanded Gothic Tower Ascent RPG (22 RPCs, party hot-swap, agents.md gates).
37	2026-10-07	tc-livive-org	tc.livive.net	HTML / 0-dep JS	Training vs. Inference lab w/ hand-rolled JS protobuf executor (trot.onnx).
38	2026-10-07	driver-hub-prototype	Pages (deploy.yml)	React 19 / Socket.io	Spanish rideshare prototype + opencode serve Nova agent w/ static fallback.
39	2026-10-08	rag-data-synthesizer	—	Python / WeasyPrint	Coordinator + Author/Reviewer pipeline over fact-ledger.yaml (21 PDFs).
40	2026-10-08	rag-poc	github.io/rag-poc	TS / WebGPU	100% client-side Browser RAG (Float32Array <2ms scan + 5 WebLLMs).
41	2026-10-10	aom	github.io/aom	Python 3.14 / pygbag	Age of Mycology browser build w/ CI sprite-atlas compression (143→63 MB).
42	2026-10-10	chk-livive-net	chk.livive.net	JS / WebLLM / Godot	Checkers vs. Minimax or 6 WebGPU LLM personas + Prompt Inspector + Godot 3D.
43	2026-10-13	rl-livive-net	lunar.livive.net	Pyodide / ONNX Web	LunarLander Policy Lab running 9 SB3 PPO policies w/ human Co-Piloting.
44	2026-10-15	oblique-livive-net	oblique.livive.net	HTML / Canvas 2D	Ultima VI / Tibia 2.5D orthogonal square-grid engine + Meshy/OpenCode Studio.
45	2026-10-15	sprites-livive-net	sprites.livive.net	Three.js / GLB	Browser 3D-to-2D turntable & sprite-sheet generator for oblique.livive.net.
46	2026-10-15	mines-livive-net	mines.livive.net	JS / ONNX Web	Retro Minesweeper RL cabinet racing 9 ONNX checkpoints in lockstep.
47	2026-10-15	snow-compliance-demo	compliance.livive.net	Python / SQLite	CUAD Snowflake RBAC/masking simulator + face-login & bounded support agent.
48	2026-10-16	mines-sm	mines-sm.livive.net	#![no_std] Rust	Pure u64-bitboard Minesweeper SM w/ [f32; 64] ABI & Burnside's Lemma suite.
49	2026-10-17	www-livive-net	www.livive.net	Static HTML	Generated public portfolio hub emitted by private backend-livive-net.
50	2026-10-18	snow-cuad	snow-cuad.livive.net	Snowflake / Streamlit	Lawyer-facing M&A PoC over 510 SEC contracts w/ 3-layer least-privilege RBAC.
51	2026-10-18	yds-livive-net	yds.livive.net	TS / Preact / ONNX	Listen-first language reader (Hint/Dialogue/Gloss + Supertonic 3 + OPUS-MT).
52	2026-10-18	wasm-livive-net	wasm.livive.net	HTML / ESM	Portfolio-wide WASM meta-audit & architectural guide across 8 prior repos.
53	2026-10-18	chtbx-livive-net	chtbx.livive.net	Python / Chatterbox	Zero-shot voice cloning of Jarad's voice (-25 dBFS active-RMS) for hub audio.
54	2026-10-19	trot-livive-net	trot.livive.net	Pure Rust → WASM	From-scratch MLP trainer + 200-line hand-rolled protobuf .onnx encoder.
55	2026-10-20	ocr-livive-net	ocr.livive.net	Pure Rust → WASM	From-scratch Centroid, k-NN, Perceptron & MLP training live on 10k MNIST.
56	2026-10-20	fourcast-livive-net	fourcast.livive.net	JS / ONNX	Side-by-side comparison of 4 CV generations (HOG+SVM, CNN, ResNet, DINOv2).
57	2026-10-21	snap-cite-livive-net	sc.livive.net	Python 3.13 CLI	Luau API citation & Touchstone engine (3G/2Y/1R mined leans, zero LLM judge).
58	2026-10-22	rigd-livive-net	rigd.livive.net	JS / Python RL	16-DOF 4-camera upper-body rig + bidirectional Hermite ASL solver (
≤
12
∘
≤12
∘
/f).
59	2026-10-23	ckpe-livive-net	ckpe.livive.net	Vanilla ESM / Canvas	Inspector over 109 compiled ASL DIS sequences + CDE Hourglass & retraction.
60	2026-10-23	jpeckenpaugh	(Profile README)	Markdown	100-char profile README delegating bio to single live AI-Atlas badge.
61	2026-10-23	pp-livive-net	pp.livive.net	JS / RASP WASM	Offline voxel Play Park w/ Python-baked pets, park Checkers/TTT & RASP voices.
62	2026-10-24	cc-livive-net	cc.livive.net	#![no_std] Rust	3×3×3 Colour Cube RL/solver core (Thistlethwaite/Kociemba + Docker WASM repro).
63	2026-10-24	mo-lab-livive-net	mo-lab.livive.net	Python / MLflow / PG	6-wave self-hosted MLOps reference (advisory-locked promote, 3 drift verdicts).
64	2026-10-25	lexd-sl-src	lexd-sl-src.livive.net	Colab / FFmpeg	Auditable ASL-LEX ingestion notebook (Frame 0 coronal lock, 480²/240² cuts).
65	2026-10-25	lexd-livive-net	lexd.livive.net	SQLite / WebP	Federated sign-language provenance engine notarized by ACID lexd.db witness.
66	2026-10-27	gm-livive-net	gm.livive.net	Godot 4.7.2 WebGL	3D geode-claim Minesweeper on 488-voxel cube shell w/ 15-invariant AGENTS.md.
67	2026-10-27	dgen-livive-net	dg-pp.livive.net	Docker / Kokoro v1.0	CI-baked matrix of 54 voices × 26 phrases (1,404 .weba clips, 8 languages).
68	2026-10-28	rasp-livive-net	rasp.livive.net	Rust → AudioWorklet	Client-side WASM Opus decoder + formant-preserving phase vocoder & Robotize.
69	2026-10-29	wasm-fb-livive-net	wasm-fb.livive.net	C99 + #![no_std] Rust	Bare-metal framebuffer hypervisor (v0.3.3), Registry, 2P Broker & AutoPilot.
70	2026-11-02	app-livive-net	app.livive.net	Spec / Workflow	WEFT & LOOM architectural seed naming the guest/host hypervisor duality.
71	2026-11-02	chs-livive-net	chs.livive.net	JS / WebLLM	Classic Chess & WebGPU AI banter arena w/ .context.xml mount for wasm-fb.
72	2026-11-06	kor-livive-net	kor.livive.net	JavaScript	Client-side Korean Language Buddy static web tutor.
73	2026-11-10	gemini-chess	Pages subpath	JavaScript + Audio	Gemini AI Studio starter Chess benchmark build with full SFX/audio.
74	2026-11-11	cupcake-livive-net	Pages (site.yml)	HTML / CSS / JS	Offline 2048 Cupcakes (kcal scoring) w/ 6 illustrated & photorealistic themes.
75	2026-11-16	pri-livive-net	pri.livive.net	JavaScript	Princess Play Time static browser kids/family game.
76	2026-11-18	rj-livive-net	rj.livive.net	Single-file HTML	Compact 12 KB roof-jump browser arcade platformer.
77	2026-11-25	kpi-livive-net	kpi.livive.net	JavaScript	Compact 12 KB static KPI utility app.
78	2026-11-25	tiny-rs-livive-net	tiny.livive.net	Fork: C → Rust/WASM	Port of TINY 2.1 (367K-param 380 KB DOS floppy transformer) to Rust/WASM.
79	2026-11-25	vt-livive-net	vt.livive.net	Canvas 2D / Node test	Vacuum Town 35 KB zero-build city-eating game built with GPT-6.1-Sol.
80	2026-11-30	wwyd-livive-net	wwyd.livive.net	JavaScript	Interactive "What Would You Do?" choice game.
