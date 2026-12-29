# Nexus ecosystem — public operator and reproducibility guide (draft)

This is a source-based guide for the proposed public release. The commands below are documented in the existing public repositories. They are not a new qualification or a promise that the proposed clean package already exists. Use throwaway checkouts and synthetic inputs. Do not connect the deployed owner's services or import private Brain data.

## 1. First run: Nexus without any inference provider
Target pinned baseline: [sandbox-brain d002670d](https://github.com/SouthPaw302/NeuralMesh/tree/d002670d82157125dcc1e21b746ee3f4840be55a/nexus). Python 3.10+ (standard library for these specific N02–N10 tests). On a new machine:
```sh
git clone --branch sandbox-brain --single-branch https://github.com/SouthPaw302/NeuralMesh.git nexus-demo
cd nexus-demo
git checkout --detach d002670d82157125dcc1e21b746ee3f4840be55a
cd nexus
python n02/test_runtime.py
python n03/test_protocol.py
python n04_n10/qualify.py qualify ../nexus-demo-results
```
Use a new, nonexistent results directory. A fresh local source-archive qualification on 2026-12-29 passed 21/21 tests (5 runtime + 10 protocol + 6 persistence/learning); memory 10/10, router 8/8 synthetic holdouts, exact restored checkpoint. It ran from extracted public `nexus/` sources with no owner resources. Verify the generated receipts and pinned checkpoints; do not commit them over historic evidence. N03 defines bounded acyclic typed task dependencies, deterministic workers, hash-linked message lineage and explicit failure/skips. A hash chain alone is not a signature or a proof of intelligence. Original checkpoint boot (Python, NumPy) is documented in nexus/README.md, using restore_checkpoint.py and brain.py restore/batch. These are **different** fixture paths; don't mix live or archived state.

## 2. Older models are useful, not magical
Small earlier models excel at narrowly defined tasks and fit CPU work. Choose a specialist by measured task capability rather than newest model or parameter count. The accepted historical Stage 6 matrix used Transformers.js 3.5.2 and quantized ONNX with the following weight sizes (not total RAM):
| Role | Existing upstream model ID | Accepted format | Weight MB |
|---|---|---|---:|
| Embeddings | Xenova/all-MiniLM-L6-v2 | q8 ONNX | 22.97 |
| Sentiment | Xenova/distilbert-base-uncased-finetuned-sst-2-english | q8 ONNX | 67.58 |
| Entity extraction | Xenova/bert-base-NER | q8 ONNX | 108.95 |
| Bounded generation | onnx-community/SmolLM2-135M-Instruct-ONNX | q4 ONNX | 180.58 |
| Vision | Xenova/vit-base-patch16-224 | q8 ONNX | 88.26 |

Exact revisions, filenames, bytes and SHA-256: [verified-model-lock.json](https://github.com/SouthPaw302/NeuralMesh/blob/61edf760961e39e3d02787f24cbd0deec22d71af/embedded/verified-model-lock.json). Expanded model registry [expanded-models.json](https://github.com/SouthPaw302/NeuralMesh/blob/61edf760961e39e3d02787f24cbd0deec22d71af/embedded/expanded-models.json) lists Qwen2.5 math 1.5B, coder 0.5B, DistilBERT QA, OPUS Spanish-to-English and Whisper tiny English; use the actual expanded lock and model-specific tests. No statement of model redistribution rights is made here.

For the existing ONNX download path, after checking the upstream terms and installing the documented Python dependency, from `embedded/` use `python models.py download --role generation --lock verified-model-lock.json` to acquire the originally locked generation specialist. Change `generation` to `embedding`, `sentiment`, `entities` or `vision` for the verified corresponding role. This invokes the repository's downloader, not a hosted inference API; verify the downloaded digest and runtime test before declaring success.

Workflow:
1. Select a role/declared task and a compatible pinned runtime. Use deterministic arithmetic/schema/code checks directly where possible.
2. Read the upstream license and model card at the exact revision; obtain only approved open weights. Record the independent hash and expected byte count. Avoid redistributing weights or datasets unless terms permit. Cache locally and verify before use.
3. Pin runtime, model/tokenizer/config; use CPU only unless intentionally selecting a qualified backend; disable remote model loading after acquisition. Change one variable per benchmark.
4. Measure load time, active inference/queue time, peak RAM, answer accuracy/abstention, deterministic verifier decisions and errors on a fixed held-out dataset. Preserve failures and compare against Cortex/direct baseline. N01 demonstrated byte-identical inference outputs but strict instruction-following 0/3; generation smoke means execution only, not intelligence.
5. Keep any new quantization, prompt or model adapter as a research candidate until quality and reproducibility gates pass. For GGUF/llama.cpp or other runtime adapters, use separate manifested compatibility tests; the Stage 6 ONNX evidence does not qualify them automatically.

## 3. NeuralMesh local Studio
The documented Stage 20 installation uses Node 22.13+, Python, local SQLite and sufficient RAM/disk. From a clean NeuralMesh checkout of the qualified ref:
```sh
cd embedded
python -m venv .venv
. .venv/bin/activate
python -m pip install huggingface_hub==0.34.4
npm install --no-audit --no-fund --onnxruntime-node-install-cuda=skip
export NEURALMESH_TOKEN="$(python -c 'import secrets; print(secrets.token_hex(24))')"
# Enable only if you accept first-time model downloads:
export RUNTIME_FETCH_MODELS=1
node studio-server.mjs local.db 8765
```
Open http://127.0.0.1:8765 and enter the locally generated token (retrieve only on your own terminal). Optional read-only tools: NEURALMESH_ENABLE_TOOLS=1. No hosted credentials, remote inference API or automatic Actions dispatch. See [Stage 20 setup and measured qualification](https://github.com/SouthPaw302/NeuralMesh/blob/61edf760961e39e3d02787f24cbd0deec22d71af/docs/STAGE20_OPERATIONAL_INTERFACE.md). On Windows adapt the environment variable syntax to CMD or use a supported shell. Local db and candidate feedback remain outside version control. Public clean-package install must be requalified before release.

## 4. Independent CLI / Gemini swarm audits
A CLI reviewer is a separate model session, not a local Nexus neural worker. Official native Gemini/Antigravity CLI (agy v1.6.5 observed in lab) supports single-session review and native /swarm coordinator/workers. Use the user's own approved CLI authentication and provider limits, no automatic credential copying, never place OAuth codes or tokens into Git. No assumption that the CLI has Google Drive, image or music tools. See the native CLI's help for supported flags/version (agy --help, agy --version).
- Make a fresh audit directory containing only public exact-revision source, manifests and safe test receipts; write a source index with commit/hash. Do not give an external model access to the owner vault, homes, secrets, production data or unrelated repositories.
- Single CLI review: start in that directory, scope to read-only selected files, ask for cited findings and uncertainty. Example:
```sh
agy --no-server --mode plan --sandbox --output-format stream-json -p "Review only the supplied public source files using read_file. No Bash, network, edits or credentials. Return file-backed findings, proposed tests, and unverified claims."
```
- Native swarm review: use `/swarm` inside the supported CLI session, with separate workers for portability, workflow security, and dependency/licensing/provenance. Coordinator reconciles findings; workers communicate using native messaging. Ask for file pointers and failed/unverified cases. Configure narrowly scoped read permissions and workspace. Do not turn on blanket tool approvals to work around a denied action.
- Archive only approved result summaries, exact refs, CLI version, elapsed time, worker count and event/receipt evidence. Do not publish account identifiers, raw provider traces containing secrets, or private reasoning. A provider returning a success code alone is not evidence that a swarm ran. Confirm tool invocation/worker completions and validate findings independently; reviewer output cannot approve code, cryptographic trust or releases by itself.
- Models may propose regression tests, but an independent deterministic verifier and actual test results decide. If a CLI refuses permissions or quotas expire, record the limitation; continue offline review and never claim the unavailable run completed.

## 5. Optional runners, no privileged default
Use the local Nexus executor for ordinary finite jobs. GitHub Actions is an optional fresh-machine test host and batch compute adapter, not a permanent worker or the only execution path. Use documented Stage 6 (20 matrix jobs), Stage 20 local Studio proof or a small single-job demo. Do not dispatch 20 jobs just to audit repository source. Explicitly authorize runtime, budgets, inputs, network, artifact retention and destination before dispatching.
- Public CI: fixture-only, least privilege contents: read, pinned actions, no private secrets, bounded timeout, no untrusted code with owner credentials. Separate manual privileged broker/deployment from public workflows. Do not run fork pull requests on trusted self-hosted nodes.
- Vercel/Supabase are optional hosted orchestration/coordination adapters. No service account is required for public local mode. Use independently scoped accounts in a fork if explicitly authorized. Provider hosted lifetime/quota constraints are not part of the core.
- Each execution receipt should capture exact source SHA, runtime and model hashes, job ID, worker capability, input digest, bounded resource usage, output digest, verification result and failure/abstention. Keep private material out of logs/artifacts. Reproduce using original inputs and verifier; receipts alone do not reconstruct missing data. Distinguish historical result, current running job and unqualified feature.
- See existing [agent broker source](https://github.com/SouthPaw302/NeuralMesh/blob/61edf760961e39e3d02787f24cbd0deec22d71af/.github/workflows/agent-bridge.yml) for owner workflow event guards, not a public demo template. GitHub's [secure-use guidance](https://docs.github.com/en/actions/reference/security/secure-use) applies.

## 6. GodRender sample and HS trust
GodRender Studio on a supported local host with Python, Git, FFmpeg, appropriate Godot/runtime resources:
```sh
git clone https://github.com/SouthPaw302/GodRender.git godrender-demo
cd godrender-demo
git checkout --detach dc6ad2a41100d774be558abb5ff4211170d375c2
python tools/verify_consolidation.py
python godrender_boot.py
python studio/stack.py
```
Open http://127.0.0.1:8080. Boot is an attestation gate, not film acceptance. For distribution, restrict release fixtures to provided or rights-cleared original source, silence or original authorized audio, and short reproducible motion/QC proofs. Test under the exact public environment independently; no live production authority, private media, or historical assets assumed. See [GodRender README](https://github.com/SouthPaw302/GodRender/blob/dc6ad2a41100d774be558abb5ff4211170d375c2/README.md). 
HS verification, storage and signed receipts remain optional independently reviewed modules. Run only disposable examples per [ST09 evidence](https://github.com/SouthPaw302/HeterogeneousSecurity/blob/research/hs-verifier-models/docs/research/HS-ST09-ANDROID-NATIVE-RESULTS.md); real recovery keys, witness identities, passphrases and protected backups stay off public systems. Do not infer physical independence from a same-host test.
