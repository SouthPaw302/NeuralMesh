# LDV-RSI — Stage 01: original implementation
Research: https://arxiv.org/abs/2611.40944v3 (2026-12-09).
Upstream: https://github.com/dahai80/fusion-harness
Paper release: v0.34.0, commit 3edd18b41dfdba274fb5a4bcb4856f4e01e90964.
Current master is newer (0.52.2); intentionally not used.
NeuralMesh base: 35f0d23a4eb0d45d3e423d1c741532cbcb04c719.

## Source inspection
- fusion_harness/prompt_evolution.py: evolve_prompt, injectable proposer/scorer, failure evidence, paired comparison, verdict-gated memory. oracle_score imports compact_bench from evals.
- fusion_harness/selection.py: deterministic seeded paired permutation comparison, noise band, holdout splitting.
- fusion_harness/evolution_memory.py: component-scoped JSONL records, keep/rollback, persistence.
- evals/evolution_bench.py: offline memory probes.
- pyproject.toml: Python >=3.11, no runtime dependencies. pytest/pytest-asyncio are test dependencies.
- tests/test_prompt_evolution.py uses synthetic callables, not live LLMs.

The upstream README refers to the Fusion monorepo license; no standalone LICENSE was found in the inspected tree. Do not redistribute upstream source pending license confirmation. The isolated runner checks out the public upstream at its immutable revision rather than vendoring it. No model weights or API keys are used. Main remains unchanged.

## Stage 01 exit criteria
Pinned checkout, version and dependency assertions, source checksums, passing upstream prompt-evolution, selection, memory, and evolution benchmark tests on a GitHub-hosted Linux CPU runner. Save evidence artifact. Do not interpret synthetic test success as demonstrated LLM improvement. No laptop inference, paid inference, or automatic promotion.
Stage 02 will qualify a CPU inference adapter; no changes to frozen verifier are intended.
