# NeuralMesh — Codex independent research and architecture handoff

**Mandate from the project owner: advise ChatGPT; do not implement.** This supersedes any earlier handoff granting Codex implementation authority. The owner wants an independent technical collaborator to help make NeuralMesh work, not another coding agent creating competing implementations or another sequence of development phases.

- Repository: https://github.com/SouthPaw302/NeuralMesh
- Branch: main
- Consolidated audit baseline: `16c2c847ab04790df1d386edc3b8593b39866e17`
- Production: https://neuralmesh-ten.vercel.app
- Owner: final scientific direction and approval.
- ChatGPT: primary implementation, integration, runner execution, and release responsibility.
- Codex: independent repository investigation, scientific criticism, architectural design review, and actionable engineering recommendations.

## Working agreement

Perform a deep read-only investigation. Use the repository, its Git history, public workflow logs, historical evidence, and relevant external scientific literature and open-source implementations. Do not edit tracked files, create branches, commit, push, open PRs, dispatch Actions workflows, deploy, install software into the project, or modify any private memory or credentials. Read-only inspection and non-mutating analysis are permitted. If a decisive experiment is needed, specify it for ChatGPT to implement and execute rather than executing changes yourself. Return the advisory report to the owner in your Codex conversation for transfer to ChatGPT. No code changes or repository writes are required from Codex, including writing the report to GitHub. Do not present a proposed result as measured.

Treat the previous architectural assessment as a hypothesis. Challenge ChatGPT's assumptions, including those in this handoff. The owner is tired of looping over the same improvements. Use the available reasoning budget on substantive analysis, not administrative plans. No new roadmap, no generic best-practice list, no arbitrary new architecture mandate.

## Original scientific objective

NeuralMesh is an experimental distributed computational brain: independently operating specialized computational nodes, sparse adaptive connections, meaningful intermediate-state exchange, persistent memory, learning from experience, dynamic pathways, and collective capabilities exceeding individual components. It should operate on CPU-compatible open-weight models, algorithms and distributed resources, with a natural-language interface. The target is not merely multiple LLMs answering a question followed by a central LLM choosing an answer.

GitHub Actions provides up to twenty parallel hosted runners subject to actual account capacity. These are ephemeral machines, not permanently active neurons with a shared low-latency memory bus. Vercel hosts the interface. Google Drive stores the private Second Brain. Existing code is predominantly Python and JavaScript; pinned ONNX and GGUF weights, MiniLM embeddings (384 dimensions), numerical models, and browser capabilities are available. Do not assume GPU infrastructure.

## Consolidated repository and the development loop

The consolidation commit incorporated all 54 previous non-main branch histories in its ancestry, preserved 374 existing files byte-for-byte, and added 69 recovered research files plus an archive README and manifest. The deployment succeeded. Archived workflows are inert, archived code is not imported by production, and original commit layouts may be required for reproduction. This was not a new cognition experiment.

Start with:
- `research_archive/README.md`
- `research_archive/MANIFEST.json`
- `README.md`
- `docs/OPTIMIZATION_ROADMAP.md`
- Git history and original branch commits referenced by the manifest.

At least four overlapping conversational-improvement cycles occurred: Nov 30 stages 21–24; Dec 1 optimization steps 1–9; Dec 1–3 six-layer runtime improvement; Dec 5 steps 6.1–6.3. Step 6.4 was discussed, but no implementation was completed. Do not restart it as another routine prompt/routing optimization cycle. The repository already has 52 root workflows at consolidation and extensive documentation. On November 21 `docs/ONE_EXPERIMENT_RESULT.md` explicitly identified a repeated corrective-gate loop and established a stopping rule for retuning on observed seeds. The subsequent process nevertheless created multiple overlapping optimization plans.

## Existing scientific evidence — preserve both gains and failures

