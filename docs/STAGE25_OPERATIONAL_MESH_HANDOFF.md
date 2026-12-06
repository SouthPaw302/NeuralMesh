# Stage 25 — Operational Mesh implementation handoff

**Date:** 2026-12-06  
**Status:** Proposed; architecture reviewed, implementation not authorized by this document alone.  
**Reviewed baseline:** `f2e750ab23e143ec0fbc7c33f69b132e57f0827a` (main).  
**Repository:** SouthPaw302/NeuralMesh.

## Objective

Connect the existing distributed mechanisms to ordinary conversational execution. NeuralMesh should coordinate computational contributions before Cortex synthesizes the final answer where useful. Preserve the working cabin, current Vercel domain, GitHub-hosted execution, locked model families, authenticated bridge, Second Brain, and serialized Drive writer. Do not introduce a second orchestration framework, database, paid service, local-device deployment, autonomous internet research, or another GUI redesign. Avoid micro pushes; validate a candidate before a consolidated production release.

This is a handoff for independent technical review and subsequent implementation planning. A reviewer should identify incompatible assumptions, missing evidence and minimal integration changes; do not treat this document as permission to implement or deploy code.

## Existing evidence and limitations

- Stage 24 closeout: [release](STAGE24_GITHUB_RELEASE.md), [permanent partition proof](../research_archive/stage24/STEP7_ACCEPTANCE.json), [runner validation](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47622309096). All 12 pilot jobs passed at tested revision `f118344886fd5e26e64b6d1419ae237a8b03e834`. Two runner advertisements, two task attempts, one accepted result, expired lease rejected, duplicate completion idempotent.
- MiniLM split: original 22,972,370 bytes; prefix 11,930,083 bytes; suffix 11,057,995 bytes; zero shared initializer bytes. Portable ONNX reference execution produced identical baseline, discarded downstream and recovered outputs on the fixed synthetic fixture across Intel/AMD runners. Earlier native cross-host strict comparison failed (max absolute difference 0.13812524). Do not infer native equivalence, acceleration, continuous peer networking or partitioned Cortex generation.
- [Drive publication and restore](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47620731234) passed: 11 current linked wiki pages, 12 revisions and 12 embeddings; real scoped retrieval and historical lookup verified. The direct Cortex wiki answer failed the existing quote gate and delivered excerpt fallback. Do not equate retrieval success with generated-answer accuracy.
- Browser proof: [47620731121](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47620731121) passed. On eight public wiki questions, hybrid top-three recall 7/8 versus keyword 8/8. Keep both; no demonstrated semantic-ranking advantage on that corpus.
- Baseline deployment and distributed proof succeeded. [Main proof](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47622602116). The Stage 24 runner pilots are not yet the ordinary conversational execution path.

## Architecture rescan: actual connection points

Paths and line references refer to the reviewed baseline, not future revisions. Recheck the target head before implementation.

| Component | Existing code | Required connection |
|---|---|---|
| Intent routing | embedded/cloud-executive.mjs; embedded/mesh-chat-contract.mjs; embedded/mesh-chat-gate.mjs | Retain simple deterministic and explicit specialist routes. Distinguish analytical assistance from independently sourced factual verification. |
| Decomposition | embedded/mesh-chat-decomposition.mjs | Reuse existing five competence groups, task facets, scoped evidence and model assignments. |
| Planner | embedded/mesh-chat-runtime.mjs:50–92 | Extend encrypted plan with validated allocation and execution policy rather than replacing task decomposition or checkpoint loading. |
| Scheduler | embedded/resource-allocation.mjs | Reuse model-byte/work-unit budgets, grouping and defer semantics. Adapt conversational tasks without changing their instruction, role, context, evidence or generation budgets. |
| Discovery | embedded/stage24-runner.mjs | Reuse measured CPU/RAM/free-memory/disk capability advertisements. Hosted job measurements are ephemeral; distinguish advisory preflight measurements from actual execution-runner measurements. |
| Lease ownership | embedded/operational-runtime.mjs | Reuse bounded attempts, ownership token, expiry and idempotent acceptance semantics via a conversational receipt adapter. Do not call legacy work() for chat merely to obtain leases. |
| Execution | embedded/mesh-chat-runtime.mjs:93–119; .github/workflows/stage21-chat.yml | Execute allocated specialist batches with existing inference functions and encrypted packets. Recover failed or missing contributions before review. |
| Semantic communication | embedded/mesh-chat-bus.mjs; embedded/mesh-chat-signals.mjs | Preserve normalized 384-dimensional vectors, semantic peer selection, signed affinities, dependency validation and quorum. |
| Review and synthesis | embedded/mesh-chat-runtime.mjs:121–228; embedded/mesh-chat-cortex.mjs | Keep independent fallback, source citation gates and quality checks; allow bounded analytical contributions without claiming they independently establish external facts. |
| Partitioning | research_archive/stage24/partition.py; .github/workflows/stage24-runner-pilot.yml | Optional compatible MiniLM path; reuse tested pinned graph and portable backend. No default partitioning of small models or Cortex generation. |
| Retrieval | embedded/brain-lookup.mjs; embedded/memory-boundary.mjs; embedded/brain-maintenance.mjs; neural_mesh/second_brain/wiki.py; neural_mesh/second_brain/private_query.py | Retain general conversation scope; use explicitly authorized project/wiki lookup for NeuralMesh questions and preserve revision/citation provenance. |
| Learning | embedded/mesh-chat-plasticity.mjs; embedded/cloud-learning.mjs; embedded/experience-journal.mjs; .github/workflows/experience-consolidation.yml | Reuse opt-in/recordExperience boundaries, redaction, reviewed/evaluated learning and serialized private Drive writes. |
| API and cabin | cloud/api/mesh.mjs; cloud/public/studio.js; cloud/public/index.html | Reuse authenticated dispatch/polling, preview/final response, trace and activity monitor. Show real worker/job/retry and dependency telemetry, not simulated activity. |

