# Reusable computational mechanisms — Step 2

Baseline: f90fbabae0ac5543f5587ef4f2dcc59bfe410fe9. See CODEX_ADVISORY_REPORT.md and COOPERATIVE_TRIAL_BASELINE.md. This is a component recovery, not a new scientific result.

## Recovered callable primitives
- `embedded/computation-primitives.mjs`: original Stage 9 hash/wrap/unwrap and Stage 13 integer arithmetic moved, not reimplemented. No model loads or memory DB dependency. Existing exports remain compatible. SHA-256 uses the existing order-sensitive JSON format; does not establish factual truth or authenticate a sender.
- `embedded/distributed-reasoning.mjs`: reuse execute/aggregate for the original narrow Spanish multiply/subtract task. Its internal inputs/dependencies/check functions are task-specific, not a generic DAG executor. Preserve the old experiment and derive the new state operations from its pattern, not by extending fixture assumptions. The exact evaluator is also a deterministic control.
- `embedded/computation-primitives.test.mjs`: replay persisted 20 packets and five results from Stage 13, exact digest compatibility, original evaluator, tampered and rehashed incorrect results, stale dependency rejection. Historical replay is not fresh inference or a holdout.

## Existing callable components — do not duplicate
- `embedded/expanded-specialists.mjs`: expandedLock, loadExpanded, inferExpanded, validateExpanded, expandedDigest. The model QA contract requires its answer to occur in the supplied context; it does not verify correct field binding. Use pinned roles and count calls. No new model.
- `embedded/fast-arithmetic.mjs`: exact single-operation BigInt arithmetic, fractions and decimal outputs; distinct from the Stage 13 multi-operation bounded integer parser. Keep both contracts; use the correct one rather than evaluating generated code.
- `embedded/cognitive-router.mjs`: loadModel, encode, unit; MiniLM similarity for retrieval/priority, not factual or derivation verification.
- `embedded/mesh-chat-decomposition.mjs`: requestFacets for possible field hints; profiles and generic natural-language roles do not define a checked dependency graph.
- `embedded/adaptive-reliability.mjs`: posteriorReliability for measured Bernoulli outcomes. Stage 14 selectPath/executeSelected are specific to language paths. No adaptive promotion until Step 8 and verified downstream labels.
- `embedded/resource-allocation.mjs`: schedule, normalizeResourceTask, makePlan, executeJob. Requires role-specific validated input, normalized vector and existing checkpoint. Its task batching is relevant to Step 7 only if actual measurement supports cross-runner execution.
- `cloud/lib/protocol.mjs`: existing authenticated request/result transport; reuse rather than invent encryption. `embedded/memory-boundary.mjs`: preserve retrieval scope. The new state is per request, not factual Second Brain ingestion.

## Archived mechanisms — retained as research rather than activated
Original Python source is in research__cooperative-real-data/neural_mesh/ and exact source commits are listed in MANIFEST.json. These are domain-specific models, not drop-in language reasoning operators:
- cooperative_stats.py: aligned feature map and Gram/cross-product terms (features, stats, fit, predict). Aggregate MSE gain 4.23%; bounce regression and concurrency gate failed. Reuse typed sufficient-statistic message semantics on compatible numerical tasks only.
- cooperative_multiview.py: mean_track, learn, inference-only control; 57.92% MSE reduction versus independent; linear regression.
- cooperative_specialists.py: vector, learn, predict and Cholesky solve; 70.14% gain versus independent; linear regression.
- cooperative_real_data.py: disjoint columns, logistic heads, joint aligned features; 96.88% vs 91.56% product fusion vs 51.01% strongest individual. Class-level loss regressions; central head and data access confound. Do not promote weights. Single process with full features is a necessary control.
- sparse20 and archived competence/temporal/retention experiments: preserve checkpoint lineage and red results. Do not reinstate rejected candidate or rerun exposed holdout.
- archived compositional-chat and cooperative-cognition: useful negative controls for prose decomposition, not candidate engines. Avoid reintroducing old memory retrieval.

## Integration boundary
Step 3 uses the recovered pure primitives and defines a typed observation/rule/result contract with explicit source and dependency identities. Verification must distinguish correct binding, correct operation, and correct conclusion; hashes alone are insufficient. Do not yet change production routing, add model weights, train or execute holdout. The original numerical modules stay archived and can be reproduced at original commits when appropriate; no duplicate Python implementations.