### Numerical intelligence
- `docs/SPARSE20_LEARNING.md`, `docs/SPARSE20_RESULTS.md`, `docs/ONE_EXPERIMENT.md`, `docs/ONE_EXPERIMENT_RESULT.md`, `docs/phase-2.6-results.md`.
- Twenty independently trained numerical learners exchanged sparse messages and persisted weights. An ensemble beat the strongest single participant on synthetic motion prediction, but the peer-distilled ensemble had 0.4752% higher MSE than its independent-learning ensemble control on three held-out seeds. Additional supervised updates also regressed aggregate error. Durable checkpoint restoration succeeded; scientific promotion did not.
- Phase 2.6 demonstrated aggregate cross-domain synthetic motion transfer on nine held-out seed-level comparisons, while familiar linear motion regressed about 5.5%. A stricter retention gate failed. Do not conflate aggregate transfer with preserved skills.
- Inspect original archived cooperative sufficient-statistics, multiview, specialist-learning, real-data, temporal-observability, and competence-tree/retention experiments. Verify their actual results, status and reusable code from primary evidence rather than assuming that archive means failure or success.

### Structured cooperative computation (Stage 13)
- `docs/STAGE13_DISTRIBUTED_REASONING.md`, `embedded/distributed-reasoning.mjs`, `embedded/evidence/stage13/`.
- https://github.com/SouthPaw302/NeuralMesh/actions/runs/46257910643
- Translation -> extractive QA -> parallel mathematical and programmatic calculation -> deterministic verification. Each specialist performed a complementary operation, consuming actual upstream intermediate results.
- Five public Spanish inventory problems: 5/5 collective vs 4/5 isolated math model; 15/15 quantities correctly extracted; 30 collective calls vs five isolated calls. Twenty worker jobs across three waves, measured peaks 5/5/10.
- The task DAG was predeclared and the verifier knew the domain-specific arithmetic operations. This is promising evidence of complementary computation, not general autonomous graph discovery, cost-matched superiority, or general intelligence.

### Adaptive routing and controlled improvement
- Stage 14, `docs/STAGE14_ADAPTIVE_CONNECTIONS.md`, `embedded/adaptive-connections.mjs`, `embedded/evidence/stage14/`: adaptive path 9/10 vs always-direct 5/10 and always-translated 7/10. Lightweight Beta posterior policy over two paths and caller-supplied language metadata, not model-weight training.
- Stage 16, `docs/STAGE16_CONTINUOUS_LEARNING.md`, `embedded/continuous-learning.mjs`, `embedded/evidence/stage16/`: supervised MiniLM prototype updates; frozen pretrained model weights. Do not equate router learning with cognitive learning.
- Stage 17, `docs/STAGE17_RESOURCE_ALLOCATION.md`, `embedded/resource-allocation.mjs`: grouped same-role tasks to share model loads; resource proxies are not measured latency improvements.
- Stage 19, `docs/STAGE19_CONTROLLED_IMPROVEMENT.md`, `embedded/controlled-improvement.mjs`: 41.27% less held-out QA input text, unchanged accuracy. Bounded policy selection, not autonomous code modification.

## Current production architecture and suspected contradiction

Inspect:
- `embedded/mesh-chat-runtime.mjs`
- `embedded/mesh-chat-cortex.mjs`
- `embedded/cortex-executive.py`
- `embedded/mesh-chat-decomposition.mjs`
- `embedded/mesh-chat-contract.mjs`
- `embedded/mesh-chat-signals.mjs`
- `embedded/mesh-chat-bus.mjs`
- `embedded/mesh-chat-synthesis.mjs`
- `embedded/mesh-chat-plasticity.mjs`
- `embedded/cloud-chat.mjs`, `embedded/cloud-executive.mjs`
- `.github/workflows/stage21-chat.yml`
- `docs/CORTEX_EXECUTIVE.md`, `docs/COGNITIVE_QUALITY.md`.

Cortex is the executive layer; current generation uses pinned Qwen3.5-4B GGUF. Existing specialist families are largely frozen models. MiniLM supplies shared semantic vectors. Current 0/8/20 routing, task profiles, group-specific instructions, worker contributions, sparse signaling, reviewers, and final Cortex synthesis are operational. This is not simply a star network: actual peer reactivation and bounded graph calculations exist, but examine whether they exchange useful computational information and cause measurable output improvements.

