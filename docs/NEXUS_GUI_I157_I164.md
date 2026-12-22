# I157–I164 — simplified NeuralMesh interface (candidate)
Base main: c24250a994c9bf1b1038751b140060be432e9c94. Recovered the documented I101–110 workspace design without replacing the I155 native Nexus signed gateway or existing model/worker selectors. No changes to live application credentials, provider scopes, workflows, production branches or model weights.

## Scope and evidence
| Step | Candidate status |
| --- | --- |
| I156 | Existing I156 Brain snapshot, known calibration and model vault restored; a new native N45 ledger job completed locally. |
| I157 | Graphite/cream presentation and four everyday destinations: Chat, Projects, Knowledge, How to use. Settings and Advanced are separate. |
| I158 | Same mounted conversation and task draft across views; optional existing browser history, restored after reconnect. Existing execution and checkpoint controls preserved. |
| I159 | Search first; optional graph disclosure defaults to the records library. Existing authenticated search route unchanged; live private Drive search not verified by this local test. |
| I160 | Seven actual app/workspace destinations and task draft export/handoff to chat. GodRender points to its native Studio; Lume retains its local-only status. Drafts expressly do not invoke other app jobs. Direct credentialed app execution is not claimed. |
| I161 | Settings & accounts shows owner status and lock. OpenAI is explicitly disconnected. Official website Sign in with ChatGPT requires an approved OAuth client, exact callback and production session store; no credentials or tokens configured. No paid API activation. |
| I162 | Actual existing owner-only Nexus status and model vault reached over a signed loopback gateway with restored, verified adapter bytes. Existing job diagnostics and controls accessible. Live long-lived HTTPS gateway, model activation, remote training and Pulse execution not qualified. |
| I163 | Interactive task-based help and example compose into the existing chat without dispatch. |
| I164 | Local browser and regression gate passed; production login, actual paid service, live private data and real-device checks are separate. |
| I165 | Not merged; owner approval and live deployment qualification required. |

The existing provider controls are intentionally not replaced with an unregistered OAuth flow. Official website identity setup: https://developers.openai.com/siwc/website and https://developers.openai.com/siwc/request-client-id . Local open-source ChatGPT-plan authorization is a different integration, not permission to run a hosted website with an unregistered personal OAuth client.

## Reproduction
- `npm install --ignore-scripts --no-audit --no-fund` and `npm run build`; the build reused the pinned MiniLM and existing public wiki.
- `npm test` (21 checks) and `node --test cloud/nexus-status.test.mjs embedded/nexus-client.test.mjs cloud/studio.test.mjs` (11 passes, one real-gateway test skipped without its fixture credentials).
- With original Nexus source checkout d002670d and the restored, independently verified I150 model vault, install Playwright in the dev environment and invoke `cloud/nexus-gui-native-proof.py <restored-state-root> <this-repo> <output.json>`. Set PYTHONPATH to Nexus n02, n30_1_n35, n36_n45, integration_01_10, integration_21_30, integration_111_120, integration_141_145, integration_146_150 and integration_151_155. Set CHROMIUM_PATH to a working local executable. The harness creates a short-lived signed local research host and scoped test keys, copies the restored vault, and runs `cloud/nexus-gui-browser-proof.mjs`. No real owner tokens, production requests, or Actions jobs. Mesh health alone is fixture-backed and all remote submissions are prohibited.
- Actual local results: 25 Chromium checks across desktop/mobile, eight native gateway authorization and isolation checks, no JS exceptions, zero remote dispatch. Real local arithmetic, persistence and actual native research-status GET/model integrity passed. No fake training or provider authorization. Screenshots are local test evidence, not a deployed preview.

## Release gate
One candidate branch update; no main promotion or automatic research reruns. Confirm exact preview deployment and run owner browser checks before I165. Check availability of registered OpenAI application and durable session store separately before implementing hosted identity OAuth.
