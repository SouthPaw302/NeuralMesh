# RL05 — learnability control and training-budget ladder

Fresh protocol, not a rerun or retuning of RL02 holdout. Uses the unmodified upstream recurrent cell source in the prior Plastic lab clone, at pinned commit bbd20a0cefab40398e27b8118ecd2ed92d5729c0. No upstream license file was present; do not redistribute upstream source. If restoring independently, clone https://github.com/SakanaAI/plastic-rnns.git into sibling plastic/upstream and check out the pinned revision.

Binary mappings change per episode and are fresh seeded; the finite four mapping combinations are shared across splits. Held-out order, delay, and assignment schedules use independent seeds. Query features contain no labels; support features intentionally supply them. The causal dictionary control verifies feasibility and the copy auxiliary task intentionally offers an accessible learning signal. The flip counterpart exposes whether same-checkpoint predictions react to changed support labels rather than fixed symbol priors. Every ladder stage sees the same predetermined paired holdout; no decisions change training based on those results.

Each arm gets the same counts of examples and optimizer steps, with approximately matched learned parameters but not matched wall time/FLOPs. No weight updates on holdout; PlasticCTM and PlasticRNN use ephemeral fast weights, reset every episode. Outer training changes permanent model weights; the experiment does not establish durable online learning.

Run command: PYTHONPATH=../deps OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 python -u run.py
Verify: sha256sum -c source.sha256 prereg.sha256 && python audit.py