### Primary bottlenecks

1. `meshTier()` currently selects zero, eight or twenty slots. `meshRequest()` enables the distributed chat workflow for eligible Auto requests. The planner already retrieves permitted records, loads accepted checkpoints and embeds task facets. The workflow then runs independent Cortex before workers: `mesh-workers` depends on both `mesh-plan` and `cortex-baseline`, with the latter's `assist` output controlling fanout.
2. `cortexRouting()` in embedded/mesh-chat-cortex.mjs:93–95 returns `{assist:false,reason:'no-checkable-evidence'}` for source-free ordinary requests. Synthesis independently enforces `canUseEvidence=synthetic||sources.length>0` (runtime line 176) and `chooseCortex()` requires supported revision before accepting assisted factual output. This is a real evidence gate, not a broken connector. Changing only the first gate will not activate useful source-free synthesis. Separate analytical cooperation from factual verification; do not remove factual support gates wholesale.
3. Planner emits one matrix slot per task (runtime line 78). Stage 17 scheduler is not currently imported there. Its normalizer and budgets use narrower input contracts than chat. An adapter must preserve the actual task payload and model-specific semantics; do not truncate inputs to make them fit. Plan verification must recompute allocation and enforce coverage/limits.
4. `getWorkers()` (runtime lines 111–119) opens every planned artifact, and the workflow review/synthesis dependencies can skip downstream jobs when a worker fails. Missing/corrupt/late worker artifacts require explicit terminal status, bounded retries and a finalized accepted-set manifest. Reviewers and synthesis must consume the same manifest and verify packet hashes/dependencies. Quorum must measure coverage against the original plan, not just surviving artifacts.
5. Legacy `Store` is transactional SQLite with its own task schema, receipt verification and experiential-memory mutation. Its `work()` recomputes training centroids and uses different generation limits. Preserve the lease contract, not those unrelated side effects. GitHub-hosted jobs cannot concurrently mutate a shared local SQLite file; use a serialized coordinator and authenticated/encrypted artifacts between jobs. Do not advertise a persistent shared queue or arbitrary live peer claiming.
6. Existing `conversationPurpose='general'` and `permittedConversationRecords()` intentionally exclude project/wiki and historical material from ordinary conversation. Preserve this by using explicit scoped authorization, not broadening the default filter. Reuse the wiki's current/historical revision distinction and excerpt fallback.
7. Current cabin polling exposes workflow status and final cognition/operations. Real job-level status and authenticated accepted-result metadata can extend these views; do not expose private prompts, raw model contributions, secrets or unscoped artifacts.

## Target execution path

Authenticated user request → intent and execution policy → existing decomposition + permitted Second Brain retrieval → measured capability/budget allocation → bounded specialist execution and retries → verified accepted packet set → existing semantic signals and peer review → Cortex synthesis or honest independent fallback → opt-in experience capture and existing consolidation.

Simple greetings, direct definitions, deterministic arithmetic, explicit specialist requests, memory mutations and explicit knowledge commands retain their established routes. Analytical cooperation is an eligible path, not mandatory fanout for every request. Independent Cortex may remain a comparison or fallback, but must not unconditionally prevent eligible analytical work. Model partitioning is an optional backend selected only when compatible and justified.

## Seven-step implementation plan

### 1. Connect execution policy
Reuse the executive and mesh contract. Define a bounded routing decision distinguishing direct/deterministic, analytical cooperative and evidence-backed requests. Preserve authorization, exact calculation, explicit specialist modes and serialized memory writes. Add matching tests for source-free analysis, supplied evidence, simple conversation, follow-ups and unsupported factual assertions. Keep evidence attribution and truthful origin labels.

