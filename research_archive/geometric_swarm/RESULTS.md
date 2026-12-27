# Geometric Swarm Prototype — GS01–GS10 qualification

**Engineering PASS. Scientific superiority gate FAIL / STOP.** One preregistered run completed; no tuning on the holdout and no production or weight promotion. Main base `61edf760961e39e3d02787f24cbd0deec22d71af`; frozen implementation and fixture SHA anchored in `9e6f045a59d18df991eed6970975cfdf2bb6ff75`.

## Real hardware/runtime
CPU-only, 9 visible CPUs / ~9.7 GiB RAM, official pinned llama.cpp b12887. Original Cortex Qwen3.5 4B Q4_K_M exact SHA, official Qwen2.5 0.5B general and coder GGUF candidates, exact existing MiniLM ONNX Q8 model. No model retraining or API inference. Twelve real small-model slot probes: all correct; elapsed across four concurrent requests: 1 slot 803.7 ms, 2 slots 841.9 ms, 4 slots 1112.9 ms. Sampled RSS 599, 628, 684 MiB; one-slot per resident model selected. Actual model call overlap 2, not 20. Two 0.5B models plus Cortex lazy-load and 1,181 actual embedding cache hits / 51 misses in main run. Ollama adapter implemented, but official runtime not installed; not qualified. ONNX Runtime qualified; LiteRT, NATS and ZeroMQ not exercised. Role prefixes and llama.cpp prompt cache configured; per-role KV hit savings were not independently quantified.

## Blind holdout, 20 cases × 5 policies

| Policy | Correct | Wrong returned | Abstained | Calls | Generated tokens | Median case latency | P95 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Direct Cortex | 16 | 4 | 0 | 20 | 247 | 3.099 s | 5.695 s |
| Independent solvers | 11 | 9 | 0 | 40 | 762 | 0.979 s | 1.600 s |
| Existing local executive + allocator | 14 | 6 | 0 | 54 | 939 | 4.382 s | 7.514 s |
| Fixed triangles | 13 | 0 | 7 | 145 | 1690 | 5.480 s | 12.126 s |
| Adaptive triangles | **14** | **0** | **6** | **110** | **1292** | **4.228 s** | **8.114 s** |

Total 369 real held-out calls, 48 calibration calls, 12 slot-sweep calls (429 overall). All twenty logical profiles exercised across sixteen calibration cases; only six calibration claims cleared both checks. Actual token usage known for all 100 trials. Same 240 generated-token ceiling per case; actual use differs. Adaptive vs fixed: **24.1% fewer calls**, **23.6% fewer generated tokens**, **22.8% faster median**, **33.1% faster p95**, one more correct. Median per-inference TTFT adaptive 295.5 ms vs fixed 408.3 ms; this is not end-to-end first answer time. Cortex maximum sampled process RSS ~5.71 GiB, not total system peak. Direct Cortex was still more accurate overall and far cheaper in calls/tokens.

The critical result: fixed falsifiers approved 30 deterministically wrong candidates; adaptive falsifiers approved 13 wrong candidates. The independent hard gate blocked **all 43** of these misleading approvals. Falsifier agreement alone would be unsafe. Adaptive correctly answered all five extraction and five schema cases, 2/5 arithmetic and 2/5 expression cases. On these exact task classes, verification yields perfect *observed* precision among returned claims at the cost of 30% abstention; sample size too small for a general guarantee. Critique agents are not independent proof.

Legacy comparison uses unchanged local `choose` and `scheduleMeasured` from main with shared candidate adapters, including exact arithmetic direct path, not a full hosted GitHub workflow baseline.

## Geometry and correctness
- 21 typed nodes (20 logical workers + Cortex), 76 directed edges, 54 closed D/S/F triangles, mean undirected projection path 1.638. Three-hop maximum, DAG closure and versioned retries.
- 29 preregistered engineering tests + 2 explicit provenance checks after the run + 88 existing Python + 147 existing Node = **266 passing**. Tampered envelopes, correctly rehashed wrong answers, cross-task and cross-run lineage, missing parents, unsupported AST, duplicate packets, expired lease, capacity, quarantine/recovery and deterministic tie/order invariance verified. Quarantine unit-tested; per-slot calibration counts too sparse for real quarantine decisions during this pilot.
- MiniLM semantic duplicate threshold 0.92; contradiction cosine 0.927625 did **not** merge (typed answers differ).
- Explicit native 384-dimensional geometric vector-state replay: 303 actual event updates (48 calibration + 145 fixed + 110 adaptive). Fresh replay after independent task arrival shuffling and node-ID relabeling gave maximum absolute state difference 0.0. Every model revision, F→S reference, triangle closure and output token ceiling verified. After the frozen run, the audit-only pinned-revision and exact F→S-reference checks were added directly to Bus admission. Two new unit tests passed; all 303 recorded events replayed identically under the stricter implementation. No model call or score was repeated or changed. The weighted vector replay was post-run audit, not a trained MPSN or policy input to the frozen benchmark; routing used frozen adaptive reliability/cost and semantic tie breaks. 
- No hard verification bypass in held-out results. No evidence objective correctness on open-ended tasks, which abstain.

## Decision
Pre-registered scientific gate required adaptive accuracy to at least match strongest non-geometric baseline. It did not (14/20 vs 16/20 Cortex), so **FAIL / stop**; no automatic next attempt or promotion. The geometry is valuable as an evidence/abstention layer and measurably improves the fixed topology. Evidence suggests a later *new* experiment could use heterogeneous stronger solvers or route known hard-checkable tasks through existing deterministic compute first, preserving the verifier and measuring fresh cases. Do not retune to these holdout cases.

## Recovery and receipts
Native Nexus boot job `GS-BOOT-7ba7e64861ce`; verified earlier I141 receipt. Final native audit job `GS10-21c156878c79`; exact anchor `574cf01c5952f495745584c137641ffaece09015155f2c40f3de0edd4da6b776`, snapshot `26dc8108119ccc0e5262e048542afb652525c670704adf80b62995f776d462ab`. See evidence/GS10-NEXUS-RECEIPT.json and per-slot / per-case logs. Owner-only Drive archives contain native state and complete recovery evidence; no private Brain records or raw model weights in this public Git branch.
