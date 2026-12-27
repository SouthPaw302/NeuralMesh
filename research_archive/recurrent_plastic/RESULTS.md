# RL01–RL03: recurrent/plastic independent CPU experiments
**Engineering: PASS. Scientific benefit: not established. Research only.**

Nexus restored the exact prior GS20 experiment from its checksum-verified checkpoint and executed a native job before launching three registered ExperimentLab backend jobs. Preregistered source commit bb113cf5a0a144c09bea3da04aa24f84ffc90152. All three jobs returned exit 0. All 23 trained checkpoints and outputs match the native artifact manifests. Native receipt IDs and final snapshot in RL-FINAL-AUDIT.json. No GitHub Actions, GPUs or production modifications. Each arm capped at two CPU threads. Shared host timings are descriptive, not hardware-independent.

## RL01 — Tiny Recursive Model (TRM)
Official MIT upstream c01103738605ba39d1430519b1ee0c62f4c707f8, genuine inner architecture (58,754 parameters, fixed deep supervision; not published ACT training). Three seeds, 2,048 train / 512 independent in-distribution / 512 longer-hop holdout samples each. Six trained arms; 576 optimizer updates and 1,728 shared block calls per arm. Same architecture and budget, contrasting carrying state between three outer steps with resetting it.

| Arm | IID correct / 1536 | Longer chain correct / 1536 |
|---|---:|---:|
| Recurrent | 179 (11.65%) | 209 (13.61%) |
| Reset control | 182 (11.85%) | 203 (13.22%) |

Eight-class chance is 12.5%. Depth 1/2/3 recurrent IID scores 11.72/11.98/11.65%, OOD 13.93/13.09/13.61%; losses remain around log(8). Native execution 96.34s. No useful learning or recursive advantage at this budget. This is not a replication of the paper's ARC experiment.

## RL02 — Plastic Continuous Thought Machine
Official Sakana source bbd20a0cefab40398e27b8118ecd2ed92d5729c0; no license found at pinned revision, source not redistributed. Actual upstream recurrent cells in an original harness. Four arms × two seeds, 220 batches of 32 episodes per arm. Held-out label-permutation pairs disjoint from train; 512 held-out episodes total per arm (6,144 labeled queries). The fast-weight ablation uses the same trained checkpoint.

| Arm | Parameters | Mean accuracy | First association retention |
|---|---:|---:|---:|
| Plastic CTM | 3,101 | 24.63% | 24.80% |
| Same, fast feedback off | 3,101 | 25.63% | see audit |
| CTM | 3,173 | 23.70% | see audit |
| Plastic RNN | 2,725 | 23.13% | see audit |
| RNN | 2,756 | 23.26% | see audit |

Chance 25%; loss around log(4). No robust novel association learning; no advantage for fast feedback. Native execution 83.70s. This tests within-episode adaptive state, not permanent weight updates across sessions. CMM not tested. Training epochs at larger scale, positive learning controls and fresh holdouts are needed before judging the architecture itself.

## RL03 — Attractor TRM-DEQ
Official MIT author source fcf045f9fb9d458f9e1574bd4036cd2fb63b3697, actual Anderson solver and phantom gradient vs fixed depth 5/1. 29,058 parameters each. Three paired seeds, 200 steps per arm, 9 trained arms. 128 uniquely solvable 4×4 puzzles evaluated per arm/seed (same holdout across seeds; 384 predictions). Exact targets disjoint by board. 

| Arm | Exact boards | Missing-cell accuracy | Mean ms/puzzle |
|---|---:|---:|---:|
| Attractor DEQ | 1/384 | 49.25% | 0.672 |
| Fixed depth 5 | 0/384 | 49.79% | 0.305 |
| Fixed depth 1 | 0/384 | 49.28% | 0.181 |

DEQ hit 5-step cap on 18/18 holdout batches, zero convergence at .01 tolerance, residual .1197–.2157. Given clues retained. Fixed comparator matches parameters/updates, not FLOPs. Native execution 61.66s. No convergence advantage established; exact deterministic solver would score 100% by construction.

## Conclusions
These independent CPU engineering pilots all ran correctly, but all three underlearned their supervised tasks. Do not claim the published model-scale results were replicated or disproven. Next research, if requested: separate developmental learnability check with simple variable-binding, then a preregistered train-budget ladder on new independent tasks and held-out longer sequences; measure the effect of within-episode plasticity vs genuine durable adaptation, matching training budget and preserving older skills. Consider open pretrained checkpoints only after verified license and CPU compatibility. Keep this run frozen, no production change.
