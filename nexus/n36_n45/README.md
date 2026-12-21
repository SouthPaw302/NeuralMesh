# Nexus N36–N45 — final consolidated research batch

Extends N21–N35; no modification of NeuralMesh chat, scheduler or existing production integration, no new embedded sandbox. Host-owned context required. OpenAI disabled by operator decision. This is a research candidate, not a production release.

| Step | Scope |
|---|---|
| N36 | Typed worker and independent exact verification; incorrect proposals cannot override receipts. |
| N37 | SQLite durable queue, transactional completion + experience, lease fencing, bounded retries. Host restarts/drives work explicitly. |
| N38 | Reuse N32 scheduler; bounded memoization measured on repeated deterministic work. |
| N39 | Compare independent project router predictions and strict majority; no general swarm superiority claim. |
| N40 | Opt-in server-side interface for existing chat/specialist/swarm host, trusted authorization context; not deployed or live-auth qualified. |
| N41 | Explicitly bounded research harness with testable claims, no unattended external actions. |
| N42 | Controlled experiment baseline, replay-only control, experience-trained candidate, disjoint synthetic holdout. |
| N43 | Train from verified project-owned experiences only, no automatic promotion. |
| N44 | Provenance-preserving consolidation and snapshot/recovery via N35. |
| N45 | Nexus-1 candidate: incremental weight training of existing 16,614-parameter routing network; not an LLM or media generator. |

Run `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python nexus/n36_n45/qualify.py --out /tmp/new-nexus-proof` (NumPy and Node required). For continuation of private N35 archive use continue_checkpoint.py with --archive, --handoff and --out. Never upload private state into public Git. Legacy regression phrases are retention checks rather than independent heldout samples. Candidate is retained for review regardless of outcome. Host hook accepts trusted server context only; never pass client-controlled authorization. It requires an installed N35 project and does not initiate real external authentication. No API key, browser session reuse, or remote model dispatch.

AetherStream/Pulse prototype stores content-hash lineage and per-domain feedback criteria; it does not broadcast or adjudicate evidence. Popularity is a music preference signal, not scientific proof. Future research: train Deck A/B, Living FX, Oringo, Fidelis, GodRender specialists against domain-specific evidence; Lume bounded candidate evolution, HCF authorized compute, Second Brain preservation. Keep the original research register and plan. No autonomous recursive model spawning.
