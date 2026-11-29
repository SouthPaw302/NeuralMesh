# Stage 7 — shared semantic representation

Build a versioned typed evidence packet (source role, node, immutable model revision/hash, input digest, native result, canonical semantic text and packet digest) and a shared normalized 384-dimensional MiniLM space. Raw hidden states from unrelated models are never averaged. Text specialist input and actual output are retained; vision uses predicted class labels only, never the fixture filename or evaluator label. Generated text is marked unverified, and sentiment confidence is not a fact probability.

Twenty first-wave workers (five Stage 6 families, four each) execute actual pinned CPU inference and publish packets. Four independent second-wave MiniLM readers each receive all 20 packets, validate their provenance, encode their canonical text, and retrieve five distinct natural-language queries over the complete unfiltered corpus. Each reader receives different queries; no target map is used by readers. Embedding-origin packets also contain their original normalized vectors; consumers re-encode the exact native input and require cosine >= 0.999. The shared space is an explicit text-mediated adapter, not learned cross-modal latent alignment.

Independent evaluator checks all 20 producers and four consumers, exact packet hashes and source identity, corpus digest, model lock, 384-dimensional finite unit vectors, deterministic ranking by recomputed cosine, original embedding round-trip, and 20 query receipts. Acceptance: >=14/20 top-1, >=16/20 top-3, at least 3/4 top-3 for each source family, and all four consumers validate all 20 packets. Report actual overlap of first-wave jobs, not assumed concurrency. Query/target fixtures are fixed in source before execution; this is an integration benchmark, not a blind external retrieval evaluation. No tuning on failed query results; engineering fixes may be rerun. No external inference API, no checkpoint promotion, no real-time mesh claims. Stage 8 is dynamic routing, not included here.

## Verified results — 2026-11-29

[Acceptance run 46251425230](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46251425230), commit f6de7021e1ec40d2352e13ec5fb6a0e5ef42ceb8. All 26 jobs succeeded; all twenty producers physically overlapped. Four readers independently indexed all twenty packets (80 validated deliveries), in the same normalized 384-dimensional MiniLM space.

| Source family | Correct top-1 | Correct top-3 |
|---|---:|---:|
| Embedding | 4/4 | 4/4 |
| Sentiment | 4/4 | 4/4 |
| Entities | 4/4 | 4/4 |
| Generation | 4/4 | 4/4 |
| Vision | 4/4 | 4/4 |
| Total | 20/20 | 20/20 |

Corpus digest: 6bf8a9b1752b316f0b509ae2e2bdce8913f74d3eac18f8a0ddb0302ca6a0030c. All readers passed the original embedding round-trip threshold (cosine >=0.999). Original [run 46251277391](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46251277391) failed the round-trip check using batched quantized encoding; singleton encoding fixed reproducibility without altering fixtures or acceptance thresholds. First run peak concurrency was 19; final run measured 20.

This proves text-mediated semantic packet interoperability and retrieval on twenty fixed integration queries, not generalized multimodal reasoning, learned alignment of raw hidden states, or decentralized joint learning. Generated claims remain unverified. Stage 8 can consume the verified packet/index contract to learn task-dependent routing on fresh examples. Previous checkpoints and Stage 6 model lock unchanged.
