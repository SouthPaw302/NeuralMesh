# AS01: Antigravity-style swarm engineering qualification

Dec 29, 2026. Independent local CPU experiment (synthetic messages, deterministic/mock workers only). No provider inference, credentials, GitHub runner, deployment, or production change. Baseline is the actual Nexus AB01 mailbox source, commit 525f3dd3050a42402455f24442588f10e1c2c56a, verified through actual loopback HTTP MCP; full Nexus model-vault restoration was not part of this test.

## Pinned inputs
- [SunkenCost/antigravity-swarm](https://github.com/SunkenCost/antigravity-swarm/tree/493b917a1dc8525898e7c43a41e8300497176689) 493b917a1dc8525898e7c43a41e8300497176689, MIT, Node/TS.
- [Monologue815/agent-swarm](https://github.com/Monologue815/agent-swarm/tree/a0e468097b01c4274dd9f0b634ea43bf6b30a6a5) a0e468097b01c4274dd9f0b634ea43bf6b30a6a5, MIT, Python 1.4.0.
- Node 24.24.0 and Python 3.12.16. Fresh npm ci with scripts disabled; isolated HOME, no model API keys. Python standard library.
- These are independent implementations, not Google's proprietary runtime.

## Results
| Test | TypeScript | Python | Nexus AB01 |
|---|---:|---:|---:|
| Existing tests | 9/9 (actual tsc build) | 82/82 (25+53+4) | 10/10 HTTP MCP |
| Single writer, 240 unique seq, 3 trials | 240/240 each | 240/240 each | 240/240 each |
| Four independent writer instances, 240 posts per trial | 143,170,170 unique seq (all 240 payloads persisted) | 240/240 each | 240/240 each |
| Single-writer wall range | 158–292 ms | 20–50 ms | 43–95 ms |
| Four-writer wall range | 288–388 ms | 56–85 ms | 242–392 ms |
| Single-writer median operation across trials | 0.524 ms | 0.056 ms | 0.210 ms |
| Four-writer median operation across trials | 0.876 ms | 0.123 ms | 0.260 ms |

Wall times include opening independent store/worker startup, different semantics and Python OS threads vs Node worker threads. Do not infer raw throughput superiority from this comparison. AB01 computes digests and receipts and enforces nonce uniqueness; other paths do not do equivalent work. Three repeats, shared sandbox load, not a formal performance confidence interval.

## Boundary findings
- TS JSONL allocates sequence from read head then appends without a shared transaction. Duplicate seqs reproducible 3/3 independent-engine writer runs; this is not a failure of a *single* serialized HTTP engine. Unauthenticated synthetic local HTTP write returned 200; sender identity is caller-selected, not bound to authentication. Same request ID across different senders with different content returned the first seq, silently treating it as duplicate.
- TS in-process wake 5/5 (0.81–1.40 ms post-to-return). Separate engine instances sharing the same directory: 0/5 wakes within 250 ms, despite messages persisted; in-memory wake mechanism doesn't notify the other instance. Centralize it or implement durable notification/cursor checks.
- Python SQLite WAL handles 16 writer/4 waiter upstream stress test, DAG dependencies, worktree pipeline, verifier, checkpoints, fake worker and external process. Independent store wake 5/5 around 131 ms using default 150 ms polling; real worker model not tested.
- Python auth enabled rejects absent token (401), but one shared bearer can submit as synthetic worker and coordinator via caller header (both 200); no per-agent credential binding. Repeat identical post resulted in distinct seqs; no transport idempotency in tested store path. Do not expose it as a cross-agent public control plane without additional authenticated identity/authorization and retry protections.
- Nexus baseline retains explicit per-peer credentials, validated reply lineage, scoped inbox, sender-scoped nonce/digest conflict rejection, durable ack, and restart persistence; tests 10/10 including unauthenticated rejection. It lacks built-in swarm task DAG and event-driven worker wake in this baseline.

## Recommendation
Keep Nexus messageboard as authoritative transport. Evaluate Python-style transactional task DAG, isolated worktrees and verifier gates, durable leases, checkpoint/recovery and event driven wake with an explicit polling fallback; borrow concepts rather than adopt whole packages. Keep model routing separate. Use signed receipts with authenticated peers and idempotent task assignment. No production promotion.

## Reproduce
In a new temporary research workspace, clone pinned TS and Python repositories to ts and py; make a second copy of TS into ts-build, run npm ci --ignore-scripts and npm test there. Clone NeuralMesh pinned baseline into sibling gemini-restore directory. Put four qualification scripts at workspace root. Run node qualification-node.mjs, PYTHONPATH=./py python qualification-python.py, node boundary-wake.mjs, PYTHONPATH=./py python boundary-python.py; repeat three times. First run used Node stripTypeScriptTypes transform equivalent JS before actual tsc install; subsequent runs used tsc build. All tested inputs synthetic. Never run untrusted provider adapters against real credentials. Results retain raw local timing and counts.
