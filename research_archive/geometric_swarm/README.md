# Geometric Swarm Prototype GS01–GS10

Research sidecar for NeuralMesh at parent `61edf760961e39e3d02787f24cbd0deec22d71af`. No production routes or existing checkpoints changed. 6 decomposers, 10 solvers, 4 falsifiers, 1 lazy Cortex virtual readout. This is a typed higher-order *claim verification protocol*, not trained simplicial neural-network layers or proven emergent collective intelligence.

## Architecture

- CPU: pinned existing Cortex GGUF Q4_K_M and MiniLM Q8 ONNX. Two official Qwen2.5 0.5B GGUF variants are separately qualified backend candidates (no training). Shared llama.cpp engines, role-scoped system prefixes, capped physical concurrency, SQLite content-addressed normalized MiniLM vectors. Ollama loopback adapter optional; no automatic pull. Transport in-memory calls and SQLite receipts, not yet networked NATS/ZeroMQ.
- Explicit typed DAG, ring-plus-shortcut eligibility projection, closed D/S/F triangles. D→F is provenance only. Hard gate recalculates arithmetic, source extraction, schema transformation or bounded AST expression constraints; model critique cannot override the checker.
- Content-addressed immutable envelopes, task binding, UUID, model revision, lineage, parent hashes, attempt and check outcome. Claim confidence is a structural heuristic, not a calibrated probability. Readout requires an accepted F receipt and may only reproduce one exact checked answer. Unsupported tasks abstain.
- Adaptive reliability with Beta(1,1) smoothing, normalized latency and token cost; 0.65/0.20/0.15 weights. Calibration-only profile updates; frozen holdout. Quarantine and recovery tested independently, not a claim of online self-improvement.
- Permutation invariance applies to structural graph, dispatch under logical relabeling and deterministic aggregation; model generation itself need not be bit-identical under different batching. Semantic similarity >=0.92 only deduplicates same fact key and identical typed answer; contradiction never merged. 
- Retry at most twice, versioned lineage; no cycles. Lease fencing, CPU admission, token budgets, per-call TTFT, latency, measured per-process RSS, actual usage counters. A hash authenticates integrity, not worker honesty.

## Run

From repository root:
```sh
cd research_archive/geometric_swarm
python -m pip install -r requirements.txt
python prepare_models.py --cache /path/to/model-cache
python -m unittest -v test_core.py
python slot_probe.py --cache /path/to/model-cache --lock model-lock.json --out /path/to/gs-evidence
python runtime.py --cache /path/to/model-cache --lock model-lock.json --out /path/to/gs-evidence --slots 1
python evaluate.py --out /path/to/gs-evidence
```
Use a fresh output directory for each run. Runtime opens fixtures.json but never sealed_truth.json; evaluation separately verifies source hashes. Existing Node imports for legacy are read-only, tested from embedded/. Use a CPU machine with sufficient memory for 4B Cortex (~3.0 GB file) and 2 worker models (~0.49 GB each), plus caches. Model files are not stored in Git.

## Experiment contract
16 calibration, 20 authored held-out tasks in four domains. Five controls: direct Cortex; independent 0.5B models; existing executive/allocator used locally with same worker adapters (not hosted whole NeuralMesh); fixed geometric triangles; adaptive geometric triangles. Shared generated-token ceiling 240 per case; actual token totals, calls, abstentions, false accepts and latency reported. No forced inference or claims of matched actual token use. Holdout model outputs do not train the policy. Engineering fixes to run an otherwise broken protocol must be documented; no tuning on holdout correctness.
Independent expression evaluation uses 17 unseen input pairs. Zero unsupported claim release required; scientific gate predeclared in preregistration.json. This is only an authored pilot, not generalized inference benchmark. No automatic model promotion.

## Sources
- Gilmer et al., [Neural Message Passing for Quantum Chemistry](https://proceedings.mlr.press/v70/gilmer17a.html).
- Zaheer et al., [Deep Sets](https://arxiv.org/abs/1703.06114).
- Bodnar et al., [Message Passing Simplicial Networks](https://arxiv.org/abs/2103.03212).
- Smit et al., [Should we be going MAD?](https://arxiv.org/abs/2311.17371).
- [llama.cpp server](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md), [Ollama local model management](https://docs.ollama.com/faq).
- NeuralMesh [Stage 7](../../docs/STAGE7_SEMANTIC_BUS.md), [Stage 13](../../docs/STAGE13_DISTRIBUTED_REASONING.md), [Stage 14](../../docs/STAGE14_ADAPTIVE_CONNECTIONS.md), [Stage 17](../../docs/STAGE17_RESOURCE_ALLOCATION.md).

## Run outcome
See [RESULTS](RESULTS.md). The specified scientific superiority gate failed while engineering passed; no promotion. The final code additionally enforces pinned model revision and falsifier exact answer reference, requalified by two tests and a replay of all original packets, not new model results.
