# I41–I50 — Pulse Network (AetherStream)
Extends N45 lineage and I21–I40 host/brain infrastructure. A pulse is an immutable content-addressed artifact with directional visibility, ordered parents, domain, operation, and reproducible metrics. This is an opt-in local host module, not an autonomous broadcast service.

| Step | Implementation |
|---|---|
| I41 | Typed pulse envelope: existing N45 lineage, artifact content, explicit audience and ancestry. |
| I42 | Durable SQLite append-only event journal with hash chain and bounded replay. |
| I43 | Domain subscriptions and directed feeds, using I25 grants without transitive disclosure. |
| I44 | Real deterministic vector gain/reverse/blend and text append, independent derivation replay. |
| I45 | Authenticated PulseHost extension of I21 request/nonce/role checks, explicit opt-in. |
| I46 | One bounded preference vote per authorized reviewing repository, same fixed independent panel across siblings. |
| I47 | Aggregate ranking only after full panel, ties abstain; no activation. |
| I48 | Operator-triggered next generation and two-parent remix; deterministic metric packet into existing project brain. |
| I49 | Anchored journal restore, original and evolved PCM WAV byte reproduction and brain snapshot restoration. |
| I50 | Regression and two-runner qualification, consolidated GitHub and Drive checkpoint. |

## Host operation
Use `PulseHost(root, existing_I21_policy, existing_keys, pulse_policy)` in an already authenticated trusted host, with the existing signed envelope and op `pulse`, args `{action,body}`. The base Host gains only an overridable operations allowlist; its default operations are unchanged. Existing principal/repository role and explicit op grants still apply. The host-owned pulse policy lists canonical onboarded repos, directional exchange grants (subset of existing I25 host grants), and a fixed independent reviewer panel. The adapter is an in-process Python interface; no existing NeuralMesh UI, Node adapter, deployment, or main change. The host must provision a live trusted binding and keys; no auth token reuse or OpenAI call. Do not expose the raw Network class or its SQLite state to clients.

Actions: subscribe, feed, read, publish, remix, vote, consensus, metric. Chat can read/subscribe; specialist/swarm can write when the signed request grant permits pulse. Model output must never supply identity, policy, path or credentials. A new policy epoch requires explicit migration; no automatic grant revocation or log compaction. Journal has 128 events, each body at most 100 KB, generations at most 8, at most two parents. Parent visibility is enforced on every derived audience. An independent trusted host must pin the checkpoint hash; hashes are not signatures. Whole journal export is host-private, not a project feed; contains all scoped artifacts and votes. Host replay nonce DB is intentionally not restored with journal and keys must rotate after host rollback.

Music PCM vector is mono signed 16-bit, 8 kHz, max 8192 samples. Media, science and math may carry vectors or text; software text only. No image generation, scientific validation, arbitrary code execution, streaming transport or automatic publishing. Subjective preference votes only for music/media; total scores select a candidate only with a complete fixed panel, ties do not select. Repository identities are not proof of independent humans; real human engagement/sybil resistance remain unqualified. Objective metric packet verifies a computed amplitude threshold separately from preference; no model weight changes or learning from votes. The experiment is deterministic and uses fixture project identities and scripted reviewer scores, not real popularity. Audio is original generated tones and actual transformations, not a full song.

## Qualification
```sh
OPENBLAS_NUM_THREADS=1 python nexus/integration_41_50/qualify.py prepare --out /tmp/i50-proof
OPENBLAS_NUM_THREADS=1 python nexus/integration_41_50/qualify.py consume --folder /tmp/i50-proof --out /tmp/i50-restored
```
CI only uploads fixture artifacts. Existing I30 and I40 regressions precede I50. No automatic model promotion. OpenAI stays disabled.

`metadata_probe.py --refs REFS.json --out NEW_DIR` exercises a separate trusted local signed host using operator-observed actual branch references for LibertyDJ, GodRender and NeuralMesh. It publishes the LibertyDJ reference, appends GodRender's ref and delivers the result to NeuralMesh's feed. No actual remote agent or repository writes, and no real popularity data. The repository refs must be verified by the operator's authorized connector before running; the script checks shape, not source authenticity.
