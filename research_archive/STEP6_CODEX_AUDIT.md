# Step 6 independent audit and correction

Owner-authorized 2026-12-05 after Codex's decision to retain deterministic computation and pursue offline Step 9. Original frozen commit 666c3e7905be1f2c9813a3c97418eaf54c881fa2 and run [47496134094](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47496134094) are preserved. The run completed successfully; its original aggregate is invalid. The frozen `goldLines()` returns an array and the original `clean()` coerces it to a comma-joined string. Corrected scorer preserves line boundaries and rejects omissions, duplicates and extras. The recovered harness is not scheduled for rerun. Retrospective scores (same normalized exact-line criterion, no new model calls):

- deterministic-parser: 6/6
- direct-budget-3: 0/6
- single-extractor: 5/6
- one-shot-specialists: 6/6
- interactive: 3/6
- production: 0/6
- baseline-raw: 0/6
- baseline-delivered: 0/6

Raw model output extracts, original flags and corrected scores: `STEP6_RETROSPECTIVE.json`. Missing log reads: 0. This is a mechanical scoring fix after exposure, not a fresh experiment. The original deterministic control [47495507798](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47495507798/job/145597600028) already directly compared arrays: 6/6, 12/12, no models, mean 3.926 ms. The full parser can read all valid structured records, so Step 6's stopping rule stands. Steps 7 and 8 remain blocked.

Independent audit also confirms the verifier shared parser/operator semantics and its candidate-dependent early return previously confused missing and conflicting source records with omitted valid operands. The revised verifier independently walks the trusted source dependencies on failed replay and emits verified-value, source-blocked, candidate-failed, or invalid-input-or-candidate. Conflict blockers carry both source spans, missing blockers identify the missing target, and candidate omissions with a solvable source are not justified abstentions. Shared arithmetic semantics remain an explicit limitation; supported JSONL only, no real-world truth claim. Regression fixtures cover each failure mode. No production routing activated.

Codex recommendation C: one offline local source-grounding trial. The review found ordinary chat strips source locator/revision while diagnostic lookup displays them; this trial tests provenance, not a demonstrated failure of the private memory store. No private data, model changes or production deployment.