**Acceptance:** analytical requests can enter a genuine cooperative path; simple routes still bypass unnecessary fanout; missing evidence is never misrepresented as verified factual support. Show the decision and actual executed path.

### 2. Connect resource allocation
Adapt the existing decomposed task descriptors to Stage 17 allocation and Stage 24 capability measurements. Reuse model locks and budgets. Group compatible tasks only when safe; preserve facet coverage, per-task instructions, evidence scope, token limits and model assignment. Validate actual runner resources before execution and report deferrals honestly. Include encoder and other required model overhead in the budget. Distinguish advertised capabilities from those of the actual ephemeral job.

**Acceptance:** deterministic plan recomputation, no duplicate or silently dropped tasks, enforced budgets and observed runner/model-load counts. Compare matched allocation with the existing one-slot-per-job baseline.

### 3. Connect task recovery
Adapt existing lease/receipt semantics to chat packets; keep request/run/commit/plan-hash/slot/role/model binding and authenticated encryption. Use a serialized coordinator for attempt issuance, admission and finalization. Handle missing, invalid, failed and late artifacts; cap attempts; reject stale/duplicate results and never accept two conflicting completions. Distinguish a recoverable failed task from an unverified generated contribution. Feed the same finalized accepted set to review and synthesis.

**Acceptance:** inject a real failed/missing worker, recover on another job, reject late receipt, prove exactly one accepted result per slot; test retry exhaustion and inadequate quorum. No private payloads in public logs or artifacts.

### 4. Connect partitioned inference
Reuse the passing Stage 24 portable MiniLM graph split, locked weights, activation hashes and original 1e-4 tolerance. Build an explicit compatible execution option, not an unconditional replacement for native inference. Check tokenization, pooling, normalization and the end-to-end embedding contract before using partitioned outputs for routing. Bind activations and results to the correct request/model revision. Keep native single-runner fallback; avoid moving private requests into the public synthetic pilot.

**Acceptance:** matched full-versus-partitioned embeddings, measured memory/latency including transfer and startup, and downstream recovery. Test more than the original fixed token fixture before admitting live use. Preserve previous native numerical failure evidence; do not claim speedup or partitioned Cortex support. If not beneficial or compatible, keep the option experimental and native default.

### 5. Connect knowledge and synthesis
Keep existing Second Brain categories, explicit wiki/project scope, immutable revision provenance, semantic packets, adaptive connections and review escalation. Permit source-free analytical reasoning with honest uncertainty and no invented citations; retain strict source support for factual claims and independent fallback. Reuse current/historical wiki commands and cite exact excerpts. Do not promote peer agreement into evidence of truth.

**Acceptance:** matched direct and cooperative answers on fixed analytical and document-grounded questions; check completeness, calculations, concrete examples, citations, contradictions and abstentions. Verify unrelated/private memory does not enter the wrong scope. Report both wins and losses; do not promise universal collective superiority.

### 6. Connect persistent learning and visualization
Reuse existing reflection contracts, experience journal, consolidation, accepted checkpoints and serialized Drive writes. Retain consent and redaction rules. Keep computational observations separate from approved factual knowledge. Extend the existing cabin activity and trace views with real job states, allocation, retry count, accepted contribution count, communication edges, selected synthesis origin and timing. Do not simulate a live network.

**Acceptance:** authorized, source-scoped persistence with restore/readback; no automatic fact or model-weight promotion from generated text; honest UI states for independent, assisted, partial, failed and recovered execution. Desktop/mobile and unchanged CSP tests pass.

### 7. Validate and release
Run a bounded matched baseline versus candidate evaluation on ordinary conversational requests, source-backed questions, exact arithmetic, follow-ups, explicit specialist/knowledge requests and worker-failure scenarios. Include security, artifact binding, private-memory boundaries, resource limits, total latency and response quality. Preserve existing Stage 24 evidence. Use GitHub runners and one coherent candidate/release; no local hardware dependency and no production micro pushes. Verify the deployed main revision and authenticated end-to-end chat where access permits.

**Acceptance:** report exact tested commits, workflow IDs, conditions, outputs and remaining failures. Require regression and security gates; report comparative quality honestly. Do not label a pilot as ordinary-chat integration until it is exercised through that path. Do not mark a failed or skipped test as passed.

## Reviewer deliverable

Review this proposal against the current repository before implementation. Return concrete file/function findings, incompatible contracts, smallest viable changes, any necessary ordering corrections and a bounded acceptance matrix. Identify what can be reused directly, what needs an adapter and what should remain experimental. Preserve user priorities: no duplicated research, no extra phases, no unnecessary new models or dependencies, and no unrequested code changes during advisory review.

## Decision boundary

The proposed seven-step sequence is an integration plan, not a report that Stage 25 is complete. The existing Stage 24 evidence remains valid only for its recorded fixtures and execution conditions. No work beyond the documentation handoff is implied by committing this file.
