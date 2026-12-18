# Owner-controlled repository jobs

The owner may request a CI operation on any accessible personal SouthPaw302 repo with a main branch. The API checks GitHub's numeric owner identity, exact repo name and current commit. There is no repository list in browser code. This does not grant access to GitHub. Repositories without a commit, archived projects, and non-main default branches are unsupported.

## Operators

Use Node 22 on a trusted machine with NEURALMESH_JOBS_TOKEN or the existing NEURALMESH_GITHUB_TOKEN. The imported server function runJob in sdk/jobs.mjs takes a structured request. It never executes generated commands. Do not pass owner tokens into a prompt, browser, issue or workflow input.

```sh
node sdk/jobs.mjs GodRender inspect
node sdk/jobs.mjs GodRender check MAIN_SHA
node sdk/jobs.mjs GodRender status RUN_ID
node sdk/jobs.mjs REPO snapshot MAIN_SHA
node sdk/jobs.mjs REPO snapshot-status MAIN_SHA:RUN_ID
```

For a deployed server, POST the same JSON to /api/jobs with Authorization Bearer NEURALMESH_ACCESS_TOKEN. Only production main may serve Vercel requests. Existing inference project tokens are excluded. This is an explicit operator action outside chat inference. An agent without owner credentials should use the target's jobs/README.md issue route or an owner-controlled integration, never ask for a raw token.

| Body | Meaning |
|---|---|
| {"repo":"GodRender","op":"inspect"} | Report reviewed route names available and current main SHA. Discovery does not prove write access. |
| {"repo":"GodRender","op":"check","base":"FULL_SHA"} | Dispatch the target's agent-check.yml on main. |
| {"repo":"GodRender","op":"status","run":123} | Return execution state and actual run SHA. Compare to requestedBase. |
| {"repo":"GodRender","op":"snapshot","base":"FULL_SHA"} | Verify one root Git tree on NeuralMesh, even without the target adapter. |
| {"repo":"GodRender","op":"snapshot-status","base":"FULL_SHA","run":123} | Verify the run belongs to the requested snapshot and return status. |

The synthetic score-fixture is restricted to GodRender. sync-soak and automix-test are restricted to Libertas0. Same schema as check. No automatic retry after a dispatch. Compare the returned run SHA with the saved base before accepting a native result because GitHub resolves main at dispatch. Reconcile an uncertain POST through Actions before submitting again. Owner HTTP dispatch returns the run ID directly. File-ledger receipts are for issue and file submissions.

## Permissions and privacy

- Prefer a dedicated, revocable credential held only on the server. Grant Metadata and Contents read on included targets. For central snapshot dispatch grant Actions write on NeuralMesh. Workflow discovery and native dispatch require Actions read and write respectively in the target. Use separate scoped credentials or installations where practical. No Contents write is required for direct dispatch. Check organization, repo and workflow policies individually.
- The snapshot sender and NeuralMesh Actions require the existing matching NEURALMESH_BRIDGE_KEY (64 hex characters). A derived key separates these packets from chat. No target token, target checkout, executable or raw file content is sent to the central job. The job receives compressed authenticated root tree metadata. Run times, encrypted size and repeated snapshot IDs are visible in public Actions. Use only where this disclosure and processing are appropriate.
- Verification recomputes the Git root tree object ID from its mode, path and object IDs. This checks snapshot consistency only. It does not build, test, authenticate authorship, archive blobs or verify each subtree. Truncated, oversized or malformed inputs fail closed. Limit is 60,000 encoded characters. Keep project-specific tests on target runners.
- Each installed repository uses its own ephemeral GITHUB_TOKEN for the issue and file broker. No shared personal credential should be copied into repositories. Apply the protections in jobs/README.md. Use the portable client install-pr against each reviewed target to add the full protocol. Never assume all-repository selection grants Issues, Contents or Actions write.
- To disable remotely, remove the endpoint or revoke its credential including any fallback. Disable repository-snapshot.yml to stop central jobs. Remove target triggers separately. No changes to /api/connect, /api/mesh or the inference policy.

## Acceptance

Run node --test cloud/lib/jobs.test.mjs and python -I .github/agent/test_bridge.py. Post-merge check the actual server deployment and secrets, inspect one public and one private target, verify snapshot and snapshot-status, then a native check and status. Test issue submission from the actual Claude connector. Report missing privileges separately from failures. No release authority follows from a successful check.
