# Stage 24 — GitHub-first candidate

Baseline: 1d26fe63e811fd5fa71baee068a56a7ce454ff41. Browser validation run 47617888291 passed. Preserve the cabin; defer autonomous internet research and personal-device enrollment. The nine-step revision is bounded: existing UI, linked wiki, scoped retrieval, browser ranking, runner advertisements, lease recovery, ONNX partition pilot, UI integration, validation/release.

Wiki: 11 current public Markdown pages and one historical revision. Existing private Drive SQLite writer stores indexed pages and relationships with source revision, review date and supersession. Ordinary conversation scope remains separate; explicit wiki-ask uses Cortex and the existing exact-citation gate. Browser ranks only public build pages using the existing MiniLM worker; private sources remain authenticated. Git remains the wiki revision authority.

Runner research: measured advertisements and existing Stage 17 scheduling, Stage 11 Store leases and real MiniLM receipts across separate GitHub jobs. Lease expiry uses a controlled test clock. Each hosted job is ephemeral; slot labels are not persistent physical devices. No assertion of live peer discovery or a shared always-on queue. Task retry accepts exactly one verified result. Public synthetic artifacts only.

Partition research: pinned MiniLM ONNX graph split at a typed boundary, compare CPU full-model outputs against left/right shard results, measure memory and timing, deliberately discard first downstream completion and retry using retained activation. This is artifact-staged tensor transport, not Petals RPC or continuous streaming. GitHub private networking would require extra approved infrastructure (https://docs.github.com/en/actions/concepts/runners/private-networking). ONNX model extraction reference: https://onnx.ai/onnx/api/utils.html. Petals research: https://arxiv.org/abs/2312.08361.

Cabin Research launcher submits the fixed public pilot, reports real workflow status and links to its run. No new paid services, model families or private public-artifact exports. Validate branch first; live Drive persistence runs only on main. No claimed acceptance until the recorded workflows pass.

## Recorded validation and negative controls

- Original cabin: [47617888291](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47617888291), passed.
- Wiki contract and browser revision: [47620255785](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47620255785) and [47620255801](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47620255801), passed. 88 Python tests, 14 JS contract tests; browser top-three recall 7/8 hybrid and 8/8 keyword, 0.88 s model load, 9.6–14.1 ms warm queries; no external requests.
- Runner allocation and lease recovery: [47620255770](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47620255770), queue-audit passed. Two advertisements, one scheduled embedding task, two attempts, exactly one accepted result, stale rejected, duplicate idempotent, embedding max difference zero. Logical expiry clock and artifacts, not a permanent distributed queue.
- Partition shape-inference failure: [47619606899](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47619606899). Replaced serialization-order cut with dependency-based residual-stream cut; both native shards executed. Independent native comparison [47620255770](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47620255770) failed original allclose gate (4551/4608 elements mismatched, max abs difference 0.13812524) despite same-host preflight passing. CPU-dependent quantized kernels are a hypothesis, not a proven diagnosis. Native full model 22,972,370 bytes, shards 11,930,083 and 11,057,995 bytes, zero shared initializer bytes. Do not mark native heterogeneous inference accepted. Next test uses ONNX ReferenceEvaluator for both full model and shards with the original 1e-4 relative/absolute tolerance; no weights changed. A reference pass would establish portable partitioning only, not native speed or streaming networking.


## Step 7 acceptance — 2026-12-06

[Validated run 47622309096](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47622309096): all 12 jobs succeeded on `f118344886fd5e26e64b6d1419ae237a8b03e834`. The opset-11 portable reference backend supplies the legacy scalar quantization operators, independently checked against native ONNX Runtime (two tests). Original weights and graph semantics retained. The native strict cross-host failure (0.13812524 max absolute difference) and prior reference-backend unsupported DequantizeLinear error (run 47620673151) remain recorded negative results.

- Full model: 22,972,370 bytes. Left shard: 11,930,083 bytes. Right shard: 11,057,995 bytes. No shared initializer bytes.
- Baseline Intel Xeon 6975P-C, left AMD EPYC 7763, discarded right Intel Xeon 6975P-C, replacement AMD EPYC 9V45.
- Maximum absolute output difference 0.0; baseline, discarded right and recovered output archive SHA-256 all match. Original rtol and atol 1e-4 unchanged.
- Peak process RSS: full 126,416 KiB, left 90,596 KiB, recovery 101,852 KiB. Reference inference: full 142.0514 ms, left 0.9806 ms, recovery 140.2778 ms; excludes artifact transfer, job startup and loading. Native full-model control ran in 2.2824 ms on the baseline host; this is not a native distributed equivalence claim.
- Recovery deliberately discards a computed downstream completion and recomputes from the verified saved activation on another runner. Queue proof accepted exactly one result and rejected the expired lease.
- Durable measured record: [STEP7_ACCEPTANCE.json](../research_archive/stage24/STEP7_ACCEPTANCE.json). Artifact 15975993360 is temporary; repository evidence preserves the observed metrics and exact tested revision.

Step 7 bounded acceptance: PASS for portable artifact-staged CPU partitioning. Direct peer RPC, ordinary chat integration, accelerated native cross-host equivalence, and wider model/input validation remain outside this pilot. Quantized CPU kernel saturation is a plausible explanation for the earlier native discrepancy, not a proven cause.

Independent Drive restore run 47620731234 also completed: wiki revisions and real embedding retrieval verified, missing revision abstained, encrypted wiki response delivered source excerpts; direct Cortex response did not meet the quote gate and excerpt fallback was used.
