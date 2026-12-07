# NeuralMesh — open-weight multimodal model candidate handoff

Date: 2026-12-06. Owner: SouthPaw302. Baseline main: `a655b0057d7cca3ae2426a3c240b7a666a65624d`.

## Mandate for local Codex agent

Review this report against the actual current code, the earlier independent advisory and existing model locks. Determine which candidates genuinely improve our system. Reuse the existing execution, routing, memory, policy and verification paths rather than create another parallel stack. Return an evidence-based recommendation and exact integration diff/plan; if the owner authorizes implementation, implement the smallest isolated candidate adapter and benchmark on a reviewable branch. Do not silently replace production weights or merge/deploy. This handoff itself changes documentation only.

The owner wants better conversational intelligence, reasoning, and routing, not another endless set of phases. CPU GitHub Actions, optional local machines/browser ONNX, no paid inference API, rollback and project-scoped persistent assets are the operating constraints.

## Report: candidate inventory

The owner's screenshots list ordinary and refusal-reduced (abliterated) GGUF variants for Qwen, GLM and DeepSeek. The image/audio/video entries are downloadable model candidates, not necessarily uncensored, and downloadable is not synonymous with unrestricted commercial use. The preceding ChatGPT report identified the following. Treat model names, URLs, licenses, parameter counts, quant sizes and runtime support as leads to independently validate against upstream cards, actual file listings and pinned revisions before downloading or coding. Some screenshot URLs were truncated. No benchmark of these candidates has been performed.

| Candidate | Upstream / candidate URL | Intended role | Disposition |
|---|---|---|---|
| Qwen3.8-27B | https://huggingface.co/Qwen/Qwen3.8-27B | Cortex reasoning / conversation | First candidate, subject to verified runtime and RAM |
| Qwen3.8-27B abliterated GGUF | https://huggingface.co/huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF | Controlled comparison to original | Evaluate separately; not default |
| Qwen3.8 Flash-Next | https://huggingface.co/Qwen/Qwen3.8-Flash-Next | Sparse/distributed inference research | Defer until measurable feasibility |
| GLM-5.3-Flash | https://huggingface.co/zai-org/GLM-5.3-Flash | Reasoning/coding verifier | Defer |
| DeepSeek V4.1 Flash 1017 | https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017 | Scientific/math reasoning | Defer |
| FLUX.3 Klein | https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy | GodRender image/edit assets | Experimental; verify gate and terms |
| MOSS-Image Base | https://huggingface.co/OpenMOSS-Team/MOSS-Image-Base | GodRender/Atlas textures, illustrations | Defer heavy CPU inference |
| Qwen-Image 2.1 | https://huggingface.co/Qwen/Qwen-Image-2.1 | Complex image/text layouts | Verify research/commercial terms |
| Wan 2.2 T2V A14B | https://huggingface.co/Wan-AI/Wan2.2-T2V-A14B | AIVideoEdit text-to-video | Defer |
| Wan 2.2 I2V A14B | https://huggingface.co/Wan-AI/Wan2.2-I2V-A14B | AIVideoEdit image-to-video | Defer |
| HunyuanVideo 1.5 | https://huggingface.co/tencent/HunyuanVideo-1.5 | Character/scene animation | Defer |
| LTX-2.5 | https://huggingface.co/Lightricks/LTX-2.5 | Synchronized audiovisual rendering | Future, verify gate and terms |
| Wan 2.2 TI2V 5B | https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B | Smaller video experiment | Not proven practical on CPU |
| Whisper Large V3 Turbo | https://huggingface.co/openai/whisper-large-v3-turbo ; https://github.com/ggml-org/whisper.cpp | Speech recognition across projects | High utility; verify CPU quant |
| Qwen3-TTS 12Hz 1.7B Base | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base | Narration / spoken agent | High utility, benchmark CPU |
| Qwen3-TTS 0.6B | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base ; https://huggingface.co/wavekat/Qwen3-TTS-0.6B-Base-ONNX | Lightweight/browser TTS | Check community conversion independently |
| ACE-Step 1.5 | https://huggingface.co/ACE-Music/Ace-Step1.5 | DJ/music ecosystem | Experimental CPU |
| Fish Audio S2 Pro | https://huggingface.co/fishaudio/s2-pro | Expressive narration | Verify research license |
| YuE2 | https://huggingface.co/Comfy-Org/YuE2 | Song generation | Verify noncommercial restriction |

