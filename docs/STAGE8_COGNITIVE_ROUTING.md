# Stage 8 — Dynamic cognitive routing

Fit five normalized intent centroids from eight labeled natural-language examples per specialist using Stage 7 singleton MiniLM embeddings and the immutable Stage 6 model lock. Classify each explicit request clause by cosine to centroids; select top specialist, also select runner-up if margin <0.035. No task labels or payload contents are supplied to routing; instruction text only. Composite tasks contain separate clauses, not automatic decomposition. Each of 20 independent jobs executes its assigned task, loads only selected model families, and records native results, semantic text, input and output digests, model hashes, inference timing and run provenance. No always-on service or hidden-state fusion.

Fixed evaluation: 20 tasks, 30 unseen instruction clauses, six per family. Labels in separate evaluator file. Compare static single specialist (embedding, fixed before evaluation) and exhaustive five-specialist execution (analytical call-count/coverage baselines, not measured latency or quality). Report top-1, selected-set recall and precision, exact task coverage, per-family coverage, calls versus exhaustive 150 and selected model loads versus 100 (5 per task); count actual concurrent execution jobs. Acceptance: top-1 >=28/30, selected-set coverage >=29/30 and >=5/6 each family, selected-set precision >=85%, at least 60% fewer calls than exhaustive, >=18/20 tasks with exact route sets, all 20 task receipts with each selected execution structurally valid, no extra executions. Model output checks establish inference/shape, not general answer correctness. Evaluator recomputes centroid scores and selected sets from logged embeddings, binds each receipt to the plan and validates provenance, hashes and native output shape. No tuning on these fixtures after observing routing scores. Engineering corrections permitted without changing thresholds or examples. Training/heldout instructions are authored integration fixtures, not external benchmark. Stage 7 and historical checkpoints remain unchanged.

## Verified results — 2026-11-29

[Acceptance run 46252582968](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46252582968), tested commit 6e723937380e97c8404e0f789e9378f482b63ea7. All 23 jobs succeeded. Twenty routed workers physically overlapped. All five preregistered acceptance gates passed.

| Measure | Result |
|---|---:|
| Top-1 correct specialist | 30/30 |
| Selected-set target coverage | 30/30 |
| Selected-set precision | 100% |
| Tasks with exact routing | 20/20 |
| Coverage by family | 6/6 each |
| Actual specialist inference calls | 30 |
| Exhaustive analytical call baseline | 150 |
| Specialist calls avoided | 80% |
| Actual worker-side model loads | 30 |
| Exhaustive analytical worker load baseline | 100 |
| Worker-side model loads avoided | 70% |
| Static embedding-only baseline coverage | 6/30 |

A separate MiniLM planner model load and its 40 training plus 30 query encodings are not included in the worker-only savings. Savings are counts versus analytical baselines, not measured wall-clock or energy savings. No confidence-triggered backup route was needed on this fixture; ambiguous routing and open-set rejection are not yet validated. The test uses explicit request clauses, not general autonomous decomposition. All original checkpoints, model revisions and Stage 7 artifacts remain unchanged. Output packets are compatible typed evidence for later memory integration; inference and shape checks are not a general accuracy benchmark.

Stage 9: persistent experiential memory, with durable provenance, retrieval across runs, and verified restoration.
