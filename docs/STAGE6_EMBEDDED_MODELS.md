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

Run Actions → NeuralMesh Stage 6 - Embedded Pretrained Models. This is a bounded inference benchmark, not a persistent general-purpose agent. Stage 7 will address shared representation and integration across different model families. No model weights committed, no previous checkpoint changed, no automatic scientific promotion. Model sources and their licenses remain with upstream repositories. Execution history: [46248361823](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46248361823) failed during unnecessary CUDA installation; explicitly disabled CUDA installation. [46248417503](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46248417503) executed the four text families successfully; MobileNet failed the cat-recognition check despite executing inference. Replaced MobileNet with quantized ViT; the recognition check is unchanged. [46248519414](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46248519414) is the new acceptance run; inspect actual outcome before claiming completion.