Previous audit identified:
- Semantic similarity and agreement do not establish correctness, and complementary conclusions can be dissimilar.
- Task assignments often remain variations of the same question despite different instructions.
- `cortexRouting` generally skips assistance without checkable sources, even when baseline quality fails.
- `hasSupportedObservation` and `supportedRevision` restrict useful assistance: additions must match normalized source statements, with original accepted claims preserved. This favors extractive additions over novel inference or correcting wrong baseline claims. Exact-reference/synthetic special cases exist; read the implementation rather than generalizing beyond it.
- Token truncation, narrow quality checks and history-insensitive relevance can reject useful answers.
- Existing learned synaptic feedback is narrow, and lack of validated discriminating episodes can leave weights neutral.
- More workers mean more model loads, artifact transfers, scheduling delays, and text synthesis, not necessarily more reasoning.

Verify these observations. Do not simply disable factual safeguards. Determine how a system could validate an inference through its derivation rather than requiring that its conclusion already exist verbatim in evidence.

## Most recent matched comparison (6.3)

https://github.com/SouthPaw302/NeuralMesh/actions/runs/47487117668

Benchmark source is preserved from `validate/6-3-collective` at `f0d00b88c0cceff66112c9a0aa8f081671afe582` and in the consolidated archive. The real runtime received the same public question, context, history, pinned weights and isolated memory state for the baseline and final result. Production routing was unchanged; no private Drive data or journal writes. The six authored fixtures are a small diagnostic screen, not a general benchmark.

| Case | Cortex elapsed | Final elapsed | Outcome |
|---|---:|---:|---|
| Courier routing | 47.2 s | 214.1 s | Both correct; unchanged |
| Relay stations | 49.6 s | 284.0 s | Both correct; unchanged |
| Conflicting authorization | 40.7 s | 208.3 s | Both correct; unchanged |
| Sensor diagnosis | 62.3 s | 283.0 s | Both rejected; truncation |
| Origin of life | 38.4 s | 38.4 s | Relevant baseline; mesh bypassed |
| Contextual follow-up | 33.5 s | 33.5 s | Correct core explanation rejected for low topical relevance; mesh bypassed |

Zero collective wins, four successful ties, two failed ties under the frozen screening checks. The origin answer met the screen but overstated scientific agreement about hydrothermal vents/volcanic activity. The follow-up concerned angular size and was substantially correct, although the perception explanation is simplified. Sensor diagnosis correctly identified probe Q's consistent +4°C offset but both Cortex answers truncated and the final failed. Three successful assisted cases returned the independent answer. Authorization review agreement was about .082 and minimum relevance .117; other cases could reach quorum without adding supported observations. Runtime elapsed times are not full browser-to-browser latency. This is evidence against the current mechanism on these tasks, not proof that collective intelligence is impossible.

Earlier Cortex model comparison: run 46594408896, Qwen3.5-4B 8/8 direct and 8/8 with peer notes by lexical checks; not a full mesh or general accuracy benchmark. Previous release experiment run 47042441379 improved selected latency/cost proxies, not collective superiority; rubric corrections were made after outputs were observed, not a fresh independent test.

## Memory and knowledge requirements

Persistent Second Brain lives on private Google Drive. Earlier Stage 23 ingestion deliberately included development docs, model locks and engineering evidence. Ordinary queries then retrieved irrelevant project material (e.g., origin-of-life question answered from NeuralMesh engineering notes). PR #44 implemented logical retrieval scope isolation, strict semantic relevance and archive-history exclusion; 43 JS and 87 Python tests passed:
https://github.com/SouthPaw302/NeuralMesh/actions/runs/47486187373

Read `docs/MEMORY_BOUNDARY_6_2.md`, `embedded/memory-boundary.mjs`, `embedded/brain-lookup.mjs`, `neural_mesh/second_brain/private_query.py`. This is logical classification, not a physically separate DB or proof that every legacy record is correctly classified. Fresh origin-of-life benchmark excluded the private DB, so do not claim it verified all live retrieval. Preserve separate scopes: working computation, conversation history, experiential/personal memory, learned state, factual knowledge, identity, and development records. No private DB access for Codex. Never recommend exposing credentials or private data in public artifacts. No deletion of historical research or new encryption without owner approval.

Independent encyclopedia-like knowledge and controlled web research remain requested. Prefer local/runner-executable, license-compatible datasets, source provenance/revisions, persistent storage, and evidence-aware retrieval. No Wikipedia, Wikidata or their derived datasets/archives. Do not add hosted external inference or knowledge APIs where locally executable open-source options exist. BrightKB was discussed, not integrated; independently verify provenance, licensing and suitability. Stage 18's fixed read-only tool gateway is not general web access. Knowledge acquisition should support cognition, not become a distraction from it.

