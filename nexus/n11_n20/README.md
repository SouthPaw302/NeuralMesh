# Nexus N11–N20 — bounded intelligence expansion
2026-12-21. Starts from the independently restored N09.2 checkpoint. NumPy 2.3.5, Python 3.12; local Linux CPU, Node 24 for pretrained evaluation. No hosted runners or network inference.

| Stage | Evidence and scope |
|---|---|
| N11 | 8 new strict-answer prompts, 0/8 exact. Only already-verified SmolLM2-135M Q4 available; selection gate restricts it to unverified prose, comparative model selection remains open. |
| N12 | Real 32-dimensional trainable neural embeddings over hashed word and character n-gram features. Retrieval 28/30 untrained versus 30/30 trained on synthetic labeled categories. Not a general-purpose pretrained semantic encoder. |
| N13 | 48 distinct labeled synthetic experiences, all validated against an independent calculator and receipt bindings. 30 distinct held-out descriptions. Shared vocabulary and task families; not a general benchmark. |
| N14 | Explicit two-phase supervised gradient training; checkpoint weights reload identically. Replay old examples while adding two categories: old 19/20 retained, new 0/10 to 10/10. No LLM fine-tuning. |
| N15 | Two learned affine neural numeric specialists, sum of three normalized values and Fahrenheit conversion, 64 held-out examples each. Both near machine precision on these linear mappings; exact calculators remain authoritative. Broader reasoning specialists pending. |
| N16 | Six-task NEXUS/1 graph, two independent computational formulations (integer sum and dot-product with ones) agree, and downstream arithmetic checked. Deterministic consensus only; no evidence of emergent collective intelligence. |
| N17 | Result oracle independently recomputes all six task kinds, validates task/result hashes, rejects a deliberately rehashed incorrect result. Digest uses same SHA-256 algorithm/library. |
| N18 | Learned router chooses among six worker kinds from descriptions with explicit operator-supplied typed payloads. 29/30 verified, one abstention. No free-form parsing or generated tool invocation. |
| N19 | Original 10+1 memory records preserved; 48 provenance-linked verified experience records, duplicate suppression and 6 deterministic category summaries. No autonomous knowledge consolidation. |
| N20 | Synthetic integrated evaluation, legacy baseline 19/30 (new kinds unsupported), trained neural router 29/30 with valid outputs. Separate pretrained prompt battery is not directly comparable. |

## Run
From the repository's nexus directory, with an independently restored N09.2 checkpoint:
 
    OPENBLAS_NUM_THREADS=1 python n11_n20/qualify.py /path/to/n09_2_resumed/checkpoint /path/to/new-results
    OPENBLAS_NUM_THREADS=1 python n11_n20/restore.py /path/to/new-results/checkpoint --anchor <manifest SHA256 from evidence.json>
    node n11_n20/model_eval.mjs /path/to/verified/nexus-model > /path/to/new-results/model-eval.json

The explicit N09.2 checkpoint anchor is pinned in qualify.py. Output checkpoint directory must not exist. The new checkpoint, which contains the learned parameters, legacy routing state, SQLite and verified experiences, is exported separately. Source checkpoint must be preserved. The learned model is not promoted to general reasoning. No background service, self-directed tasks, or automatic training.

## Results
See results/evidence.json, heldout.json, graph.json, restore.json and model-eval.json. Training and evaluation use small fixtures; do not infer improvements in arbitrary user questions from this work. The N02 and N03 regression suites passed 15/15 after this update; this module's qualification includes explicit validation/assertions and restores weights in a new process. More independent held-out corpora, calibrated abstention, and stronger pretrained models are next.
