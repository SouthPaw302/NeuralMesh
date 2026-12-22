# Nexus I131–I140: continuation, not promotion

Parent research source: 90dc80ab7194fa4929a1033292a393b89c6c2e35. Parent handoff commit: 30d613887407b3de9dbc739e1165c330c95641c1. Preserve main and release branches. All added source is research-only.

- I131: 96 authored scenarios (48 train, 16 dev, 32 held-out) anchored to immutable CPU bridge and master plan source; not external blind data. Project-readme snippets paraphrased from owner repositories, no private prompts.
- I132: continue the exact restored 1.5B adapter (base and adapter locked). Equal update replay-only control from same parent, fresh CPU scenarios and prior retention. One bounded CPU runner only; result is pending until receipt. No base retraining.
- I133: larger trainable 3–4B deferred on local memory estimate; no speculative larger runner dispatch. I135: additional Gemma GGUF family attempted by same runner; Nemotron deferred until locked model and available budget.
- I134: local soft-target distillation to matched linear student, 240 updates; teacher sees train data only, in-sample soft targets. No claim of LLM distillation.
- I136: three trained one-vs-rest project capability specialists, source blobs pinned; 10/12 authored held-out cases. This is routing, not credentialed project execution.
- I137: compare retrieval, logistic regression, Naive Bayes and linear student. I138: dev-only bounded 80-step cycles, 240-step matched fixed update arms, retain prior weights. No promotion.
- I139: heterogeneous ensemble 27/32, homogeneous ensemble 27/32; dev-best logistic individual 28/32. No evidence of collective advantage. Three predictions per ensemble, not equal FLOPs. Distilled and matched hard student both 27/32. Evolution 25/32.
- I140: numerical local report, weight archive and manifest; remote jobs must be independently verified before qualification is complete. No deployment, paid API, main modification or automatic selection.

Run local experiments with Python/NumPy/scikit-learn: `python nexus/integration_131_140/local_research.py nexus/integration_131_140/dataset.json proof140`, then `python nexus/integration_131_140/project_specialists.py proof140`. The corpus builder takes repo root and output filename; source SHA256 values identify fetched text (one trailing newline may be introduced by transport); source commit is authoritative. Model file paths are kept separate from old checkpoints. No model weights are published to the repo; archive separately.
