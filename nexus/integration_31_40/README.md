# I31–I40 — bounded iterative research, candidate selection and reviewed evolution

Extends the preserved Nexus router, verified experience store and existing portable snapshot. Does not alter NeuralMesh chat, specialists, existing scheduler, production models, or main.

| Step | Implementation |
|---|---|
| I31 | Operator-selected research corpus, verified source packet references and pinned baseline. |
| I32 | Generate two fixed hypotheses from development-class errors: balanced experience vs targeted weighting. |
| I33 | Pre-register same-budget replay-only control and two candidates; distinct development and audit phrases. |
| I34 | Train actual router weights: 80 epochs per arm, identical total sample counts, all six classes. |
| I35 | Durable experiment state, reserved trials, restartable execution; no automatic rerun of interrupted trial. |
| I36 | Select on development only, then evaluate the selected arm, baseline and control on audit; retention check. |
| I37 | Review eligibility gate requires improvement over both controls, no retention regression, no more audit abstentions. |
| I38 | Explicit operator review record; eligible does not mean approved, no production activation. |
| I39 | Portable brain + experiment archives, validate manifests and reproduce evaluation on clean host. |
| I40 | Consolidated additive batch and qualification evidence. |

### Scope
This trains the actual 16,614-parameter Nexus neural router (not an LLM, and not another LoRA pass). The inputs are synthetic typed tasks and distinct synthetic descriptions across six supported task types. The continued local run restores the prior N45 project brain with 42 verified experiences. New examples are synthetic, not real production-project chats. Audit tests measure transfer across held-out descriptions, not novel task types. The audit file is accessible to the trusted host; this is procedural isolation, not a cryptographically blinded test. Retention uses legacy TEST phrases. No claim of broad intelligence, generalization beyond this small corpus, autonomous external acquisition, or production authorization. A successful outcome requires an independent future audit before deployment.

The research program is a bounded, fixed-policy loop, not an autonomous agent making arbitrary decisions. It records only approved project-owned verified experiences, compares actual model weights, and retains a review record. The host controls paths, inputs and reviewer identity; reviewer label is not identity authentication. The host independently pins the plan hash, protects trial files and may separately pin the final receipt; hashes are integrity checks, not signatures. An interrupted reservation blocks until explicit operator reconciliation. No automatic model promotion, provider calls, credential use, recursive worker spawn or unattended background loop. Existing OpenAI API opt-out stays in effect.

### Run
From sandbox-brain with NumPy:
```sh
OPENBLAS_NUM_THREADS=1 python nexus/integration_31_40/qualify.py prepare --out /tmp/i40-proof
OPENBLAS_NUM_THREADS=1 python nexus/integration_31_40/qualify.py consume --folder /tmp/i40-proof --out /tmp/i40-restored
```
Operator CLI `research.py setup --root ROOT --project PROJECT --inputs JSON --out NEW_DIR` accepts a trusted file containing train_ids, development and audit. Pin returned plan hash independently, then issue `advance --out DIR --anchor HASH` at most three times, followed by `finalize`. Explicit `review --decision retain --reviewer NAME` records a decision but never activates weights; approve-research-candidate is only possible when gate passes, and still never activates weights. Use trusted local state, not a public endpoint.

Public CI creates a fresh synthetic fixture, never uploads prior private checkpoint or keys. Private local continuation uses qualify.py prepare --archive ARCHIVE --anchor ANCHOR --out NEW_DIR.
