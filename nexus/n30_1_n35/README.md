# Nexus N30.1–N35 — integration lab candidate
One consolidated batch on sandbox-brain; no main changes or production deployment. Reuse existing NeuralMesh scheduler/model lock and approved Actions environment. OpenAI paid API and OAuth login remain disabled/unqualified.

| Stage | Implementation / scope |
|---|---|
| N30.1 | Actual source call-site additions in cloud-chat and mesh-chat-runtime, independently verifying bounded addition through Nexus SDK for chat, math specialist, swarm. Opt-in server environment and request recordExperience true; external project requests excluded. Existing answer remains authoritative, no raw chat text persisted by this hook. Node roundtrip tests pass; live deployed call sites not qualified. Other specialist tasks can use typed SDK directly with trusted host config. |
| N30.2 | Immutable content-addressed snapshot + hash-gated restore, SQLite online backup and project-specific metadata/model file. Manual Drive connector archive transfer separately verified. No unattended Drive writer enabled; exact remote version selection by manifest anchor rather than mutable head. |
| N30.3 | Compare existing pinned Qwen2.5-Coder-0.5B Q4 against prior SmolLM2 strict prompts, identical inference options. Dedicated branch job; require actual logs before drawing conclusion. Qwen math 1.5B remains existing pinned candidate, no new download for it. |
| N30.4 | Sandbox restores actual N20 weights. Hosted workflow separately creates synthetic public model weights then transfers checkpoint to second hosted job for independent restore and exact receipt verification; not private N20 weights. |
| N30.5 | Capability inventory plus 1-second FFmpeg audio/video test fixture. Detect Codex/OpenClaw executables only. OAuth account grant and GodRender/AI media production remain untested; no token reuse. |
| N31 | Budget-based scheduling and typed local dispatch with model-cache grouping, local RAM/disk checks, remote candidates deferred to reviewed runner bridge, no implicit dispatch; existing NeuralMesh model scheduler unchanged. |
| N32 | Portable explicit per-project install, project policy and router state, snapshot and restore; no production repo mutated. |
| N33 | Persistent verified experience mailbox, message identity, explicit source allowlist, crash-replay-safe idempotent acknowledgement. No real-time network or free-form messaging. |
| N34 | Project-scope lexical discovery by kind using verified rows and provenance; no implicit federation or unrestricted access. |
| N35 | Verified owner-only domain adaptation, replay across categories, held-out leakage checks, separate candidate weights and report, no auto-promotion. |

## Run
From repo root: `OPENBLAS_NUM_THREADS=1 python nexus/n30_1_n35/qualify.py prepare --out /tmp/new-nexus-proof`. Add `--checkpoint /path/to/n11_n20/results/checkpoint` for private restored N20. A new consumer restores `checkpoint.zip` with `handoff.json` via `qualify.py consume --archive ... --handoff ... --out ...`. Host trusted root must be writable; root and project come from operator config, not prompts. Snapshot SHA/manifest verification establishes integrity not authentication; exchange grants are configured by trusted host.

For branch candidate chat hooks, set NEXUS_RUNTIME_ENABLED=1, NEXUS_STATE_ROOT to an approved directory, and NEXUS_PYTHON to the environment containing NumPy. Nothing is enabled in production. Request must opt into experience retention; externally scoped requests fail closed until identity mapping is reviewed. The SDK function has no OpenAI integration and no paid usage. No live auth or private model data in the hosted runner jobs. 
