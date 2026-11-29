# Multiview trial — measured results

[GitHub run 46247108170](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46247108170); evaluator job 141296839837. 76 tests and smoke passed; 20 workers succeeded; peak overlap 16. Candidate not promoted.

| Arm | MSE |
|---|---:|
| Independent | 0.03499863523026159 |
| Inference-only | 0.03756131045615579 |
| Joint learning | 0.014728251163061331 |

All three held-out seeds improved against both controls. Aggregate MSE decreased 57.92% versus independent and 60.79% versus inference-only. Four of five regimes improved but linear regressed (0.003347419336745999 to 0.008102427736667858); scientific gate failed. Independent model weights are retained. This confirms cooperative training adds value beyond inference-only fusion, but does not establish no-regression acceptance. Do not retune or reevaluate on these holdouts.

[Original evidence artifact](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46247108170/artifacts/15305075020).
