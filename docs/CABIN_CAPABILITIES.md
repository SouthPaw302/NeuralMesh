# NeuralMesh cabin capability map

This map uses the verified Stage 25 deployment at `5242cb56fcefd7198be2f85944cd51bdf0e230e9` as its baseline. The repository inventory contained 535 tracked files and 55 workflows. The 59 remote heads were reconciled against the consolidation manifest. The branch-only typed trial harness is preserved on `validate/typed-collective` and the audited findings are on main.

| Capability | Entry point | Runtime and evidence |
| --- | --- | --- |
| Owner chat, direct arithmetic, text specialists, adaptive Cortex completion | Hosted Chat | [Cloud bridge](../cloud/api/mesh.mjs), [executive](../embedded/cloud-executive.mjs), [Stage 25 handoff](STAGE25_OPERATIONAL_MESH_HANDOFF.md) |
| Decomposition, grouped scheduling, peer review, leases and retry, qualified synthesis | Hosted Chat and Activity | [Workflow](../.github/workflows/stage21-chat.yml), [mesh runtime](../embedded/mesh-chat-runtime.mjs), [allocation](../embedded/resource-allocation.mjs) |
| Exact browser operations, MiniLM embedding, public wiki search, route preview | Hosted Tools & memory and Second Brain, run on device | [Worker](../cloud/public/browser-worker.mjs), [Chromium proof](../cloud/browser-local-proof.mjs), [browser wiki](../wiki/pages/browser-v1.md) |
| Public wiki revisions, private scoped recall and graph, owner records and corrections | Hosted Second Brain | [Wiki contract](STAGE24_GITHUB_RELEASE.md), [memory boundary](../embedded/memory-boundary.mjs), [private retrieval](../neural_mesh/second_brain/private_query.py) |
| Opt-in experience journal and reviewed router checkpoint | Hosted Tools & memory and Second Brain | [Intake](../.github/workflows/experience-intake.yml), [Drive consolidation](../.github/workflows/experience-consolidation.yml), [checkpoint](../embedded/brain-maintenance.mjs) |
| Durable local inference queue, ten models, image and PCM audio, live recall | On-device Studio | [Studio setup and proof](STAGE20_OPERATIONAL_INTERFACE.md), [task runtime](../embedded/operational-runtime.mjs) |
| Batch dry-run and execution, catalog retrieval, inventory graph, document QA and rollback, candidate feedback | On-device Studio | [Stage 20 proof](../embedded/studio-proof.mjs), [controlled improvement](STAGE19_CONTROLLED_IMPROVEMENT.md) |
| Public GitHub and Crossref metadata, local task status, arithmetic and statistics | On-device Studio, tools enabled explicitly | [Tool contract](STAGE18_EXTERNAL_TOOLS.md) |
| Public science snapshot and public project activity | Hosted Research and project links | [Snapshot](../embedded/public-science.mjs), [cabin](../cloud/public/cabin.js), [source-grounding release](../research_archive/STEP10_RELEASE.md) |
| Fixed cross-lingual benchmark and runner/partition pilot | Hosted Research | [Stage 13](../.github/workflows/stage13-reasoning.yml), [Stage 24 evidence](STAGE24_GITHUB_RELEASE.md) |
| Typed replay, paired collaborative evaluation and source-grounding controls | Research evidence | [Stage 6 trial audit](../research_archive/CODEX_FULL_POST_ADVISORY_HANDOFF.md), [typed and memory validation](../.github/workflows/memory-boundary.yml) |
| Physics, retention, sparse learning and earlier branches | Archived experiment evidence | [Canonical result](ONE_EXPERIMENT_RESULT.md), [sparse results](SPARSE20_RESULTS.md), [branch dispositions](../research_archive/MANIFEST.json) |

The production release evidence verified at SHA-256 `0873edb5a103c2874f5dbf1d4058ec653fa789f50de173768826c54df863efe4`. Browser-local processing and Drive journaling are independent choices.

For a candidate release, use [Cabin integration and evidence](../.github/workflows/cabin-finish.yml) and the matching [cloud validation](../.github/workflows/stage21-chat.yml) run. The candidate archives include SHA-256 manifests for the repository baseline, browser cache, hosted jobs, device Studio, Research view and GUI. Production smoke uses the owner sign-in on main. The browser route comparison is optional and measures agreement only.
