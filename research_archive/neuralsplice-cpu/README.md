# NS01 — NeuralSplice on Cortex, native Nexus CPU experiment

**Engineering PASS; production promotion FAIL / not justified.** No changes to main, model weights, deployed apps, or GitHub Actions. AMD EPYC 9V74 sandbox, nine available CPUs, eight inference threads, approximately 9.7 GiB RAM. Upstream NeuralSplice Apache-2.0 commit `6f984222e563db09196e968459e07c502f6b31f9`; patched llama.cpp `fb8774a79f7138415cb6d48d5fc85c632bfcdc0f`; existing Cortex engine release b12887. Exact original 3,032,091,584-byte Qwen3.5-4B Q4_K_M GGUF, SHA-256 verified against NeuralMesh's `embedded/cortex-executive-lock.json`.

## Measured results

Four fixed raw text prompts (structured, code, prose, repeating pattern), 48 generated tokens each, greedy temperature 0, context 2048, raw token IDs provided to both runtime APIs. One fresh process per arm; eight-token unrelated warm-up excluded from wall timings. Results include API request and prefill time, not model load. All 16 measured calls completed; each of the three comparison arms equaled the patched direct control in all four 48-token outputs (and stock equaled patched). Total 768 measured output tokens across arms. No assertion of universal token/logit parity or stochastic sampling parity.

| Arm | Aggregate throughput (tokens/s) | Median wall seconds | Exact outputs vs patched |
| --- | ---: | ---: | ---: |
| Original Cortex b12887 | 5.1099 | 7.8848 | 4/4 |
| Patched llama.cpp direct | 3.3987 | 15.6843 | 4/4 |
| NeuralSplice K0 (controller off) | 3.1549 | 13.9488 | 4/4 |
| NeuralSplice online K<=3 | 5.2180 | 9.1656 | 4/4 |

Real online controller telemetry, including warm-up: 5 requests; 47 proposals, 36 accepted (76.6%); 159 decisions, mean K=0.3, 143 monolith steps, mean decision 2 microseconds, zero respawn failures. K0 offered/accepted 0/0. This demonstrates genuine speculative decoding, not proxy-only acceleration. Online throughput +65.4% vs K0, +53.5% vs patched direct, but only +2.1% vs stock and median wall latency +16.2% slower vs stock. One sequential pass on shared cloud hardware, with variable per-prompt times, is not enough to establish causal speedup. **Keep the stock Cortex runtime as default.** The 5% latency promotion gate versus stock fails.

## Reproduction and limitations

1. Restore the original Nexus integration project native snapshot and verify signed/hash-addressed artifacts. `boot_ns.py` records a real arithmetic ledger receipt, not an inference timing. Restored existing integration ledger 5→6; verified prior calibration artifact and review-only adapter. No claim that live remote Pulse or every vault model was reactivated.
2. Clone upstream pinned commit into `upstream`, llama.cpp pinned commit into `llama` (separate from stock). Verify application of `upstream/layer-splice/native/llama-ls-partial.patch`, then apply it to `llama`. CMake Release build `llama-common` and `llama-server`, CPU only. Build native worker/tokenizer via upstream make with absolute LLAMA_SRC and LLAMA_BUILD. Zig 0.17.1 ReleaseFast compiled `splice-core` and the engine door; full Zig tests were interrupted after binaries were emitted to prioritize actual inference. Five C++ regression executables passed; verify_rows deliberately prints rejected numerical probes before PASS. Full proof suite and GPU tests were not run.
3. Place verified locked GGUF at `cache/cortex.gguf`, verified b12887 release extracted at `cache/stock/llama-b12887`. Create `cache/runtime` mode 700; use workspace-local XDG_RUNTIME_DIR to avoid upstream weight registry write to read-only home. Both first Splice launches failed for this reason and were repeated; no upstream code change or permission expansion. Pin 8 CPU threads. No network model service. `python benchmark.py` from lab root with results/preregistration.json present; all inference requests are loopback-only. Speculation test uses raw IDs; textual tokenizer/chat streaming end-to-end is not independently qualified.
4. Review `results/summary.json` and raw per-arm outputs including IDs, plus real controller stats. The fixture set is a short screening panel; no 240K context, cross-engine KV handoff, NPU, GPU, or multi-host claim. Upstream itself reports a CPU-only M2 Max aggregate loss (24.51 vs 25.94 tok/s) and a divergent native ngram control. Its large GPU results cannot be extrapolated to our CPU.

Next experiment if desired: repeat stock vs online in ABBA order on larger unseen prompts; record TTFT, active decoding, cold/warm context, per-token parity and resource use. Isolate stock/door build differences, use long-context compatible cache transfer separately. Production remains unchanged.

Upstream evidence: https://github.com/joshuaswarren/neuralsplice/blob/6f984222e563db09196e968459e07c502f6b31f9/docs/BENCHMARKS.md
