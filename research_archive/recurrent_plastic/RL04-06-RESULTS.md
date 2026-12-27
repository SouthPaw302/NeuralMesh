# RL04–RL06: positive learnability and training-budget ladders

**Engineering PASS — 18 independent training trajectories, 54 trained checkpoints, three native jobs.** All parent receipts restored from the verified previous checkpoint, all output hashes matched native manifests, and the new checkpoint passed restoration archive integrity checks. Preregistration 94d03165eb89b83a8cf810ca7441c46e440d074c; old RL01–03 remain frozen. No GitHub Actions, no production changes and no promotion. These three distinct tasks are not a cross-architecture leaderboard.

## RL04 — Tiny Recursive Model (TRM)
Official upstream inner architecture (58,754 parameters) retained. Two paired seeds, 198/600/1,200 updates (same deep supervision and block calls). Train/development/held-out permutation maps disjoint within seed. All training preceded evaluation of the saved holdouts. Uniform chance 12.5%; longer cyclic-chain exclusion chance 14.29%. Fresh heldout scores (512 predictions per task, arm, rung):

| Updates | Arm | Direct lookup | Variable one-hop | Two-hop | OOD longer |
|---:|---|---:|---:|---:|---:|
|198|Recurrent|99.02%|12.70%|13.09%|12.70%|
|198|Reset|100%|11.72%|12.70%|11.91%|
|600|Recurrent|99.80%|27.15%|13.67%|9.96%|
|600|Reset|100%|27.15%|11.33%|9.57%|
|1200|Recurrent|100%|25.00%|14.06%|10.94%|
|1200|Reset|100%|27.34%|14.06%|10.16%|

Direct positive control passed and variable one-hop learns partly. Multi-hop and unseen transfers remain unreliable even after increased compute; no consistent benefit from outer recursion. Both controls retain shared inner recurrent blocks; reset isolates outer latent-state persistence only. Mean cumulative train time at 1200: 39.0s recurrent versus 33.95s reset. Native job RL-rl04-3056ea0a89.

## RL05 — Plastic CTM / plastic RNN
Actual pinned Sakana cells. Newly generated binary variable-binding episodes with independent random mappings, repeated support, retention after an intervening task, zero label leakage on queries, heldout counterbalanced label flips. Two fresh seeds, 200/600/1,200 matched optimizer steps and batch sizes. Test state reset each episode, no claim of durable online weight learning. Mean association accuracy across paired seeds:

| Arm | Params | 200 | 600 | 1200 | 1200 no plastic feedback | Mean train s at 1200 |
|---|---:|---:|---:|---:|---:|---:|---:|
|Plastic CTM|2955|91.37%|92.42%|100%|50.00%|63.01|
|Ordinary CTM|2979|50.33%|50.00%|57.16%|—|47.50|
|Plastic RNN|2531|77.41%|100%|100%|55.18%|18.75|
|Ordinary RNN|2496|84.77%|100%|100%|—|7.48|

Support-copy and oracle 100%. Chance 50%. Both Plastic CTM seeds solve all association/retention/flip cases at 1200 and ablate to 50%, showing causal use of fast-weight feedback. CTM relative plasticity gate passed both seeds. Plastic RNN positive learnability gate passes, but its comparative plasticity gate fails because ordinary RNN matches it. Ordinary RNN also passes positive gate; approximately 8.4x faster training than Plastic CTM on this task, with lower parameter count. Mean test wall time per heldout batch suite 0.272s Plastic CTM vs 0.086s ordinary RNN, descriptive shared-host timing. Results show plasticity helps CTM relative to itself, not universal architectural superiority or durable acquisition. Native job RL-rl05-9ed2d84357.

## RL06 — Attractor equilibrium model
Official pinned TRM-DEQ 29,058 parameters vs fixed depths 5/1 at matched update and parameter budgets (not exact FLOPs). 4x4 Latin square boards explicitly exclude RL03 Sudoku solutions. Unique solution verified against all 576 Latin grids; 192/32/64 disjoint target groups. Two paired seeds. All positive controls passed at 1200. Exact heldout score at 1200:

| Arm | Identity | Easy | Medium | Hard (256 predictions) |
|---|---:|---:|---:|---:|
|DEQ|100%|95.70%|19.92%|1/256 (0.39%)|
|Fixed5|100%|94.92%|26.56%|5/256 (1.95%)|
|Fixed1|100%|97.27%|28.12%|2/256 (0.78%)|

Medium difficulty improves with budget for all. DEQ hard solver hits five-iteration cap, zero hard batch convergence at each rung, residual .1884–.2406 at 1200 (tol .01). Hard exact gain -1.56pp vs fixed5; no paired wins, comparative gate fails. Deterministic enumeration oracle solves all puzzles. Native job RL-rl06-5643a206ac.

## Result and next research
The positive controls show the learning pipeline works. The plastic CTM's within-episode fast weights account for its new association capability in this task; they do not beat a smaller ordinary RNN. TRM and Attractor improve on simple tasks but fail to demonstrate compositional advantage. Do not promote any candidate. If future research is requested, isolate durable cross-episode adaptation vs in-context recurrent state, increase memory load and delay under new sealed tasks, and compare simple RNN, plastic RNN/CTM and dictionary/no-learning controls with exact compute and memory budgets. Preserve earlier negative results. See the native receipts, audit JSON and checkpoint hashes; no paper-scale replication claimed.
