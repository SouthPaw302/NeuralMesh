# NEXUS N02 — specialized sandbox runners
2026-12-21 | standalone NEXUS research, no ALCHUL tasks or project data.

## Scope
Six typed deterministic worker functions share a finite batch contract
(`id`, `kind`, `payload`). One separate typed Node model specialist reuses the
verified N01 SmolLM2 bundle. They process explicitly provided inputs, emit
results or rejections, and do not spawn further tasks or invoke external
services. The deterministic executor accepts 1–4 local processes and 1–64
tasks, with bounded payloads and unique IDs. For small tasks use one process:
Python spawn overhead can outweigh parallel benefit. No tool call, shell
execution, or model-generated action is accepted as a worker kind.

This is not a persistent scheduler or general-purpose process sandbox.
Process isolation is ordinary local multiprocessing, not a separate security
boundary. It does not yet implement crash recovery, message passing, joint
neural/deterministic scheduling, or peer collaboration.

## Reproduce
From this directory (Python 3.10+):

    python test_runtime.py > evidence.json

Or run a JSON array of explicit tasks:

    python runtime.py batch.json --workers 3

Kinds and payloads:
- arithmetic: values (bounded integer array)
- text_stats: text (string)
- extract_ids: text (fixed pattern uppercase letter plus digits)
- lexical_search: query, documents (array of id/text objects; token overlap)
- tally: key, rows (category strings)
- digest: text

Receipts include input and result hashes, PID and monotonic start/end times.
The lexical worker is not semantic/vector retrieval.

For the pretrained specialist, supply a trusted N01 bundle directory and one
explicit JSON generation task. Linux x86_64, Node 24; no model downloads.

    timeout 90 node model_worker.mjs /path/to/nexus-model model-task.json
    timeout 90 node model_worker.mjs /path/to/nexus-model model-matched.json

Model worker verifies N01 weight size/hash and bundle manifest digests before
import, disables remote model loading, caps generation at 32 tokens, and uses
2 intra-op and 1 inter-op CPU threads. Model output is untrusted plain text,
not a tool invocation. A user-selected trusted bundle is required; hashing
a manifest does not itself establish dependency provenance.

## Measured evidence
Five unit tests passed; all six literal expected deterministic results matched;
four malformed/unsupported fixture tasks rejected. Twenty-four 92,000-character
text-statistics tasks had exact expected results in both modes and identical
result digests. Actual sandbox serial 102.60 ms versus parallel 250.29 ms
(three worker PIDs, peak overlap three). Parallelism was ~2.44x slower on this
small batch, including process setup. No generalized speedup is claimed.

The local model produced "A triangle has three angles." for a new generation
prompt, and "2 + 3 = 5" for the matched N01 arithmetic prompt. The second is
mathematically correct but still fails exact format. A 33-token limit was
rejected. This is execution proof, not a capable reasoning benchmark.

Matched-prompt model inference: N01 7803.16 ms, N02 492.42 ms (~15.85x observed)
with two inference threads; cold load N01 6796.47 ms vs N02 1896.05 ms.
This is a single cross-run comparison; sandbox load/conditions may vary,
and full-task latency including integrity checks was 6064.95 ms for N02.
A controlled repeated A/B experiment is needed for causal attribution.

Raw deterministic receipts: evidence.json.
Raw model receipts: model-evidence.json, model-matched-evidence.json,
model-invalid-evidence.json. Synthetic data only. No new model downloads,
GitHub runners, remote inference, or background services used in N02.

## Next
N03: bounded explicit task routing and worker-to-worker message envelopes,
with correlation IDs, schema validation, evidence and duplicate rejection.
N04: semantic memory/embedding model evaluation. Cross-session restoration
from Drive remains N09, not proven by N02.