The prior report identified estimated Qwen 27B GGUF file sizes TQ1_0 6.61 GB, IQ2_XS 8.42 GB, IQ2_S 9.26 GB, Q2_K 10.9 GB. These are unconfirmed weight-only numbers in this handoff, not peak RAM or proof of usability. Inspect exact repository revision, quant type, model architecture and tokenizer compatibility; measure the real runner rather than assuming 16 GB. A private standard runner may have less RAM than a public runner; disk and CPU limits matter. Quantization this aggressive can undermine the expected reasoning advantage. Do not treat the prior report's license labels (e.g. Apache/MIT) or reported parameter counts as verified for derivatives. If a model ID fails resolution, record that explicitly; do not silently substitute a different model.

Abliteration is a change to model refusal behavior, not evidence of superior truthfulness, reasoning or reliability. Compare matched base/instruct versions, quantizations and prompts on legitimate tasks. Keep existing access, privacy, tool authorization and quality gates independent of model output; no automatic tool permissions or memory writes from candidate text. Check provenance, checksum, license, gated access, and remote code risks. No credentials in Git or workflow logs.

## Existing code map (main snapshot inspected)

- `README.md`, `docs/CABIN_CAPABILITIES.md`, `docs/ONE_EXPERIMENT.md`: actual active contracts, evidence and scope.
- `embedded/models.json`, `embedded/verified-model-lock.json`, `embedded/expanded-models.json`, `embedded/expanded-model-lock.json`, `embedded/expanded-specialists.mjs`, `embedded/cognitive-router.mjs`: current role catalogs, pinned weights and routing. Do not add a GGUF to an ONNX loader by changing a JSON entry.
- `embedded/cortex-executive-lock.json`, `embedded/cortex-executive.py`, `embedded/cortex_completion.py`, `embedded/mesh-chat-cortex.mjs`: current Cortex backend and completion contract. Start here for a separate opt-in GGUF candidate, preserving baseline executable, prompt template and response contract. Prior handoff documents pinned Qwen3.5-4B / CPU llama engine; confirm exact current lock.
- `embedded/cloud-chat.mjs` calls Cortex and specialist loaders, routing, scoped memory and experience capture; `embedded/cloud-executive.mjs`, `embedded/mesh-chat-runtime.mjs`, `embedded/mesh-chat-contract.mjs`, `embedded/mesh-chat-decomposition.mjs`, `embedded/mesh-chat-signals.mjs`, `embedded/mesh-chat-synthesis.mjs`: inspect integration seams and preserve deterministic paths.
- `embedded/memory-boundary.mjs`, `embedded/cloud-memory.mjs`, `embedded/brain-lookup.mjs`, `neural_mesh/registry.py`: preserve isolation and reviewed promotion. Registry is a Git-backed memory promotion mechanism, not an interchangeable LLM catalog.
- `.github/workflows/cortex-comparison.yml`, `.github/workflows/cognitive-quality.yml`, `.github/workflows/neural-mesh-20.yml`, `embedded/distributed-reasoning.mjs`: reuse test infrastructure. The twenty-runner workflow uses separate artifact-mediated specialist jobs; it is not shared RAM or proof of tensor/layer parallel LLM inference. Inspect current runner labels, repo visibility and permissions.
- `research_archive/CODEX_FULL_POST_ADVISORY_HANDOFF.md`, `research_archive/CODEX_ADVISORY_REPORT.md`, `research_archive/STEP10_RELEASE.md`: prior advice, observed outcomes, constraints and suspended Steps 7/8. Do not reopen those by implication.
- Review prior Agensh / EXO / Petals work and numerical-compatibility blocker in repository history before proposing a new distribution mechanism. `embedded/stage24-partition-fixtures.mjs` is an inspection target, not proof of working LLM partitioning.

Tree and selected files inspected by ChatGPT; not an exhaustive code audit. Local agent must reconcile against current HEAD and identify exact functions/lines and any newer work.

