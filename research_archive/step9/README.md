# Step 9 — isolated knowledge retrieval pilot

Owner authorized executing the audit and all Step 9 substeps together, followed by integration of the research code into main. Steps 7–8 remain suspended for lack of evidence of cooperative benefit; the underlying hypothesis is not refuted in general.

## Implementation and experiment contract

- 9.1: Preserve frozen Step 6 outputs, correct the evaluator's list-vs-string defect, and distinguish source-proven blockers from candidate verification failures. The old run remains intact; retrospective scores are not a new inference experiment.
- 9.2: Reuse the existing pinned MiniLM ONNX encoder and Cortex GGUF/CPU engine. Do not use Second Brain, external inference APIs or new models. Reuse the existing local-engine lock and validate binary hashes.
- 9.3: Freeze 80 numeric bulk parameters across eight NASA NSSDCA planetary fact sheets, with per-document publisher revision, original URL, access date and rights basis. The source rows are normalized factual transcriptions, not copies of complete documents. Offsets and hashes refer to those normalized excerpts, not original HTML. The corpus is deliberately narrow; these eight related documents are not eight independent science domains.
- 9.4–9.5: Build a separate read-only SQLite FTS5 index. Rank with reciprocal-rank fusion of lexical BM25 and normalized pinned MiniLM cosine similarity. Retrieve three passages without consulting gold answers; carry document revision, URL, section, offsets and content hashes. Scope is strictly public science. No production retrieval route or memory writes.
- 9.6: Freeze 120 questions: 80 answerable, 16 unavailable, 8 historical-revision controls and 16 synthetic private/project-scope controls. The 24-case oracle subset is selected before inference, three questions per planet. Gold and question inputs are separate; the evaluator gold was transcribed from the same sources by the implementer, not independently reviewed by another scientist. Controls do not simulate genuinely contradictory published revisions and do not test real private data.
- 9.7: Execute paired baseline and retrieved conditions on every question plus one oracle-excerpt condition on each of 24 preselected answerable cases. One pinned Cortex completion per condition; 264 total calls, eight independent CPU shards with one model load per shard. Condition order alternates. Prompt asks for one JSON object with a numeric value in specified units or UNAVAILABLE and a citation ID; the same format applies to every arm. No gold answers in inference prompts.
- 9.8: Report numeric correctness, citation-supported correctness, control abstention, synthetic scope-control unsupported output, retrieval recall@3, oracle performance, format errors, model load/inference/retrieval timing, raw outputs and paired intervals. Missing shards invalidate completeness; model errors prevent promotion.

## Frozen decision gate

At least 15 percentage points improvement in fully correct supported answers; document-family paired bootstrap 95% lower bound above zero. In addition require raw numeric correctness improvement with a positive paired lower bound, so adding citations alone cannot pass; require all 40 retrieved controls to abstain and no inference exceptions. These extra requirements are intentionally conservative. A no-excerpt baseline cannot produce an evidence-backed citation by construction, which is why raw correctness and its interval are reported and gated separately.

The eight document families are closely related and the benchmark uses templated numeric lookups, not unconstrained scientific synthesis. Even a pass only supports further independent broader testing, not production promotion or collective intelligence. The paired document-block interval is exploratory with eight related clusters. The synthetic scope controls test unsupported answers, not actual private data exfiltration. The existing production interface, model locks, and private memory remain unchanged.

## Reproduction

The Actions workflow `.github/workflows/knowledge-step9-pilot.yml` runs deterministic tests, builds the public index, runs the eight matched inference shards and emits a result artifact. The corpus, questions, gold and oracle are immutable in the experiment commit. No tuning after observing this trial; changes to the evaluation protocol require new held-out cases. The workflow may run independently from repository integration; merge of research code is not a scientific pass.

Local tests: `python -B -m unittest discover -s research_archive/step9 -p 'test_*.py'`. Inference requires downloading existing locked open-weight models and engine artifacts; no hosted inference is used.