## Independent architectural investigation

Investigate the strongest alternatives before choosing any approach. Relevant directions may include distributed constraint solving, factor graphs, message passing, belief propagation, blackboard systems, predictive processing, recurrent sparse networks, compositional reasoning, typed intermediate states, neuro-symbolic methods, vector-symbolic/hyperdimensional computation, distributed optimization, sufficient-statistics exchange, specialist mixtures, executable programs and nonperiodic architectures if technically justified. These are candidates, not a feature checklist. Cite actual scientific papers, project sources, licenses and limitations. Distinguish established methods from analogies to biological brains.

One hypothesis to scrutinize is a shared typed computational state of observations, entities, variables, constraints, hypotheses, dependencies, intermediate results, conflicting evidence, uncertainty, executable transformations and verification results. Specialists would perform complementary state transformations that enable, invalidate or refine downstream operations. Bounded recurrent cycles could stop on resolution, resource limits or insufficient information. Cortex would communicate the computed result and coordinate tasks instead of being the sole source of conclusions. Assess whether this is more defensible than alternatives, whether it creates another centralized bottleneck, and whether an existing archived mechanism is a better starting point.

The owner does not want to permanently reduce NeuralMesh to a single-model chatbot, nor maximize runner count for appearances. Treat twenty as capacity. Consider a hybrid where fast recurrent operations run within a runner and only genuinely expensive independent jobs cross runner boundaries. Distinguish semantic representation from actual computational state, learning from mere retrieval, and complementarity from redundant sampling.

## What ChatGPT needs from Codex

Return a critical, evidence-based advisory report, not implementation. Prefer one strongest recommendation with concrete rationale and a clear rejection criterion. Identify whether the objective should be narrowed, redesigned, or pursued with existing assets. For each major finding cite paths, lines where possible, original commits, workflow run IDs and actual outputs. Correct any errors in this handoff.

Give ChatGPT actionable guidance:
1. A precise causal explanation of the recurring failure and whether our historical development choices contributed to it.
2. A comparative assessment of the most promising existing research and viable alternative mechanisms. Identify which assets/functions to reuse, which to retain only for research, which interfaces are flawed, and why.
3. A minimal concrete design: state representation, operation contracts, dependencies, information flow, failure recovery, resource budget and stopping rule. Explain how this differs materially from what is already implemented. If you reject the shared-state hypothesis, describe a stronger alternative.
4. Specific implementation pointers for ChatGPT: file paths, existing functions, suggested changes, compatible dependencies, algorithms or pseudocode as text, and integration boundaries. Do not write or modify source files yourself.
5. A decisive experiment that could falsify the proposed benefit. Specify fresh untouched cases, gold or independent verification, fair input access, strongest individual control, independent ensemble/no-message ablation, current production mesh, and proposed architecture. Include compute-matched or call-budget-matched comparison where practical. Measure accuracy, completeness, contribution causality, communication benefit, resource cost, end-to-end time, robustness and retention. Avoid cherry-picking or retuning on exposed holdouts. Distinguish deterministic tool superiority from collective superiority and additional compute from cooperation.
6. A reasoned stop/go recommendation with the minimum evidence ChatGPT needs before changing production. State uncertainty and missing evidence. Do not recommend promotion on green CI or lexical gates alone.

No additional development phases. No micro-pushes. No new models merely to compensate for flawed architecture. Do not invent results, capabilities, source references or experimental evidence. No claim of autonomous learning without measured learning. Preserve reproducibility and accepted checkpoints.

If the best advice is to retain the working interface and abandon a particular approach, say so. If existing code already supports the best proposed mechanism, show exactly where it is and how ChatGPT should use it rather than proposing a duplicate.

The fundamental research question remains: **Can independently specialized computational systems, through meaningful interaction and adaptive shared representations, produce intelligence that exceeds their individual capabilities?**

Deliver your independent findings to the owner, who will bring them back to ChatGPT for implementation and validation. Stop at the advisory deliverable. Do not code.
