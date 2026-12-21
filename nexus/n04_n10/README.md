# Nexus N04–N10 — bounded sandbox batch
2026-12-21. Reuses the N02 workers and N03 typed graph/ledger. Nothing runs unattended.

| Stage | Result |
|---|---|
| N04 | Scope-filtered SQLite memory, SHA-256 record integrity, provenance and confidence, duplicate suppression; transparent curated concept-vector retrieval. This is not a pretrained embedding model. |
| N05 | Four new typed computational workers: descriptive statistics, dot product, temperature conversion, threshold comparison (ten deterministic kinds total). |
| N06 | Six-task, two-wave graph; independently known results; N03 ledger verifies; memory retrieval supplies a digest worker. Deterministic cooperation, not superior collective reasoning. |
| N07 | Incremental supervised multinomial Naive Bayes router, explicit labeled examples, abstention for unseen vocabulary/ties; a predicted kind runs with an operator-specified payload. This is not language-model fine-tuning. |
| N08 | SQLite backup and portable router learning examples with version and SHA-256 manifest; learned counts reconstructed deterministically on reload. |
| N09 | Restored identical results in another directory and Python process; actual new ChatGPT conversation and N01 Drive readback still pending. |
| N10 | Repeated retrieval and 1/2/3/4 worker benchmarks, independent output checks; optional repeated pretrained generation benchmark. |

## Reproduce
Python 3.10+, standard library, no new downloads. From nexus:

    python n02/test_runtime.py
    python n03/test_protocol.py
    python n04_n10/qualify.py qualify /path/to/new-results-directory

The output directory must not exist. Qualification creates memory, a checkpoint,
full evidence and a cooperative ledger. The checkpoint is synthetic, not user data.

Restore from the saved bundle in a new directory:

    python n04_n10/qualify.py restore n04_n10/results/checkpoint --anchor a1b75447d026b8c99c18430d8703b23d4e90863c1e8e7b76ff7b7228f6417e83

An independently known manifest SHA-256 is required. For newly generated
checkpoints, use their own separately recorded anchor from evidence.json.
A fresh process and path are proven; this does not establish a fresh ChatGPT
sandbox or conversation automatically reconnects. N01 pretrained artifacts
are separate and must be restored from their suitably authorized storage.
Do not upload user memory or private model storage pointers to the public repo.

For the optional pinned pretrained generation benchmark (requires verified N01
bundle, Node 24 Linux x86_64):

    python n04_n10/model_bench.py /path/to/nexus-model /path/to/model-bench.json

## Limits
The retrieval fixture explicitly uses curated synonyms; 10/10 versus 0/10 lexical
is an illustration of those aliases, not general retrieval accuracy. The learning
dataset has only 12 training examples and 8 held-out descriptions with overlapping
vocabulary; 8/8 after fitting is not evidence of general reasoning. Benchmark
timings include process creation, vary by environment, and are not distributed
GPU or hosted-runner results. Memory scope is an application-level filter, not
a cross-user security boundary. A hash anchor establishes consistency relative
to trusted bytes, not truth of a memory record. No self-directed task creation,
network tools or autonomous learning are enabled.
