# I21–I30 — authorized orchestration and federation

Additive host boundary, no changes to existing NeuralMesh UI, default models, scheduler, worker protocol or main. The user's OpenAI API opt-out stays in effect. No ChatGPT session token reuse, browser automation, auth bypass, or arbitrary shell/remote dispatch.

| Step | Scope |
|---|---|
| I21 | Host-issued signed short-lived requests; existing authenticated host must issue them. |
| I22 | Role, repository and operation allowlist; durable nonce reservation; reject tampering/replay. |
| I23 | Additive Node server adapter; opt-in, server-side configuration; no sandbox inside NeuralMesh. |
| I24 | Reuse I05 repository-bound isolated brains and N37 durable task ledger. |
| I25 | Directed grants, explicitly selected owned packet hashes; N21 verification; no transitive transfer. |
| I26 | Reuse N32 host-measured bounded local process scheduler; no implicit remote dispatch. |
| I27 | Existing GitHub jobs/requests v1 reviewed-main check plan only; no duplicate privileged broker. |
| I28 | N35 content-addressed project archive and verified restoration. |
| I29 | Synthetic hosted prepare/consume across separate runners; authorized connector readback verified separately. |
| I30 | One additive branch commit, preserve checkpoint and receipt, no deployment. |

Host config: a trusted operator passes an existing state directory containing I05 brains, a server-owned policy, and unique independent per-principal random keys via environment variables NEXUS_KEY_<UPPERCASE_NAME> (hex, at least 32 bytes). Never expose these to browser/client code or model outputs. Multiple distinct principals must not map to the same environment key. Set NEXUS_ORCHESTRATION_ENABLED=1, NEXUS_STATE_ROOT, NEXUS_POLICY_PATH and optionally NEXUS_PYTHON in a trusted server environment. Use invokeNexus from host-adapter.mjs only after the host has verified the caller with its existing auth. HMAC provides request integrity and a scoped machine credential, not user authentication or an OAuth login. Production host authentication/credential provisioning/deployment remains outstanding.

Policy contains principals -> canonical owner/repository -> roles/ops, exchange -> directional canonical source/destination pairs, bridge -> allowed reviewed-main SHA. Signed request body includes v, principal, nonce, issued, expires, repo, role, op, args. No caller-supplied local root, key, path, URL, shell, or arbitrary command. Request budget 128KB; nonce reserved before operation; failure/interrupt requires reconciliation, never automatic redispatch. Replay ledger is host-local and outside the project archive; do not restore a stale replay ledger or reuse keys after host rollback. Key rotation/revocation is operator-managed. Concurrent usage is bounded per request, not an account-wide quota or production rate limiter. Host-owned files and process isolation remain essential.

Exchange is restricted to project-owned verified packets selected individually by hash, with an explicit directed grant. It does not alter the destination manifest or grant future access; access revocation prevents new transfers but does not delete previously imported data. Snapshot may contain imported private records, so the owner must explicitly authorize its storage. Synthetic CI only publishes fixture data and never keys/replay DB. No real project data transferred by CI.

Run `OPENBLAS_NUM_THREADS=1 python nexus/integration_21_30/qualify.py prepare --out /tmp/new-proof`, then use consume with --archive, --handoff, --out on a clean host. Actual production integrations, supported interactive OpenAI auth, live remote dispatch of new operations and unattended owner Drive sync remain unqualified. Existing GitHub broker check is only emitted as a reviewed-main plan, never pushed automatically.
