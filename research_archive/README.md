# Consolidated NeuralMesh — 2026-12-05

The root runtime is the authoritative deployment. Consolidation is not a new intelligence improvement phase.

- Baseline: c24af50e071a32db2c97d2c6702c77c77bd4ce36 (memory isolation, PR #44).
- All branch tips present at consolidation are retained in the merge ancestry. No force push or branch deletion.
- Unmerged research and benchmark deltas are collected under `research_archive/`; original branch commits remain the exact reproducible snapshots. Archived workflows are inert because they are not under the root .github/workflows directory. Archived code is not imported by production. These snapshots are not independently runnable in their archive locations; use the original commit with its original layout.
- Existing root files take precedence over older branch versions, including retrieval and prompt isolation. Overlapping research versions retained in history or archive are not promoted as validated cognitive improvements.
- The three old PRs (#14 sufficient statistics, #38 compositional chat, #39 cooperative cognition) are represented by archived research; this is not acceptance of their proposed runtime changes.
- 6.1 public conversational benchmark: [47480131675](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47480131675).
- 6.2 regression validation: [47486187373](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47486187373), 43 JavaScript and 87 Python tests.
- 6.3 matched comparison: [47487117668](https://github.com/SouthPaw302/NeuralMesh/actions/runs/47487117668); 0 collective wins, 4 successful ties, 2 failed ties, six public fixtures, two bypassed specialists. No claim of collective superiority. 6.4 not implemented.
- No Wikimedia integration, new model families, external knowledge services, production database changes, or automatic ingestion of the archive.

The manifest `MANIFEST.json` lists every audited branch and exact archived Git blob. Preserve research rather than reintroduce obsolete production paths. The original branch commit provides full context for each archived source.
