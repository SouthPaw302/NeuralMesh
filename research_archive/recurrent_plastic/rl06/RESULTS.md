# RL06 — Learnability and fixed-point CPU budget ladder

**Engineering PASS; positive-control learnability PASS; comparative attractor signal FAIL. No promotion.**

The model is the actual earlier licensed upstream implementation pinned fcf045f9fb9d458f9e1574bd4036cd2fb63b3697 ([author repo](https://github.com/jacobfa/Attractor), MIT; [paper](https://arxiv.org/abs/2605.12466)). All models use 29,058 trainable parameters; 2 paired training seeds (71,83); distinct 4×4 Latin square task, excluding every earlier RL03 4×4 Sudoku solution board. Heldout target grids 64, training 192, validation 32, independently verified disjoint. The complete 576-grid exact Latin-square oracle checks unique solution for every puzzle, so the deterministic solution ceiling is 100% by design. Four strata: identities (16 clues), easy (15 clues), medium (12 clues), hard (8–10 clues). Each stratum has 128 holdout puzzles per seed. Optimizer step budgets 200, 600, 1200; every checkpoint frozen before evaluation. The model uses truncated phantom gradients in the official puzzle code, not exact implicit differentiation. No persistent cross-session self-learning tested.

## Heldout exact-board accuracy (%)

| Updates | Arm | Identity | Easy | Medium | Hard |
|---:|---|---:|---:|---:|---:|
|200|DEQ|100|87.11|5.47|0.00|
|200|Fixed5|100|80.47|3.12|0.00|
|200|Fixed1|100|93.75|5.86|0.00|
|600|DEQ|100|94.14|12.50|0.00|
|600|Fixed5|100|94.14|17.19|0.39|
|600|Fixed1|100|97.27|16.02|0.39|
|1200|DEQ|100|95.70|19.92|0.39|
|1200|Fixed5|100|94.92|26.56|1.95|
|1200|Fixed1|100|97.27|28.12|0.78|

At 1200 updates, all arms individually passed the positive-control threshold in both seeds; all show medium-stratum improvement over training budgets. Hard-solution totals at 1200: DEQ 1/256; Fixed5 5/256; Fixed1 2/256. These pooled predictions use the same 128 holdout puzzles twice, not 256 distinct puzzles. Hard missing-cell accuracy 54.72%,57.70%,55.96%, respectively. DEQ did not win either seed on hard tasks, pooled exact gain against Fixed5 -1.5625 percentage points (preregistered criterion +5 pp and wins in both seeds). Hence comparative signal fails.

DEQ hard batches at 200/600/1200: 0/12, 0/12, 0/12 converged, all hit 5-iteration cap; residual at 1200 between .1884 and .2406 versus .01 tolerance. Mean hard-request wall latency at 1200: .344ms/puzzle DEQ, .252ms Fixed5, .093ms Fixed1; training cumulative mean 28.99s,47.68s,17.81s. Shared CPU timing is approximate. Parameter and optimizer-update matching is not FLOP matching; fixed5 gradients span five inner applications whereas DEQ follows solver calls with one gradient application.

## Receipts and interpretation

Native ExperimentLab RL-rl06-5643a206ac, anchor b1aeddcd4cc8e5a2eff7f4dbfccad7d7d9e48cc9b67f351adf79732aa1128eb1, exit 0, 201.76s elapsed, prereg commit 94d03165eb89b83a8cf810ca7441c46e440d074c. All 18 weights, logs, data and metrics retained. AUDIT.json verifies checkpoints and all unique solutions. Full raw metrics in results.json.

The previous tiny model's poor result could reflect insufficient training, too-hard puzzles, or unstable convergence; this follow-up isolates learnability on simpler positives but does not qualify a DEQ benefit even after a sixfold update-budget increase. Hard exact accuracy remains poor for all arms, so no claim for more general reasoning or disproof of the original 27M Sudoku-Extreme result. No rerun, tuning, or production changes.
