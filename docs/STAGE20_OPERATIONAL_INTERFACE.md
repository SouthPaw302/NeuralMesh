# Stage 20 — operational interface and integration

A loopback-only browser application, started from embedded/ with Node 22.13+ and a local SQLite database. Uses the accepted ten-role classifier for automatic routing and the Stage 11 transactional task queue for durable inference results. Adds explicit legacy specialist selection without changing historical task normalization or old automatic routing. Uses the Stage 15 source-validated catalog for scoped retrieval, Stage 17 scheduler for actual grouped batch execution (batch receipts local, separate from episodic queue), Stage 13 graph for bounded inventory reasoning, Stage 14/19 policy for document QA, Stage 16 local candidate feedback checkpoints (no automatic promotion), and Stage 18 opt-in tool gateway. Browser shows model network, live queue status, memory, resource plan and result output. No cloud service, arbitrary tool selection, or arbitrary generated code execution. Local bearer secret, strict same-origin access, fixed static routes, escaped DOM text, bounded request sizes and serialized mutating jobs. No Drive export.

Acceptance: actual browser rendered in Chromium, screenshot of functional interface after real inference; browser task submit, completion and result; automatic expanded/legacy routing, persistence across process restart, catalog retrieval, candidate feedback and unchanged accepted checkpoint, actual grouped resource batch, bounded graph with four models, accepted QA policy, authorized MCP call and denial; auth/default tools disabled, 76 legacy tests, prior memory prefix intact. Public synthetic test data only; screenshots and metrics persisted or attached to workflow. No fake live telemetry or public deployment claim. The scheduler runs grouped jobs sequentially on local machine, not automatic cloud runner dispatch. User can run local application on a machine with sufficient resources; model downloads are opt-in. Stage 20 closes original roadmap only if integration tests pass.

## Verified results

Initial run 46356038955 encountered a Playwright polling helper blocked by the strict content security policy; the browser test was corrected to read DOM text without eval. The accepted [run 46356173737](https://github.com/SouthPaw302/NeuralMesh/actions/runs/46356173737), tested commit 5732f1267bdc3bae9e29b6d1186bf0593fe0485a, passed both jobs, all 13 integration checks and all 76 legacy tests. Actual Chromium renders after real inference are committed under embedded/evidence/stage20/. Browser-submitted sentiment task completed, automatically routed translation completed, catalog search and live recall passed, candidate learning added one feedback event without changing the accepted checkpoint, grouped sentiment batch reused one model for two tasks, accepted focusing policy and four-model inventory graph executed, MCP tool returned 42 and prohibited shell call rejected. Fresh process restored 115 records and 71 candidate events; original 112 records were unchanged. These additional three experiences and candidate event are synthetic test state, not promoted to the original source snapshot. The proof reused known examples for integration, not independent generalization evidence.

## Start locally

Requires Node.js 22.13+ with SQLite support, Python 3 and sufficient free RAM/disk for selected models. In a terminal:

```bash
git clone https://github.com/SouthPaw302/NeuralMesh.git
cd NeuralMesh/embedded
python -m pip install huggingface_hub==0.34.4
npm install --no-audit --no-fund --onnxruntime-node-install-cuda=skip
export NEURALMESH_TOKEN="$(python -c 'import secrets; print(secrets.token_hex(24))')"
export RUNTIME_FETCH_MODELS=1
# Optional read-only tool access:
export NEURALMESH_ENABLE_TOOLS=1
printf '%s\n' "$NEURALMESH_TOKEN"
node studio-server.mjs local.db 8765
```

Open http://127.0.0.1:8765 and enter the printed local token. On Windows PowerShell, use $env:NEURALMESH_TOKEN = (py -c "import secrets; print(secrets.token_hex(24))"), $env:RUNTIME_FETCH_MODELS = "1" and optionally $env:NEURALMESH_ENABLE_TOOLS = "1"; print $env:NEURALMESH_TOKEN and run the same node command from embedded/. First-use model downloads can be large. Private databases and local candidate state are ignored by Git; do not commit them. No cloud deployment, automatic runner dispatch, general autonomous learning, or Drive backup. The Stage 15 catalog is a fixed source-derived index; live observations can be recalled separately. Local resource batch jobs run sequentially and graph execution is local. Stage 20 completes the planned integration prototype, not a production-grade AGI system.

[Rendered network](../embedded/evidence/stage20/cognitive-network.png), [task execution](../embedded/evidence/stage20/task-execution.png), [memory explorer](../embedded/evidence/stage20/memory-explorer.png), [metrics](../embedded/evidence/stage20/metrics.json).
