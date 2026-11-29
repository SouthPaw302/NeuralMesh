# Stage 5 — Cooperative learning capability

The objective of effective collective learning is demonstrated: independent workers supply complementary observations, and the jointly learned classifier outperforms inference-only combinations. This is an optional research sidecar, not a new default model. No experimental candidate weights have been promoted.

## Verified evidence

| Experiment | Result | Run |
|---|---|---|
| Aligned sufficient statistics | 4.23% lower aggregate MSE than matched local learning | [46246488113](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46246488113) |
| Multiview regression | 57.92% lower aggregate MSE than independent ensemble | [46247108170](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46247108170) |
| Conditional specialists | 70.14% lower aggregate MSE than independent ensemble | [46247392574](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46247392574) |
| Real handwritten digits | 96.88% accuracy vs 91.56% strongest inference-only fusion and 51.01% best individual; 70.79% lower aggregate log loss | [46247664444](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46247664444) |

Real-data run: 20 successful, actually overlapping GitHub workers, 1,252 training examples and three disjoint held-out cohorts totaling 545 images. Each node received 3–4 of 64 pixels. Every cohort improved on both inference-only baselines. Joint fitting is centralized over aligned distributed observations; decentralized SGD is not demonstrated.

All four trials failed at least one strict per-regime or per-class no-regression criterion. In the real-data trial, class log loss for digits 0, 6, 7 was worse than product fusion even though aggregate log loss and overall accuracy improved. The original trial decisions stand; no thresholds were altered. The implementation is usable as a research capability on new data, not an accepted replacement for protected checkpoints.

## Reuse

Install optional pinned CPU dependencies: `python -m pip install -r requirements-cooperative.txt`.
Smoke test without evaluating held-out samples: `python -m neural_mesh.cooperative_real_data selftest`.

The source exposes `fit` and `predict` for aligned feature matrices and ten-class labels. `worker` and `evaluate` reproduce the fixed digits experiment; do not tune on or repeatedly evaluate its exposed holdouts. The original [protocol](https://github.com/SouthPaw302/NeuralMesh/blob/research/cooperative-real-data/docs/COOPERATIVE_REAL_DATA_PROTOCOL.md), [results](https://github.com/SouthPaw302/NeuralMesh/blob/research/cooperative-real-data/docs/COOPERATIVE_REAL_DATA_RESULTS.md) and [workflow](https://github.com/SouthPaw302/NeuralMesh/blob/research/cooperative-real-data/.github/workflows/cooperative-real-data.yml) remain on their original branch.

Next research direction: compact pretrained models and shared semantic interfaces, evaluated on fresh tasks. No continuous workflow and no automatic promotion.
