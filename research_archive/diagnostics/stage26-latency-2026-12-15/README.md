# NeuralMesh — Stage 25 / Stage 26 latency diagnostic bundle

Read-only investigation of the exact tested revisions. This archive is a documentation-only commit on an isolated diagnostic branch, not a production release.

## Selected runs and comparison scope

- Fastest verified Stage 25 trial among the retrieved qualification trials: [49480248405](https://github.com/SouthPaw302/NeuralMesh/actions/runs/49480248405), commit 35f0d23a4eb0d45d3e423d1c741532cbcb04c719; final response wall time 237346 ms.
- Latest repaired Stage 26 trial: [49487750634](https://github.com/SouthPaw302/NeuralMesh/actions/runs/49487750634), commit d71eb2f6214d4e5d64f370d52b05a9c06cc2a08a; final response wall time 336205 ms.
- The selected pair is +41.65%, not the previously reported +31.1%. The latter uses the matched ABBA trials: 49486107885 (264311 ms), 49486794679 (362902 ms), 49487750634 (336205 ms), 49488622970 (269066 ms). Baseline mean 266688.5 ms; candidate mean 349553.5 ms; +31.07183%. All paired live trials passed 20 assigned slots and 20 accepted contributions, 10 jobs and adequate coverage. No retries in the two selected trials.

## The requested four outputs

1. **01-job-step-timings/**: all five runs, 115 jobs, 1107 flattened job/step rows, plus the selected fields from raw job API responses. Original created_at, started_at, completed_at and every step name/start/end are preserved. Queue time is started minus created; the runner's Set up job is measured separately. Skipped jobs can have zero or negative API timestamps; no correction or fabrication. The Stage 26 composite action start/end timings are in 04-telemetry.
2. **02-workflow/**: complete Stage 21 workflow patch. Exact tested workflow source in source/stage25/.github/workflows/stage21-chat.yml and source/stage26/.github/workflows/stage21-chat.yml. Stage 26 cache composite source is included.
3. **03-runtime/**: mesh-chat-runtime.mjs patch, all other changes between the tested commits, and change manifest. All 22 per-file patch hunk addition/deletion counts matched GitHub's comparison stats. GitHub Compare API hunk text, with reconstructed unified patch headers, rather than output of a locally executed git diff. Pinned runtime sources and principal imported Stage 26 helpers in source/.
4. **04-telemetry/**: actual JSON worker and orchestration log records for both selected runs, artifact indexes, Stage 26 per-worker and orchestration composite action timings, and Stage 26 native telemetry summary. Stage 25's live trial did not publish stage25-observed, so its observed records come from actual logs, not an invented original artifact. Both selected runs have 20 worker contribution records and 10 batch metrics. Stage 25 did not emit token counts. Neither version emitted per-slot input/output token counts; Stage 26 emits batch completion tokens. Contribution ms includes loading/embedding as applicable, not pure forward-pass duration. No raw prompt, private content or encrypted payload was exported.

Original Stage 26 telemetry archive: https://github.com/SouthPaw302/NeuralMesh/actions/runs/49487750634/artifacts/16854059095

Additional files: 00-timing-summary.json includes nonoverlapping phase boundaries; 00-matched-ABBA-receipts.json includes actual qualification records.

## Findings — selected pair

| Measurement | Stage 25 | Stage 26 |
|---|---:|---:|
| Mean worker job | 42.2 s | 29.2 s |
| Mean worker runtime step | 16.8 s | 12.4 s |
| Synthesis job | 76 s | 149 s |
| Synthesis runner setup | 2 s | 42 s |
| Synthesis pip / cache preparation | 9 s | 39 s |
| Synthesis runtime step | 45 s | 48 s |
| Independent Cortex inference | 23.219 s | 22.856 s |

Latest synthesis restores: dependencies 3311 ms, embedding 1862 ms, generation 2751 ms, coding 7222 ms, Cortex weights/engine 22861 ms (~2820 MB). The separate cortex-baseline job restored Cortex in 21576 ms. The two Cortex restorations are not necessarily additive on the critical path because some stages overlap. Stage 25 runtime includes model acquisition/loading inside its own step; pip-only vs cache comparison is not a clean causal measurement.

## Matched ABBA phase attribution

Mean end-to-end workflow elapsed (API timestamps) 269.5 vs 353.5 seconds, +84.0 seconds. The application wall-time metric gives +82.865 seconds. Nonoverlapping workflow phases:

| Phase | Baseline mean s | Candidate mean s | Delta s |
|---|---:|---:|---:|
| Run created -> plan complete | 44 | 57.5 | +13.5 |
| Plan complete -> retry-plan complete | 74.5 | 87 | +12.5 |
| Retry-plan complete -> accept complete | 20.5 | 33.5 | +13 |
| Accept complete -> last reviewer complete | 51.5 | 59.5 | +8 |
| Last reviewer complete -> synthesis complete | 78.5 | 116 | +37.5 |
| Synthesis complete -> workflow updated | 0.5 | 0 | -0.5 |

Matched means: synthesis jobs 76 vs 113.5 s, setup 1.5 vs 21.5 s, pip/cache preparation 8.5 vs 36 s, synthesis runtime 58 vs 41 s. Worker job means 39.6 vs 34.85 s; worker runtime means 18.4 vs 12.95 s. Thus the tested workers and synthesis runtime steps are faster on average; orchestration and provisioning dominate the observed regression. The 42 s setup event is an environmental straggler, not a proven code effect. The other Stage 26 synthesis job completed in 78 s with setup 1 s. No attribution of the entire regression to a single function is justified by four runs.

## Next controlled experiment

Retain role selection, security, the 10/6/4 profiles, symbolic/formal checks, fallback distinctions, accepted coverage, and quality gates. Test selective cache restores and planner/accept orchestration against the same paired prompt, measure model loading and exact input/output tokens separately from generation, and separate runner setup and queue delay from code execution. The latency fixture had formalVerification=null, so removing symbolic verification would not address this measured bottleneck. Do not change thresholds or merge. No code repairs or new qualification runs were started during this export.
