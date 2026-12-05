# Real-data vertical cooperation: measured results

[Run 46247664444](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46247664444); evaluator job 141298694661, concurrency audit 141298694561, acceptance job 141298779340. The [original evidence](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46247664444/artifacts/15304437012) contains metrics and candidate models. Original experiment commit f23d34c4fc5d4a088484566b413923f03815067e. Preflight 76 tests and new smoke passed, 20 successful workers with observed peak concurrency 20.

Training 1,252 labeled real digit images. Three disjoint held-out cohorts of 186, 180, 179 (545 total). Each worker saw only 3–4 of 64 input pixels.

| Method | Accuracy | Log loss |
|---|---:|---:|
| Strongest individual | 0.5100917431192661 | — |
| Mean independent predictions | 0.8550458715596331 | 1.6047432141946645 |
| Product independent predictions | 0.9155963302752294 | 0.5012203177696087 |
| Joint cooperative learning | 0.9688073394495413 | 0.14639572405750487 |

Joint learning improved overall accuracy by 5.32 percentage points and reduced aggregate log loss by 70.79% versus the strongest inference-only control. All three cohorts improved against both controls. The preregistered all-class log-loss gate failed against product fusion for digits 0, 6, 7; the other 7 improved. Aggregate, cohort and accuracy gates passed. No candidate promotion or threshold changes. This is direct evidence of useful cooperative learning on real classification data, not proof of universally improved calibration or decentralized SGD. Keep original model and all holdouts unchanged. The research implementation may be reused on fresh tasks independently of acceptance of these candidate weights.
