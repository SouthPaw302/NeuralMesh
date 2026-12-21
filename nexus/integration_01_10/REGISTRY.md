# Capability register

Pinned baseline: see baseline.json. This is a tree inventory rather than a claim that every listed workflow currently succeeds.

| Capability | Existing implementation | Evidence/status |
|---|---|---|
| Operational chat + swarm | embedded/cloud-chat.mjs, mesh-chat-runtime.mjs, cloud, api, jobs | Existing infrastructure; untouched, no live retest here |
| Model registry | embedded/verified-model-lock.json, expanded-model-lock.json | 10 roles pinned; baseline inventory |
| SmolLM2 Q4 | N01/N21 | Actual local and runner generation; 0/8 strict benchmark |
| Qwen2.5-Coder Q4 | N35 | Actual runner 7/8 strict benchmark (run 50763770378); no language-model fine-tune yet |
| Neural routing | N11–N20, N45 | 16,614-parameter network; replay control tied candidate; not promoted |
| Project memory/federation | N21–N35 | Typed fixture; SQLite, explicit grants, hashes, portable restore |
| Durable tasks | N36–N45 | 57 local checks; hosted success run 50769968560 |
| Local onboarding | integration_01_10/nexus.py | Existing N35 implementation reused; fixture tests |
| GitHub runner | 70 workflow definitions before this batch | Inventory only; not 70 available workers |
| Google Drive | Second Brain archive and N01 model vault | Manual connector backup qualified; automatic runner sync unqualified |
| OpenAI | Owner opted out | Disabled; no session token reuse |
| AetherStream/Pulse | N45 lineage | Typed fixture; no live stream |
| ALCHUL | Independently booted by user | No inspection; connection pending separate project authorization |
| GodRender, Oringo, LibertyDJ, Lume, EarthObservatory, PossiblyEngine | Candidate project brains | No live remote onboarding in this batch |

## CLI
From the NeuralMesh checkout on sandbox-brain:
```bash
python nexus/integration_01_10/nexus.py init --repo SouthPaw302/REPOSITORY --root /path/to/approved-local-state --commit VERIFIED_COMMIT_SHA
python nexus/integration_01_10/nexus.py status --repo SouthPaw302/REPOSITORY --root /path/to/approved-local-state
python nexus/integration_01_10/nexus.py snapshot --repo SouthPaw302/REPOSITORY --root /path/to/approved-local-state --store /path/to/approved-snapshots
```
The init command creates an isolated local project brain only. It does not clone a repository, install hooks, set remote credentials, grant sources, authorize the owner, automatically deploy, or train a model. The commit argument is a host-supplied pinned reference, not a live repository verification. The global `nexus` executable is not packaged yet. Host operator supplies trusted root and repository identity. The existing N35 restore API restores the snapshot including its project binding. No cross-project grant is implied by initialization.
