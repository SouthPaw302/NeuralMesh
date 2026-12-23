# Nexus research: browser-local voice intelligence — Jax-realtime
Date: 2026-12-23. Status: PRELIMINARY / hold full inference qualification until owner resumes. No deployment, model promotion, repository main edit, GitHub Actions or paid inference.
 
## Research questions
Can a browser load a conversational voice stack once and then talk responsively from device-local weights? Can the same pinned SmolLM2-360M architecture safely complement the four existing Galactic Terminal personality adapters, with a future reusable NeuralMesh voice service?
 
## Pinned candidate and contrast
- Upstream: https://github.com/sachinkesiraju/jax-realtime ; inspected/cloned revision af0eef55bfecfe941912f1cc2831fb99597ce3ac. MIT code; model licenses separate; no rehosting third-party model blobs.
- Upstream demo: https://jax-realtime.netlify.app/
- Whisper base.en speech recognition (row int8 checkpoint, dequantized to fp16), pure-TS Silero VAD v5, SmolLM2-360M-Instruct fp16, Kyutai Pocket TTS + Mimi fp16; optional D-FINE camera detection. Default browser neural stages require WebGPU, not all-WASM. First download approximately 1 GB per upstream, cached in OPFS. Actual observed cloud demo returned WebGPU unavailable before loading. Do not label that as a conversation pass.
- The upstream ASR/LLM/TTS are separate coordinated model components, not one end-to-end speech model. VAD/turn-taking runs on CPU; ASR pauses while voice plays to avoid GPU contention, so barge-in is energy-based. The upstream benchmark is author-reported and not a measurement on user devices.
- Its default Eye webcam is enabled before loading; turn it off for the voice test. Weather and Wikipedia tool queries can make external requests: local inference is not equivalent to zero outbound traffic. Our own offline variant should default to no camera, no external tools and explicit microphone permission.
- Related: https://github.com/muthuspark/ava (small WASM CPU cascade with browser SpeechSynthesis API); https://github.com/kyutai-labs/moshi and https://github.com/NVIDIA/personaplex (larger direct speech-to-speech systems normally GPU-hosted); https://github.com/hexgrad/kokoro (82M TTS). Compare actual device requirements and license terms rather than asserting equivalents.
 
## Preliminary executed checks
Original upstream clone at revision af0eef55bfecfe941912f1cc2831fb99597ce3ac built successfully with Node 24.24.0, npm ci, npm run typecheck, npm run build. Upstream ASR commit test: 6 assertions; PCM buffer probe: pass; sentence splitting: 9 tests; total 16 test/probe checks passed. These are software/turn-policy tests, not ASR transcription accuracy.
 
Actual local CPU Silero VAD with bundled 1,242,856-byte learned weight file, SHA-256 4f3fdab67906abfd608cb7f3e15072eec752b3d09000360c5da752b92d556b9f: seven generated speech/noise fixtures, 7/7 classified at threshold .5 with at least three positive frames; median 1.05 ms and p95 2.30 ms per 32 ms audio frame in this sandbox. See vad-result.json and vad-bench.mjs. Synthetic speech is not a substitute for independent real-speaker qualification. This test did execute learned weights, not mock predictions. No ASR, LLM or TTS end-to-end inference was qualified. The original browser attempt confirmed WebGPU support is required and was unavailable on the cloud browser. User then explicitly deferred further Jax testing; do not launch runners.
 
## Future numbered qualification batch (owner deferred)
01. Restore verified Nexus checkpoint and preserve a distinct voice-experiment Brain/receipt lineage, no overwrite of existing actor models.
02. Pin upstream source, package lock, model repository revisions and SHA-256 for every file, including ASR/LLM/TTS tokenizers and voice embeddings. Audit all licenses.
03. Run original pipeline unchanged using latency-capable real WebGPU on Windows Brave/Opera and Android. Confirm camera off and explicit mic capture. Also record CPU-only capability and true fallback alternatives; no forced software-GPU comparison as hardware performance.
04. Measure cold bytes, cold load and compile time, warm reopen, storage quota/cache integrity, peak device memory, first-response and repeat-response latency. Cold load must not block archive chat. Compare retained OPFS after browser reload and browser restart.
05. Feed 20+ fixed consented or public licensed prerecorded utterances across speakers, noise, silence and low volume. Measure ASR WER, false starts, missed speech, endpoint timing, VAD state, and interruption recovery. Keep fixtures and ground truth.
06. Compare unchanged SmolLM2 with existing independent GT actor adapters and existing NeuralMesh specialists on matched unseen character questions. Measure fidelity, lore citation validity, unsupported claims, response time and local memory isolation. Adapter presence is not evidence of usable freeform voice chat.
07. Test Pocket TTS against existing GodRender voice assets and local TTS options: first audio, real-time factor, voice identity consistency, clipping, continuity, intelligibility and listening review. Preserve actual audio.
08. Qualify actual turn-taking: speech-end to meaningful first reply audio (not filler), interruption-to-stop latency, mid-thought pauses, silence/no false turns, retry/reconnect, 15-minute session battery/memory, repeatability. Target p50 <=2s and p95 <=4s warm as initial experiment goals, not claims; adjust after owner-device baseline.
09. Evaluate lean CPU/WASM alternate and offline default. Avoid downloads on constrained devices until explicitly chosen; preserve verified storage; no arbitrary web tools or external user-content lookups by default.
10. Only after matched quality and device tests pass, propose a shared voice module used by GT, NeuralMesh and other authorized projects in separate integration branches. Keep archive and existing controls intact. No release until owner approves.
 
Evidence is initial and explicitly not a proof of complete voice intelligence. The underlying Jax source and weights remain intact and upstream-referenced; no new weights or training performed.
