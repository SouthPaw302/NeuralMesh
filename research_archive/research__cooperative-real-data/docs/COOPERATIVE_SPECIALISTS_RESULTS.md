# Conditional specialist trial — measured results

[Run 46247392574](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46247392574); evaluator job 141297666975; audit job 141297666980; acceptance job 141297728108. All 76 regression tests and the new smoke passed. 20/20 worker successes and 20 actual overlapping jobs.

| Arm | MSE |
|---|---:|
| Independent | 0.029629767076374422 |
| Inference-only | 0.032905949670387125 |
| Cooperative | 0.00884728711479813 |

Aggregate error reduced 70.14% versus independent and 73.11% versus inference-only. All three fresh seeds improved; accelerating, jerk, turning and bounce improved versus both controls. Linear regressed (0.004091120685500595 independent, 0.0038970678697618335 inference-only, 0.004390403305685343 cooperative). The preregistered acceptance failed; no promotion or retuning. All historical checkpoints remain unchanged. This is evidence of useful cooperation but not no-regression on this motion task. 
