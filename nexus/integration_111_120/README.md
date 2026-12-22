# Nexus I111–I120 — model engineering and portable CPU compute

Additions only; existing NeuralMesh production implementation and model defaults unchanged.
 
| Step | Scope |
|---|---|
| I111 | Resource-aware CPU model admission, inference/LoRA/full training estimates, no automatic spend |
| I112 | Fresh common benchmark and source-grounded fixtures; reuse pinned Cortex lock |
| I113 | Actual continued training of existing project router, verified synthetic data and replay control |
| I114 | Model architecture surgery: exact-preserving widening followed by real training |
| I115 | Teacher/student distillation, same-ancestor interpolation |
| I116 | Dev-only neuroevolution, 40% pruning, actual int8 storage + roundtrip evaluation |
| I117 | Real saved Qwen and SmolLM2 LoRA factor merge and rank compression; no language promotion without inference |
| I118 | CPU-only larger language comparison on single bounded runner; Gemma/Phi/Nemotron retained as unqualified candidates |
| I119 | Pull-only PC worker via existing signed Nexus gateway, typed result verification and optional local model endpoint |
| I120 | Separate holdout, retention and ensemble evaluation, checkpoint and release review; no promotion or main merge |

Run from existing restored Nexus workspace: 
- `OPENBLAS_NUM_THREADS=2 python n21_stage/integration_111_120/engineering.py . new-proof-directory`
- `python n21_stage/integration_111_120/bridge_test.py`
- `python n21_stage/integration_111_120/admission.py .`

Engineering uses the original I20 ZIPs and original router checkpoint. Training data are authored, bounded synthetic task descriptions; reference receipts are independently verified; no private project text is used. Library/Drive checkpoint includes actual modified weights and reports. Wider variant requires the new shape-aware loader, not production router. Int8 roundtrip evaluates dequantized values, not INT8 accelerated inference. Rank-16 LoRA blend exactly reproduces average delta of two adapters; rank-8 SVD is approximate. Neither adapter has been subjected to full language inference. No original file replaced. No autonomous promotion.

## Future PC bridge
Use the existing project host gateway. `gateway.from_config` gains optional host class injection; existing call behavior remains. The CPU-specific host adds a bounded project-specific queue; typed tasks verified on host; LLM outputs marked unverified. An authenticated worker pulls a single job, performs it locally, and returns a lease-bound receipt. No arbitrary shell or runner secrets in job payload, no inbound port on PC. Existing TLS-protected host endpoint is required outside localhost. The host's local admin must explicitly configure the chat principal with cpu-submit/cpu-status and a separate worker principal with cpu-claim/cpu-complete scoped to the chosen repo. Set corresponding strong keys on host; set worker's NEXUS_CPU_KEY via local secret storage. Start worker manually:
```
python nexus/integration_111_120/cpu_bridge.py worker --endpoint https://YOUR-AUTHORIZED-HOST/v1/operation --repo owner/repo --principal pc-worker
```
The worker performs one poll and exits; operator can schedule periodic polls after qualification. Optional --models points to operator-created local config mapping approved model aliases to loopback llama-server chat endpoint and model SHA-256. Worker-reported model identity is not attestation; language output must be verified separately. Job timeouts do not auto-retry. No external worker connected yet, no credentials created, no actual model serving through PC qualified. Production UI/host activation, hosted auth, real PC transport, and additive merge remain later tasks.

The single runner workflow reuses pinned llama.cpp and model revisions from the existing Cortex lock artifact. Only public synthetic prompts. The two CPUs models run sequentially. The shared 12-question suite is exposed from prior research, not a new independent benchmark; six additional source-grounded tasks are newly authored.
