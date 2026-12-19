# NeuralMesh external connection, version 1

Stage 27 candidate. This is a small server-to-server interface inside NeuralMesh, not a new inference framework. The existing owner cabin and /api/mesh are unchanged for callers. No other repository is modified.

## Configuration (deployment owner)

The production endpoint will be https://neuralmesh-ten.vercel.app/api/connect after release. Until then it is not a production API. Configure NEURALMESH_PROJECT_KEYS as a JSON object of project slug -> lowercase SHA-256 digest of a distinct high-entropy token. Generate a token locally with crypto.randomBytes(32).toString('base64url') or secrets.token_urlsafe(32). Store the raw token only in the calling project's server-side secret store and its SHA-256 hex digest in NeuralMesh's Vercel environment. Do not share the owner token or bridge key. No credentials are created or installed by this change. Remove a digest to revoke it, or replace it to rotate it and redeploy. Keep the bridge key stable for pending request IDs; rotation invalidates access to existing encrypted responses. No browser credentials or CORS support.

### Add a project without editing the existing list

Instead of changing `NEURALMESH_PROJECT_KEYS`, add a server-side
`NEURALMESH_PROJECT_KEY_<PROJECT_SLUG>` variable that contains **only** the
lowercase 64-character SHA-256 digest. Uppercase the slug and replace hyphens
with underscores: `earth-observatory` becomes
`NEURALMESH_PROJECT_KEY_EARTH_OBSERVATORY`. Keep the raw token solely in that
project's secret store. Legacy entries stay authoritative for the same slug;
a standalone entry cannot replace one. Standalone digests must not be reused by
another project. A bad standalone value doesn't disable valid legacy entries.
This works only on a deployment running the standalone-key support.

## REST contract

Send Authorization: Bearer PROJECT_TOKEN and X-NeuralMesh-Project: PROJECT_SLUG. GET /api/connect?version=1&health=1 checks configuration and workflow availability. POST /api/connect with JSON:

    {"version":1,"id":"01234567-0123-4123-8123-0123456789ab","message":"Explain the evidence","mode":"auto","context":"","history":[]}

Supply a fresh UUID per logical request; persist it before dispatch. For a network error, poll that same UUID first; never automatically resubmit an ambiguous request with a new UUID. The inherited bridge de-duplicates existing recent workflow runs, not a durable exactly-once queue. GET /api/connect?version=1&id=UUID&activity=1 polls. Supply runId once known for direct lookup. A 202 means submitted, not completed. On completed success only accept the answer field; check quality and execution metadata. An explicit error means unusable result. Queued, awaiting-run, result-pending and in_progress are nonterminal. Results have existing short artifact retention; save authorized results in the caller.

Version 1 accepts the existing non-knowledge modes, bounded message (2000 chars), context (4000), up to six user/assistant history messages (1000 each), and total request <=9000 characters. Project identity is authenticated before dispatch, internal UUIDs are HMAC-derived from project and caller UUID, and polling is restricted by the same identity. GitHub artifacts remain encrypted and provenance checked. The API returns only final answers, qualification, quality and selected execution metadata. No private journal, trace, preview, memory writes, owner Brain reads, feedback, research dispatch or shared credentials. The authenticated external request is marked stateless before the runner executes; private Drive restore and learning writes are disabled. Projects must supply their own authorized context.

## Clients

Copy sdk/neuralmesh.mjs (Node 22, no dependencies) or sdk/neuralmesh.py (Python standard library) into an authorized server application. Use environment variables for secrets. Both expose health, submit, poll, wait; no automatic POST retry.

JavaScript:
    import {NeuralMeshClient} from './neuralmesh.mjs';
    const mesh = new NeuralMeshClient({project:process.env.NEURALMESH_PROJECT,token:process.env.NEURALMESH_PROJECT_TOKEN});
    const submitted = await mesh.submit('Explain this result');
    const result = await mesh.wait(submitted.id,{runId:submitted.runId});
    console.log(result.answer.output);

Python:
    import os
    from neuralmesh import NeuralMeshClient
    mesh = NeuralMeshClient(os.environ['NEURALMESH_PROJECT'],os.environ['NEURALMESH_PROJECT_TOKEN'])
    submitted = mesh.submit('Explain this result')
    result = mesh.wait(submitted['id'],run_id=submitted.get('runId'))
    print(result['answer']['output'])

## Scope and qualification

Stage 27 implements project-specific inference authorization, not separate project memory stores, persistent quota enforcement, service-level guarantees or an MCP server. It inherits runner limits and existing queue/dispatch behavior. Use only authorized development/research workloads permitted by infrastructure terms. No new provider or database. Tests cover scoped credentials, encrypted request metadata, cross-project poll isolation, owner-feature rejection, SDK request contract and existing protocol regression. A hosted authenticated end-to-end test still requires deployment and owner-provisioned project credentials. Stage 26 release gates must be evaluated separately before merging this candidate.

## Reconciled release candidate and revision isolation

The project bridge fails closed unless production is main or the explicitly supported operational-release preview, with a full Vercel Git commit SHA. Health and dispatch additionally check the live branch head; the encrypted request carries expectedCommit, which the runner validates before memory restoration. A deployment mismatch returns 503 rather than dispatching to the older owner-only runtime. Polling is scoped to the deployment revision and project UUID; save pending results before redeploying because cross-revision retrieval is not supported by this contract. The existing owner endpoint retains its behavior. Missing planner isolation output cannot enable Drive restoration: only an explicit false output enables owner memory restore.

The combined revision has not yet been deployed. The previous Stage 26 scientific and speed gates remain archived as failed; the proposed operational acceptance is separate. Production activation requires authenticated Vercel smoke testing with owner-provisioned credentials and a matching runner revision.
