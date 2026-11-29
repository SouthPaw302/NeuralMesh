# Stage 5: measured cooperative sufficient-statistics experiment

Source: [run 46246488113](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46246488113), original commit 04add3dcbccb3117416dba93c774ed4f94cdba84. Evaluator job 141294943371, audit 141294943378, acceptance 141294992661. [Evidence artifact](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46246488113/artifacts/15304745436).

Preflight and all 20 workers succeeded. Actual peak overlap was 12; the concurrency gate failed. The evaluator succeeded and published all metrics, but scientific acceptance failed.

| Method | MSE | Best individual MSE |
|---|---:|---:|
| Base | 0.035100549757886894 | 0.05396235356526403 |
| Matched independent | 0.03357976663270417 | 0.05009746491779562 |
| Cooperative | 0.0321605262200468 | 0.050504097530070145 |

Cooperative ensemble improved aggregate MSE by 4.23% over matched independent and by 8.38% over base. All three held-out seeds improved against matched independent. The cooperative ensemble beat its own best individual, but its best individual did not beat the matched control's best individual.

| Regime | Matched independent | Cooperative |
|---|---:|---:|
| Linear | 0.004225610395279638 | 0.00337669484409594 |
| Accelerating | 0.04223167598785161 | 0.03903180274286668 |
| Jerk | 0.0821590583409273 | 0.07897946648511169 |
| Turning | 0.017669635954895693 | 0.017331122979538333 |
| Bounce | 0.02161285248456661 | 0.02208354404862138 |

Three of four preregistered scientific gates passed; bounce regressed 2.18%. STOP under the existing protocol. Candidate remains research-only, no promotion, no threshold edits or repeated holdout evaluation. The earlier sparse20 experiment used a different predictor/error convention, so absolute MSE is not directly comparable. This new result supports aggregate benefit from aligned sufficient statistics on this synthetic task, not general collective intelligence or preservation of a historical parent. Distinct future research may investigate heterogeneous local domain/sensor differences, with a new preregistered protocol and fresh holdouts. No rerun was required to obtain these results.
