# Model-first navigation — research intake

**Recorded:** 2026-12-22 (Eastern) / 2026-12-23 UTC  
**Status:** literature and experiment proposal, not a qualified model, route service, or production release.  
**Research question:** Can a model learn geographical structure and pathfinding from experience so the map is a learned representation or a rendered output, rather than the primary source of navigation decisions?

## Literature and reusable artifacts

| Research | Evidence | Limits |
|---|---|---|
| [TransitLM — Guo et al., arXiv:2605.22355v2](https://arxiv.org/abs/2605.22355v2), NeurIPS 2026 Datasets & Evaluations | The revised paper reports nearly 13 million transit-routing records spanning four Chinese cities, 120,845 stations and 13,666 lines. Trained language models generate origin/destination transit itineraries without consulting an explicit map or routing engine at inference time. | Transit-specific and geographically bounded. Training labels come from conventional routing; not proof of reliable universal routing, live road closures, or vehicle control. |
| [Can LLMs Learn to Map the World from Local Descriptions? — Xia et al., ACL 2026](https://aclanthology.org/2026.acl-long.128/) ([preprint](https://arxiv.org/abs/2505.20874)) | Models learn geometry from local relational descriptions and connectivity from trajectory descriptions, then plan previously unobserved location pairs in a controlled synthetic urban setting. Hidden representations encode some spatial information. | Synthetic environment; not real-world GPS navigation. Authors report loss of general language abilities during adaptation, so retain a shared frozen base and separate candidate adapters. |
| [NoMaD — Sridhar et al., ICRA 2024](https://general-navigation-models.github.io/nomad/) | Goal-conditioned and exploratory visual navigation in unfamiliar environments; unified diffusion policy conditioned on observations and optionally a goal image. | Ground robotics research, not a street navigation application. Uses a topological global planner in experiments. Do not equate lack of a predefined detailed map with absence of spatial memory. |
| [ViNT — Shah et al., CoRL 2023](https://proceedings.mlr.press/v229/shah23a.html) | Multi-robot vision-based navigation foundation model; transferable goal embeddings. | Local trajectories and visual goals; global route planning is a separate problem. |
| [Semantic Routing via Autoregressive Modeling — Zhao et al., NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/137cc5c0b8a3c932805e3c14812070ca-Abstract-Conference.html) | Predicts successive route edges to incorporate language-specified preferences in actual road-network benchmarks. | Uses a local road graph as input; compare as model-guided map-based control, not map-free evidence. |

### Artifact registry

- **TransitLM:** [project](https://transit-lm.amap.com/), [companion evaluation code](https://github.com/HotTricker/TransitLM), [dataset](https://huggingface.co/datasets/GD-ML/TransitLM). Code repository identifies Apache-2.0; dataset card identifies CC BY-NC 4.0. Keep dataset/model derivatives research-only unless separate rights are established. Published corpus scale differs from the exact accessible benchmark split; inventory downloadable files, sizes, hashes and license before training. No weight checkpoint availability assumed.
- **ViNT/GNM/NoMaD:** [author project](https://general-navigation-models.github.io/), [code and documented pretrained checkpoints](https://github.com/robodhruv/visualnav-transformer). Inspect each weight and dataset's license and exact revision before reuse. Do not deploy experimental policies to physical vehicles.
- **Spatial cognition paper:** [published paper with reproducible methodology](https://aclanthology.org/2026.acl-long.128/), [full preprint](https://arxiv.org/html/2505.20874). Its training data are synthetic. A verified downloadable official checkpoint or code repository was not established by this intake; don't invent them.
- **Optional dataset for a new civilian road study:** [OpenStreetMap](https://www.openstreetmap.org/copyright) and local official [GTFS specification](https://gtfs.org/documentation/overview/) transit feeds. Check attribution and each feed's terms. Restrict data to public road/transit topology and non-personal synthetic queries.

## Proposed model-first architecture

```
public geography / synthetic trajectories / relationships -> shared spatial memory + training teachers
                                        -> spatial representation specialist
origin + destination + constraints -> learned route proposal
                                        -> deterministic route connectivity / feasibility verifier
                                        -> human-readable directions, optional map renderer
new observations / closures -> versioned evidence -> revalidation or abstention
```

Use NeuralMesh orchestration and Nexus local native experiment receipts, persistent scoped memory, model vault, and Pulse lineage. The spatial model proposes routes, a verifier confirms legal network connectivity and current public constraints. The map remains available as a verifier and visual output; evaluation must distinguish whether a map is supplied to the model at inference. No fabricated addresses or unverified live guidance.

## Proposed Nexus benchmark (not run)

1. Restore Nexus; record model revisions, hashes, source licenses and environment. No GitHub Actions or paid APIs required.
2. Build a synthetic walkable grid with obstacles, nodes, edge costs and station-like names. Generate localized relational observations and legal origin/destination trajectories; retain complete graph only as the deterministic teacher.
3. Freeze disjoint validation/test origin–destination pairs, unseen subgraphs, unreachable destinations and topology changes **before** training. Separate memorization from spatial generalization.
4. Compare identical tasks under four arms: deterministic Dijkstra/A* teacher; untrained small language model; model-only trained spatial specialist (no map input); hybrid trained specialist + external deterministic verifier. Use a small CPU-capable actor-like adapter, not full retraining unless warranted.
5. Score connected/legal path, destination reached, optimality ratio against reference, abstention on impossible paths, stale-topology rejection, latency, memory footprint and repeatability. Compare accents/landmark paraphrases only after numerical baseline.
6. Run an additional local public-transit/OSM subset only when source licenses, privacy, and benchmark integrity are confirmed. No personal trajectories; no production navigation until robust validation.
7. Preserve data splits, seeds, training receipts, candidate weights and independent results in Nexus and project Drive. Publish findings even when the candidate fails. No automatic model promotion, no web deployment and no modification of existing models from this literature intake.

**Interpretation:** TransitLM most directly supports the model-first hypothesis for civilian transit. The synthetic spatial-cognition study motivates a small foundational experiment, and NoMaD/ViNT form a distinct visual-navigation research axis. The goal is to measure learned geography, not to claim that a model has replaced trustworthy geographic data or routing validation.
