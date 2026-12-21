# NEXUS — sandbox brain v0.1

**Current progress:** [N01: pretrained CPU inference and portability](n01/CLOSEOUT.md) passed execution (not answer quality); [N02: specialized local workers](n02/README.md) qualified six deterministic workers and one model specialist; [N03: NEXUS/1 message protocol](n03/README.md) verified typed task dependencies and a local mixed-model pipeline. [N04–N10: persistent memory, tools, cooperative graph, supervised runner, checkpoints and benchmarks](n04_n10/README.md) are qualified at prototype scope; actual cross-conversation restoration remains pending. The remainder below documents the original v0.1 prototype.

An offline, user-owned experimental runtime in a dedicated NeuralMesh branch. No external APIs, credentials, background service, or production integration. All committed checkpoint data is synthetic.

## Reproduce

Requires Python 3.10+ and NumPy (tested Python 3.12 / NumPy 2.3.5).

```sh
cd nexus
python restore_checkpoint.py
OPENBLAS_NUM_THREADS=1 python brain.py restore
OPENBLAS_NUM_THREADS=1 python brain.py batch
```

The restore script checks hashes and refuses to overwrite different existing files. The batch appends eleven tasks; training (`python brain.py train`) overwrites experimental local weights. Keep generated files local; do not commit project-specific memory or private data.

## Evidence

5,200 parameters, 658 training sequences, 110 held-out combinations. Next-token accuracy 0.70% before training, 75.17% after training. Three finite worker processes completed 11/11 tasks and wrote 11 mailbox receipts. Fresh-process and extracted-archive restoration matched the saved weights, metrics and database counts. Evidence is in evidence.json. The model only predicts synthetic protocol tokens; the mailbox is a receipt log, not autonomous peer conversation. No collective reasoning, pretrained model inference, or automatic cross-chat persistence is claimed.

## Next milestones

B08: qualify a pretrained CPU model offline (prefer the existing NeuralMesh Stage 6 SmolLM2-135M model lock; verify weights, tokenizer, runtime and license, measure actual generation and memory use). Do not consume hosted runner quota without agreement. If assets cannot be transferred through approved available storage, request a user upload.

B09: compare bounded cooperative tasks with standalone execution; use a fixed task set, deterministic checks, unique task receipts and independent evaluation. Add explicit peer messages only if needed by the task.

B10: test deliberate restoration into a separate authorized environment using hash-verified snapshots; measure retrieval accuracy and regressions. No unattended activity or automatic model promotion.

No main-branch changes, workflow dispatch, or deployment requested.
