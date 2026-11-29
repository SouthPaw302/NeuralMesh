# Stage 11 — operational runtime

Preserve all V1 tests and snapshots. Runtime accepts caller-supplied JSON tasks (1–4 clauses) with natural-language instructions and text, image bytes, or explicit role-scoped recall. No benchmark tasks or truth loaded in runtime. Existing MiniLM centroid router, pinned specialists, semantic evidence and hash-chain memory reused. Scope is the five registered model families, bounded local inference and retrieval; no arbitrary code or tool execution. Image inputs are caller-supplied base64 PNG/JPEG, limited in bytes and dimensions. Generation outputs remain unverified. API binds loopback, requires bearer token, and accepts bounded JSON; no public deployment. CLI and library available.

Use Node 22+ SQLite with a single atomic state transaction covering queue transitions and memory append. Idempotent client task IDs, conflicting submissions rejected, bounded pending queue, lease tokens and expiry, max two deliveries, stale results rejected, atomic finalize, failed jobs do not append memory. SQLite serializes writers; workers run outside transactions. A dispatched ticket carries the snapshot root and immutable memory for recall. Append verified task episodes to current state without rewriting prior records; a worker's recall is snapshot-isolated. Exact repeat completion is idempotent. State is local by default; only explicitly public benchmark proof is exported to Git. Hash chains require trusted roots, not signatures.

Acceptance: 20 fresh API-submitted tasks through 20 independent worker jobs, five families covered, all selected routes/behavior checks correct on fixed integration examples, caller-supplied image used, all accepted receipts committed once. API auth, malformed input, duplicate/conflict, lease expiration and stale token, capacity, failed task/no append checks. Fresh separate run restores exported 90-record state (70 prior + 20 episodes), submits an additional task by CLI that recalls a new episode, persists 91 records. No hardcoded record count in runtime; exact counts only in evaluator. Legacy 76 tests pass. Tests use only public synthetic inputs; do not publish arbitrary user submissions. The GitHub experiment is finite; the local service does not automatically dispatch cloud jobs or run permanently.

## Verified results

- [Runtime acceptance run 46255269164](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46255269164): all 24 jobs passed. Twenty HTTP-submitted tasks completed with correct routes and behavioral checks, including caller-supplied PNG images. All eight intake and lease checks and duplicate-completion test passed. Peak measured overlap was 14 workers, not 20.
- [Separate restoration run 46255514563](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46255514563): both jobs passed. Restored 90 records from the committed export, submitted a follow-up task, retrieved the new observation runtime:live-00:0, appended the 91st record, and preserved the previous 90. All 76 legacy regression tests passed.
- [Initial runtime proof](../embedded/memory/runtime-metrics.json), [restore proof](../embedded/memory/runtime-restore-metrics.json), [latest public state](../embedded/memory/runtime-state-v2.json).
- Latest memory root: ee88b540b3211fff160596d48aba9cbbf0069e676e37e393e69f60f216376a3f.

## Local operation

From the repository's embedded directory, use Node 22.13+ with SQLite support, Python with huggingface_hub 0.34.4 (and scikit-image 0.25.2 if downloading vision weights), and install dependencies via npm install --no-audit --no-fund --onnxruntime-node-install-cuda=skip.

Initialize: `node runtime-cli.mjs init local.db`. This imports the V1 snapshot. Alternatively, use restore with an explicitly chosen exported state and a new database.

Set NEURALMESH_TOKEN to a secret of at least 24 characters. Serve: `node runtime-cli.mjs serve local.db 8765`. Submit POST /tasks with Authorization: Bearer TOKEN and JSON body, e.g. {"id":"my-task","clauses":[{"instruction":"Classify the sentiment of this review","text":"I loved this product."}]}. GET /tasks/my-task returns its status and completed results. GET /health returns state metadata.

In a second terminal, set RUNTIME_FETCH_MODELS=1 if model downloads are needed, then `node runtime-cli.mjs run-one local.db`. This processes a single queued task. Repeat as needed. For a quiescent export, use `node runtime-cli.mjs export local.db local-state.json`. Do not commit private databases, tickets, or exports.

Limitations: local loopback API only, five pinned specialists, up to four clauses, capacity 20 pending/leased jobs, two deliveries, explicit role-scoped recall. The cloud proof dispatches a finite benchmark batch; the local API does not automatically launch GitHub jobs. No production multi-tenant deployment, external tools, unrestricted planning, or full fault-tolerant service. The SQLite state is a JSON document and has not been load-tested at large scale. Generated text is not independently fact-verified. Stage 12 should expand the model catalog while retaining the runtime and V1 baselines.
