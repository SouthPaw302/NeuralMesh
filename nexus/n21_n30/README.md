# NEXUS N21–N30 — project federation candidate
Starts from N20 manifest SHA-256 f498df8272978298d7cf15c108d93b071169d04edcb691401e8c5933f130c2c6. Existing NeuralMesh scheduler, production chat, Second Brain SQLite and main remain unchanged.

| Step | Scope |
| --- | --- |
| N21 | Rerun pinned SmolLM2-135M Q4 prompt suite. Only available pretrained checkpoint; stronger comparative model qualification open. |
| N22 | Identical structured execution in sandbox/local Python and a separate process. Branch-only Actions fixture workflow; no arbitrary command dispatch through existing main-only bridge. |
| N23 | Python Brain plus server-side Node NexusClient port; chat, specialist and swarm role inputs tested. Existing hosted chat and specialist call sites not yet migrated. |
| N24 | Restored neural router proposes kind; restored affine numeric model proposes sum/Fahrenheit; exact worker verifies independent result. Not LLM swarm reasoning. |
| N25 | Independent SQLite per project and per-project copy of N20 router; configured sources, no implicit access; three synthetic project instances demonstrated. Host must authenticate caller and map project/role; these labels are not identities. |
| N26 | Content-addressed portable snapshot, digest-gated import and exact local restore. Drive backup tested via owner connector separately; unattended runner Drive synchronization not proven. |
| N27 | Explicit per-source knowledge transfer with re-verification, duplicate suppression, no transitive export; incremental project-owned router learning with replay. |
| N28 | Owner opted out of paid OpenAI API provisioning. Disabled; no OpenAI API request or credential handling. No ChatGPT session token reuse. |
| N29 | Benchmark local vs child process and verification, negative tests; hosted runner evidence separate. |
| N30 | Portable checkpoint including prior N20 source and weights, project state and local evidence; qualification remains partial until live integrations and stronger models pass. |

## Use
From repository root (Python 3.11+, NumPy 2.3.5; Node 22+):
```sh
OPENBLAS_NUM_THREADS=1 python nexus/n21_n30/qualify.py --out /tmp/nexus-evidence.json
# Restore from the portable checkpoint, not from public repository (weights not tracked):
OPENBLAS_NUM_THREADS=1 python nexus/n21_n30/qualify.py --checkpoint /path/to/n11_n20/results/checkpoint --out /tmp/nexus-restored.json --state /tmp/new-nexus-state
```

In the portable archive, use `n21_n30/qualify.py` instead. A trusted host initializes a project Brain with a verified N20 checkpoint. Python: `initialize(root, "godrender", checkpoint, allowed_sources=["neuralmesh"])`. Server Node: import NexusClient from sdk.mjs and create a client with fixed host-selected root and project; execute a typed row (id, description, kind, payload). The Node SDK invokes typed deterministic workers, not the Python learned router. No browser credentials. For runtime model-assisted typed execution, use Brain.collaborate. Host can re-export own verified experiences and pin the expected digest via a trusted channel; integrity hashes do not authenticate the source. Store the package in Drive independently of the existing canonical database; remote hosts must download and verify it using existing approved Drive access. Do not merge synthetic project records into production memory.

Existing jobs/README.md protocol binds requests to reviewed main only; do not change broker to run arbitrary branch inputs. Branch qualification reuses GitHub Actions and uses no secrets; it verifies fixture code, not private checkpoint weights. No auto-deployment or production endpoints modified. Future work: wire authenticated hosted chat and specialists to the shared SDK, add Drive worker-side storage adapters with version checks, qualify stronger models on same prompt corpus, and qualify genuinely distributed execution under owner-approved credentials.
