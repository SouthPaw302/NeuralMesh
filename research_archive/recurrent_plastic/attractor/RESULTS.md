# AT01 — Attractor TRM-DEQ bounded CPU qualification

**Engineering passed. Scientific improvement not established. No promotion.**

Sources: [Solve the Loop, arXiv:2605.12466](https://arxiv.org/abs/2605.12466); [official MIT-licensed author source](https://github.com/jacobfa/Attractor) pinned fcf045f9fb9d458f9e1574bd4036cd2fb63b3697. The 27M-parameter paper claims 91.4% Sudoku-Extreme; this test is a substantially smaller, distinct 4×4 Sudoku pilot, not a paper replication. Used unmodified upstream `TRMDEQ_Inner` with Anderson solving and one phantom-gradient iterate, and `TinyRecursiveReasoningModel_ACTV1_Inner` with fixed depths 5 and 1. Unlike pure implicit differentiation, the upstream puzzle code chooses truncated phantom-gradient backpropagation. No ACT outer-loop training, no puzzle-ID embeddings, no pretrained weights. Fixed 200 updates, batch 24, 29,058 parameters per arm. 3 paired seeds (17, 29, 43); model initialization and sampled batches paired. CPU Torch 2.7.1+cpu; thread cap 2.

Dataset: enumerated 288 distinct valid boards, randomized split of 192 training, 32 validation, 64 holdout target boards; 576/64/128 uniquely solvable puzzles, respectively. Data SHA256 9b16d0cfb21a2c34dbe915759d8908e9a89348aba822f60d1ab9a7db1b7bdc40. No retuning or repeated training after holdout exposure. Exhaustive deterministic resolver can solve all these examples by construction; learning experiment does not claim a neural advantage over it.

| Arm | Exact pooled 384 predictions | Hidden-cell accuracy, mean 3 seeds | Givens retained | Mean inference ms/puzzle | Mean training seconds |
|---|---:|---:|---:|---:|---:|
| Attractor DEQ | 1/384 (0.26%) | 49.25% | 100% | 0.672 | 5.44 |
| Fixed-depth 5 | 0/384 | 49.79% | 100% | 0.305 | 9.52 |
| Fixed-depth 1 | 0/384 | 49.28% | 100% | 0.181 | 2.25 |

The 384 predictions correspond to 128 identical holdout puzzles per seed; not 384 independent unique puzzles. DEQ solved a single board in one seed; no robust superiority. All 18 heldout minibatches reached the 5-step solver cap, and none converged to the preregistered 0.01 relative residual tolerance. Residuals ranged 0.1197–0.2157. No equilibrium benefit established. Timing is request wall time under shared CPU contention, fixed5 gradients span all inner iterations, DEQ has one phantom-gradient update following up to five solver calls, so comparisons are parameter- and optimizer-step-matched, not exact FLOP matched. This narrowly qualifies implementation and exposes severe underlearning; it cannot establish or disprove the published 27M method's performance. No persistent cross-session self-learning claim.

Native Nexus job RL-attractor-7d36e34d13, anchor 468476a00773681e7eb286ca54468ab7142d245a990de2fcf735b7c814f38253; process exit 0, 61.66 seconds. All nine weights and raw metrics produced. Preregister commit bb113cf5a0a144c09bea3da04aa24f84ffc90152. Complete results in `results.json`, protocol in `protocol.json`, source hashes in `source-manifest.json`.
