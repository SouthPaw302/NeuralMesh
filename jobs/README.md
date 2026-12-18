# Agent jobs v1

An agent with repository read and branch push access can request an approved check and read its receipt without Actions tools. No conversation history or vendor SDK required. Use for repository development and tests. This is a proposed installation until merged and verified.

## File-only protocol

1. Read the latest main commit SHA. Pick a fresh lowercase UUID without hyphens (32 hex characters). Create branch `agent-request/<id>` from that SHA.
2. Add exactly one new UTF-8 file `jobs/requests/<id>.json` (maximum 1024 bytes) as one commit, then push. Substitute the real ID and main SHA. Use a normal commit message without CI skip directives. Never submit credentials, media, commands, arbitrary paths or provider URLs.

```json
{"v":1,"id":"0123456789abcdef0123456789abcdef","op":"check","base":"0123456789abcdef0123456789abcdef01234567"}
```

3. Read `jobs/receipts/<id>.json` **on branch agent-receipts**. The first result may take several minutes. Missing means unknown. Check the signal and broker in Actions if missing. A reserved or submitted receipt does not prove execution succeeded. Check source, base, run, attempt, status and URL. Artifact IDs and failed job IDs help a reviewer locate evidence. No raw logs, media, or download credentials are put in receipts.
4. To refresh or cancel, submit a new ID from current main, with op `refresh` or `cancel` and one additional field `target` containing the original ID. Read the original receipt again. Cancellation is asynchronous. For a stale request use a new ID and current base. Never automatically resubmit an unconfirmed dispatch. Reconcile the Actions history first. No automatic deletion of request branches. Clean up only after review. Do not merge requests.

## Operations and limits

| Operation | Scope | Execution |
|---|---|---|
| check | All installed repositories | Git connectivity and protocol tests. Includes GodRender import verification, NeuralMesh SDK/API checks or LibertyDJ sync tests where applicable. |
| score-fixture | SouthPaw302/GodRender | Existing ACE-Step synthetic fixture, 40-minute child limit. No supplied manifest, release or Director action. |
| sync-soak / automix-test | SouthPaw302/Libertas0 | Existing SYNC soak or Module 18 test workflow on main. |
| reasoning-fixture | SouthPaw302/NeuralMesh | Fixed public shifts reasoning benchmark through the existing distributed mesh; no private memory or secrets. |
| brain-verify | SouthPaw302/NeuralMesh | Read-only authorized Drive restore, SQLite integrity, source relations and private search checks. Boolean results only. |
| brain-context-verify | SouthPaw302/NeuralMesh | Verify scoped search across two existing projects, source provenance and unknown-project isolation; boolean output only. No private context returned. |
| brain-result-one | SouthPaw302/NeuralMesh | Return one stored NeuralMesh knowledge row with its same-project source to an owner-authorized pending file. |
| brain-result-fixture | SouthPaw302/NeuralMesh | Fill a preallocated, owner-owned JSON file for the request with a synthetic NeuralMesh result. Only the request ID is dispatched. |
| refresh / cancel | Existing linked jobs | Recheck a known bot dispatch or request its cancellation. |

This interface exercises reviewed main. It does not execute proposed branch code. No production render, promotion, push to main, release, secret-bearing job other than the explicitly bounded brain-verify, brain-context-verify and synthetic brain-result-fixture operations, arbitrary shell command or cross-repository credential is enabled. GodRender's production boot, validation and Director review still apply. The score fixture can consume substantial compute. Start with check.

## Private result fixture

Before submitting the request, use the owner account to upload `<id>.json` as application/json in NeuralMesh-Private-Results. Its initial bytes are Python `json.dumps({"request_id": id, "state": "pending", "project": "NeuralMesh"}).encode()` (no newline). The writer checks both ACLs and updates that existing file. The owner supplies storage in My Drive and hands the pending file to the runner until completion. Runs for each request are serialized. For synthetic qualification, when Drive omits an ETag the runner rechecks the file version and checksum immediately before upload. This fallback cannot exclude a simultaneous manual edit and is disabled for private payloads. Read it through the connected Drive account and match the request ID, project, commit and run to the execution receipt. This operation never opens the database.

For a real record, append `"operation": "brain-result-one"` to the pending JSON object before encoding. Use that operation in the bridge request. The runner verifies a rejected stale write before transmitting a record. The Drive file carries the record checksum and source, and the receipt carries execution metadata.

## Installation and verification

This package is portable. In a trusted checkout with Python 3.10+ and authenticated GitHub CLI, run the following with an approved owner/repo. Install requires workflow, contents and PR write access. The submitter needs branch/contents access only. No token should ever appear in a request.

```sh
python -I .github/agent/test_bridge.py
python -I .github/agent/client.py OWNER/REPO install-pr
# Only after inspecting that target and its rules
python -I .github/agent/client.py OWNER/REPO install-pr --apply
# After separate PR approval and merge in that target
python -I .github/agent/client.py OWNER/REPO check --apply
python -I .github/agent/client.py OWNER/REPO read --target REQUEST_ID
python -I .github/agent/client.py OWNER/REPO refresh --target REQUEST_ID --apply
```

Installation creates one draft PR per explicit target, never merges, and refuses existing package paths or an incomplete tree. Inspect push/deployment triggers before installation. Exclude agent-request/* and agent-receipts from unrelated deployments. Check Actions policy, bot writes, branch protections, minutes and storage costs. Keep private repo names and content out of public receipts. Empty repos need an initial reviewed main commit. Historical or archived projects require separate owner direction.

The PR check runs offline protocol tests. After merge use a real check, compare status and SHA to Actions, rerun the signal to verify no second dispatch, test a malformed request and confirm a rejection. Check completion delivery. If follow-on events are suppressed, refresh explicitly. Validate cancellation on a disposable test job. Record the evidence before enabling more operations. Change the route table and broker workflow name filter together during review.

## Trust boundary and recovery

- The push signal requests no permissions or secrets. The workflow_run broker is loaded from the default branch and checks out only trusted broker code. It fetches the submitted blob through GitHub's API and never executes or checks out the request tree. Do not add artifact extraction, cache restore, user shell input or pull-request checkout to this privileged job.
- This is for trusted collaborators. Repository write access can affect other workflows. Before enabling, protect main, workflow files and broker code, restrict ledger writes to the trusted automation, and isolate production credentials behind reviewed environments. Verify these controls with repository administrators. A JSON schema alone cannot confine a malicious repository writer. Receipts are operational records, not approval or independent attestations.
- The broker uses the repository-scoped Actions token with contents and Actions write. On first request it creates agent-receipts from trusted main. It reserves each ID through create-only writes before dispatch and indexes run IDs for completion updates. Simultaneous updates can conflict. Use refresh after transient status errors. Protect the ledger from deletion or rewriting. If the broker stops after reserving but before saving the run ID, inspect the broker and child histories before retrying. No exactly-once guarantee after manual ledger changes.
- Dispatch uses API version 2026-03-10 and requires a returned workflow_run_id. GitHub resolves main at dispatch time. A concurrent main update can race the preflight. A different run SHA is rejected during reconciliation, even if execution has begun. Only reviewed main and non-production checks are eligible. Missing permissions, disabled Actions or an unsupported API require operator review.
- For rollback disable Agent request broker and Agent request signal, cancel outstanding work separately and preserve receipts for audit. Original manual workflows are unchanged.
