# GS11–GS20 — Geometric Swarm: verifier isolation
**Engineering: PASS. Scientific promotion: FAIL. Production unchanged.**

## Protocol
Restored GS10 native Nexus checkpoint; existing pinned CPU llama.cpp worker, coder, Cortex and MiniLM ONNX. No weight changes, new transport or new inference runtime. Preregistered commit `d459c189447daeacacf4ad8395a6a25f1518d5df` before inference; 12 separate semantic calibration cases, 24 new held-out cases (12 deterministic and 12 evidence-grounded semantic), six policies, 144 trials. Truth was not opened by the runtime. All 20 logical profiles calibrated, peak physical benchmark concurrency one. No tuning or rerun on holdout.

## Results
| Policy | Correct / 24 | Wrong released | Abstain | Model calls | Recorded tokens* | Median wall ms | Semantic median active ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Cortex unverified | 16 | 7 | 1 | 24 | 3035 | 3019 | 4632 |
| Cortex + verifier | 16 | 0 | 8 | 24 | 3035 | 1583 | 1662 |
| Deterministic router | 23 | 0 | 1 | 12 | 1757 | 1 | 1419 |
| Flat independent review | 16 | 0 | 8 | 64 | 9620 | 1674 | 12160 |
| Fixed deterministic triangles | 13 | 0 | 11 | 105 | 15402 | 2951 | 20134 |
| Adaptive deterministic triangles | 14 | 0 | 10 | 96 | 13860 | 1619 | 13270 |

*Recorded input + output counts; runtime marks some token counts incomplete. Comparisons are recorded counts, not exact total token billing. No external API costs. Medians across all cases include deterministic fast paths; semantic-only medians make the inference comparison clearer.

## Key findings
- All four deterministic-routed policies solve 12/12 hard cases with zero inference and zero LLM falsifier calls on them.
- Exact same-candidate counterfactual: unverified Cortex produced 5 correct and 7 wrong hard candidates; independent deterministic gate rejects all 7 wrong without graph topology. The separate Cortex + verifier measurement matches all 12 hard candidates. Zero hard wrong is attributable to the gate, not geometry.
- Semantic correct counts: direct Cortex and direct router 11/12, flat review 4/12, fixed triangles 1/12, adaptive triangles 2/12. Structural semantic checks are not truth verification. Even independent reviewer agreement can be mistaken.
- Tiny solvers sometimes produce invalid literal enum alternatives; calibration semantic reviewers agreed on 0/12. Adaptive pruning improves fixed by one correct and nine fewer calls, but neither beats matched direct router. The preregistered promotion gate fails accuracy, abstention, and recorded tokens against Cortex + verifier; matched routing fails active latency too. No promotion.
- Semantic median queue waits: direct 0.009 ms, fixed 0.096 ms, adaptive 0.0915 ms. Median semantic verification: direct 0.0088 ms, fixed 0.0211 ms, adaptive 0.0323 ms. Inference dominates this sequential benchmark, not graph queue. Separate four-request single-slot probe exhibited queue contention (waits 0.039, 2227, 2630, 3047 ms; active durations 805, 402, 418, 420 ms). Active request duration includes prompt, decode and streaming, not kernel timing. CPU speed varied; not a hardware-independent latency claim.

## Verification and receipts
278 software checks passed: 88 Python regression, 147 Node regression, 31 original graph, 12 new protocol. Full replay checks all 144 trial timings, lineage, pinned models and budgets; no false symbolic semantic verification. Initial post-run import collision was fixed for audit only; no inference rerun, truth change, or score change. Native boot `GS11-BOOT-f5591d56f935`; native audited experiment `GS20-ed3600c40490`, anchor `3cdcfa28f56aa08446be953172bf1f79ee9781e2db195aacc1104e1583c09f2f`. See evidence JSON and regression logs. No GitHub Actions used for computation.

## Recommendation
Prefer exact computation wherever applicable and Cortex for semantic tasks with transparent evidence handling. Retain triangles as research only. A future separately preregistered study may test constrained enum generation and selective review; never retune on this holdout. Do not add trained simplicial layers, new transport, or new runtimes without demonstrated benefit.