## One bounded trial: candidate reasoning engine

1. Resolve upstream exact repositories and immutable revisions. Record model license, SHA256/actual file size, tokenizer/chat template, context requirement, compatible llama.cpp revision and backend support, and actual CPU flags/RAM/disk. Check source trust and approved use. If no suitable variant fits, stop and report.
2. Freeze a small unseen suite with direct factual reasoning (grounded supplied sources), arithmetic/native tools, coding, conversation, multipart completion, Spanish/English, and irrelevant-history/scoped synthetic memory controls. Include existing locked Cortex baseline and matched original vs abliterated variant only if feasible; include both comparable low-bit and better quant where hardware permits. No private data or exposed questions as holdouts. Use same evidence, decoding settings, budget and scorer; distinguish chat vs deterministic tool path.
3. If authorized, implement opt-in candidate backend under existing Cortex interface, using pinned CPU runtime and a distinct lock/config. Keep default unchanged. No universal model downloads, no browser download of giant GGUF, no changes to existing memory or routing promotion. Make a dry-run/resource probe and bounded manual benchmark; kill on resource exceedance/timeout; no external inference API. Check GitHub Actions terms and quotas before dispatch; do not misuse runners as an always-on hosting service.
4. Record raw outputs, correctness/rubric, completion and truncation, errors, peak RSS/cgroup memory, disk/download bytes, cold/warm load, tokens/s, end-to-end latency, total runner minutes, route and model identity. Compare equal budget and disclose quant confounds. Do not count extra tokens, refusals removed, or aggregate compute as intelligence. Proposed stopping criteria: no OOM or scope leak, no critical regression, measurable improvement over baseline on held-out tasks and acceptable owner-approved time/cost; freeze numeric thresholds and cap before run. Reject if not met. Publish receipts with no secrets.
5. Return go/no-go and smallest follow-up patch. Require owner approval before switching production or dispatching heavy jobs. Rollback: candidate flag off and unchanged baseline lock; preserve existing production and research evidence.

## Secondary capabilities and cross-project boundary

After reasoning trial, evaluate Whisper (CPU whisper.cpp) and Qwen TTS independently; do not conflate ASR with current audio classifier. Test word error rate, Spanish/English, latency/RTF, peak memory, and output audio quality; for TTS use authorized voices. FLUX Klein and ACE-Step are experimental next candidates; video models likely require a different backend. Do not download all weights or run all projects at once.

Architectural proposal, not implemented: NeuralMesh may expose capability requests (reasoning, ASR, TTS, image, video, music) to existing project adapters, choosing backend by verified compatibility and resource limits. GodRender, AIVideoEdit, Lume, Consciousness Observatory/Atlas and DJ suite keep their independent workflows and project-scoped assets. Reuse existing project storage/Drive boundaries, no broad Drive scans, no private data transfer between projects. Use typed job request with project ID, capability, model revision, input artifact IDs, execution budget and output receipt; validate scope server-side and keep permission gates independent. Do not change other repos in this handoff.

Twenty public runners at a hypothetical 4 vCPU/16 GB each would total 80 vCPU/320 GB aggregate, not one computer. Private runners can differ. Distributed inference requires tested continuous connectivity, model partition support, numerical equivalence, synchronization/activation transfer, realistic costs and authorized infrastructure. Artifact waves are not a practical per-token network until proven otherwise. Compare a central baseline; do not revive blocked collective hypotheses without new evidence.

## Requested return from local agent

- Verified candidate matrix with exact model IDs, revisions, licensing, runtime and actual resource numbers, including invalid or unavailable entries.
- Existing implementation audit, exact files and symbols, duplication risks, supported backends and whether current Cortex or orchestration is the actual limiting factor.
- One ranked recommended experiment with frozen protocol, metrics, stop rule, minimal code diff/branch if authorized and rollback.
- Explicit separation of inspected, proposed, implemented, benchmarked and production-ready. Report blockers and contradictions to this report. No endless roadmap and no automatic promotion.

Original source: owner screenshots and ChatGPT model feasibility report in the 2026-12-06 conversation. The report's model claims are leads, not substitutes for pinned upstream sources or measurements. No code or runtime change was made by this handoff.
