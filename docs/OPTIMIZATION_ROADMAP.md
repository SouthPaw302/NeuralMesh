# Optimization roadmap — 2026-12-01

Stable rollback: 16cb16e, stable/2026-12-01-working-mesh. Production remains unchanged during candidate development.

1. Recovery baseline and database backup.
2. Executive and mathematical routing.
3. Question-specific decomposition.
4. Shared vectors and adaptive reviewer allocation.
5. Concurrent whole-answer synthesis and bounded coherence checks.
6. Browser-embedded intelligence using existing locked models.
7. Automatic experiential memory on Drive (all interactions, durable receipts, deduplicated writes, no credential storage).
8. Continuous reflection and evaluated learning; preserve accepted state, no uncontrolled model changes.
9. Comparative end-to-end tests and production promotion with rollback.
10. External knowledge expansion: evaluate BrightKB, Wikipedia/Kiwix and Wikidata as separate attributable knowledge sources. Inspect exact licenses, provenance, storage formats and retrieval API first. Store appropriate indexes/shards on Drive, fetch only relevant excerpts, cache verified immutable datasets, separate factual evidence from experiences, and benchmark retrieval latency/accuracy. Do not mirror entire datasets into Git or every runner. No source or provider is assumed to be supported before verification.

Step 4 actual integration run 46587172939: 20 overlapping worker jobs, 20 accepted contributions, 3 accepted initial reviewers, 0 math loads, 0 downstream original-contribution re-encodes. Full run completed with a failed answer-quality gate (contradictory synthesis), so not a production promotion candidate. Synthesis took about 50 seconds after setup; live latency comparisons require matched prompts.

Step 5 produces two independent whole-answer candidates concurrently on separate existing model pipelines in one synthesis job, one with peer notes and one independent. It serializes only candidate embeddings on the shared encoder. No independently generated example is spliced onto the answer. Direct yes/no responses and narrow polarity checks, relevant substantive examples, topic relevance and existing structural gates are required; explicit opposed candidates trigger one bounded repair and unresolved opposition is rejected. These are inspectable heuristics, not a general truth/entailment detector. CPU contention may offset concurrency gains; measure before promotion. The existing strict synthetic gate remains unchanged. No new models, encryption, private-memory changes or production updates.

Step 5 repair: the first parallel run 46589912160 passed 31 unit checks and all 20 workers/three reviewers, but no complete candidate survived the answer gate. Use concise format demonstrations on unrelated subjects, independent Qwen candidate, scoped core/application notes and differentiated example-search tasks. No benchmark-specific answer or expected example is inserted. The original synthetic gate stays unchanged; exposed test is a regression, not an independent capability benchmark. Step 9 requires fresh matched questions.

Step 5B Cortex provisional selection: Qwen3.5-4B scored 16/16 lexical checks on public comparison 46594408896; direct 8/8 and peer-assisted 8/8. Integrate a concurrent independent baseline and group-diverse swarm-assisted synthesis, test both against original gate. No new phase beyond 5B; no production promotion pending full evaluation.
