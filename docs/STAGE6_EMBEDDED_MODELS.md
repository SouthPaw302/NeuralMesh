# Stage 6 — embedded pretrained models

Five specialist families, four independent workers per family; 20 matrix jobs. ONNX quantized weights run on CPU via Transformers.js 3.5.2. No hosted inference APIs or GPU. The prepare job resolves model repositories to immutable Hugging Face revisions and upstream LFS SHA-256 weight fingerprints; every worker downloads that revision, verifies the actual file, disables remote model loading, and executes the local pipeline.

| Family | Model | Task |
|---|---|---|
| embedding | Xenova/all-MiniLM-L6-v2 | normalized 384-dimensional semantic vectors |
| sentiment | Xenova/distilbert-base-uncased-finetuned-sst-2-english | binary sentiment |
| entities | Xenova/bert-base-NER | person/location token classification |
| generation | onnx-community/SmolLM2-135M-Instruct-ONNX | bounded greedy generation |
| vision | Xenova/vit-base-patch16-224 | ImageNet classification |

Fixed behavior smoke checks: related-vs-unrelated embeddings, known positive/negative text, person/location detection, nonempty generated continuation, and top-five cat recognition on skimage Chelsea plus a distinct top prediction on Astronaut. Generation checks execution, not reasoning correctness. Four workers per role use distinct text fixtures except vision (same two bundled photos). Receipts record model lock, model hash, CPU device, exact commit/run, timing, outputs and checks. The evaluator requires every receipt; the audit counts actual overlapping jobs rather than assuming scheduling capacity.

Run Actions → NeuralMesh Stage 6 - Embedded Pretrained Models. This is a bounded inference benchmark, not a persistent general-purpose agent. Stage 7 will address shared representation and integration across different model families. No model weights committed, no previous checkpoint changed, no automatic scientific promotion. Model sources and their licenses remain with upstream repositories. Execution history: [46248361823](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46248361823) failed during unnecessary CUDA installation; explicitly disabled CUDA installation. [46248417503](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46248417503) executed the four text families successfully; MobileNet failed the cat-recognition check despite executing inference. Replaced MobileNet with quantized ViT; the recognition check is unchanged. [46248519414](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46248519414) passed all 23 jobs, all 20 workers, 48 behavioral checks, and the actual concurrency audit. Stage 6 is verified.

## Verified results — 2026-11-29

| Family | Weight MB (decimal) | Workers | Checks | Median model load (ms) | Median inference (ms) |
|---|---:|---:|---:|---:|---:|
| MiniLM | 22.97 | 4 | 12 | 133.06 | 8.32 |
| DistilBERT | 67.58 | 4 | 8 | 194.48 | 10.11 |
| BERT NER | 108.95 | 4 | 12 | 289.92 | 9.22 |
| SmolLM2 | 180.58 | 4 | 4 | 1129.09 | 337.70 |
| ViT | 88.26 | 4 | 12 | 266.43 | 162.69 |

All 20 workers overlapped according to the GitHub job timestamps; no GPU or inference API used. Timings are medians of the small smoke tasks, excluding installation and model download, not comparable single-token latencies. Exact revisions and weight digests are preserved in [verified-model-lock.json](../embedded/verified-model-lock.json); the workflow resolves upstream revisions afresh on each run, while the verified lock records the exact accepted run. Candidate weights and prior numerical models remain unchanged. Stage 6 establishes local pretrained execution, not semantic interoperability or cooperative reasoning.
