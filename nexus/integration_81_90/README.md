# I81–I90 — operational integration audit and selective release

Original I80 tree audit: main 582 tracked non-tree entries; sandbox-brain 706; 124 additions, two existing files changed, zero removals. Added files were all Nexus code or Nexus-specific workflows. The older two hooks called a local Python SDK using the legacy unbound brain; they covered only explicit arithmetic recording. I21/I50/I60/I70/I80 hosts had qualification but were not wired to the production request path. The original I01–I70 roadmap is historical, not production attestation.

| Step | Result |
|---|---|
| I81 | Pin I80 checkpoint and audit exact live Git trees |
| I82 | Trace owner auth, project auth, cloud worker and swarm call paths |
| I83 | Replace old local-only hook with opt-in auth-only Node transport |
| I84 | Extend existing delivery host with scoped capability discovery and typed addition |
| I85 | Connect existing durable task ledger and model-router specialists through signed calls |
| I86 | Connect Pulse and imported verified packet access through scoped calls |
| I87 | Connect signed I70/I80 relay with opaque canonical wire bytes across Node/Python |
| I88 | Reuse existing stateless NeuralMesh Project Connect via Nexus client |
| I89 | Build selective main-based release candidate + existing production regression |
| I90 | Consolidated evidence, archive, merge handoff and rollback plan |

## Actual connected paths
- Existing owner authentication and encrypted runner envelope stay authoritative; cloud-chat and math specialist call the remote addition hook only for explicit recordExperience=true and bounded integer addition. Swarm invokes it on at most the first slot; retries can repeat the same stable row without a second experience. No user chat/history or external project request is transmitted. Existing answer remains authoritative; failed or disabled Nexus does not interrupt it.
- Generic auth-only client accepts operator-signed/authorized operations. Gateway reuses DeliveryHost -> FederationHost -> SpecialistHost -> PulseHost -> Host. A real local network proof traverses durable tasks, actual learned small specialist router, Pulse feed, I70 exchange, I80 acknowledgement, and scoped chat readback. Synthetic project identities, no live remote service, no genuine production chat or model-inference benchmark here.
- Wire operations preserve Python canonical bytes (including float forms) across JavaScript; base64 is a transport encoding, not encryption. Every wire operation requires both it and corresponding underlying host grant. Existing I70/I80 signature and receipt verification still apply. Wire requests >128 KB rejected; not a bulk media transfer mechanism.
- Existing project Connect is stateless, authenticated with project key, and refuses owner memory/learning. Nexus-side mesh-client wraps existing /api/connect, no endpoint changes. Real credentials and live calls still need explicit provisioning/qualification.
- Training and model adapters remain lab-side, not auto-promoted. Google Drive archive/restore remains connector-mediated; no new automated service-account sync. Existing runner workflows and Second Brain remain untouched except explicitly scoped env variables on three execution steps.

## Main merge procedure
DO NOT merge sandbox-brain wholesale. Main release candidate is based directly on the exact main commit. Only embedded/nexus-client.mjs, its test, two minimal chat/swarm hook edits, existing stage21 workflow credential-env additions and the release gate workflow. Research runtime, historical models and standalone Nexus workflows remain sandbox-brain. Neither default model, existing API/GUI, project auth, swarm scheduler, Drive restore nor existing workflow jobs are replaced. Default disabled: NEXUS_REMOTE_ENABLED must be exactly 1; production main workflow dispatch only; each role gets its own principal/key. No sandbox on NeuralMesh.

1. Qualify candidate and sandbox integration. Verify exact tree diff (all other main blobs unchanged).
2. Review candidate PR against current main. If main moved, rebase/rebuild from new main and repeat qualification. Use merge/squash only for reviewed candidate, not force push.
3. Keep feature disabled. Merge after owner authorizes production change. Verify deployment and existing chat/project health on actual production branch.
4. Provision separate Nexus-owned long-lived compute host with HTTPS reverse proxy routing only /v1/operation to loopback gateway, bounded connections/rate limits and no public state file access. Operator supplies reviewed project/operation grants, approved keys, state root, latest policy, signed delivery config and backup. No browser login or OpenAI. Keep remote role keys secret; distinct machine credentials on Nexus host and NeuralMesh runner. Set NEXUS_REMOTE_ENDPOINT, principal variables, role secrets only after host readiness; keep feature disabled until approved. Reverse project Connect needs its own project token.
5. Enable one role for canary after live provisioning; verify opt-in owner chat vs unmodified fallback, correct receipt, disabled external-project path, timeout, audit trace, then specialist/swarm. Do not auto-enable learning or Pulse writes via chat. To rollback, disable flag immediately and revoke corresponding host grants/keys; revert release commit if needed. Restore Nexus state only with latest policy and replay/ledger reconciliation. Main remains untouched until approval.

The gateway is loopback-only; local plaintext proof explicitly enabled for tests. Production client rejects plaintext and redirects. TLS ingress, real host and production credential management remain deployment prerequisites; do not expose the raw gateway publicly. Four concurrent host handlers bound execution only; ingress rate limiting remains required. No exactly-once cross-host guarantee or remote model reasoning warranty.

**Connector blocker:** ref updates containing existing stage21-chat workflow edits failed with an internal error. The publishable candidate keeps that workflow unchanged, with the intended environment-only change retained as stage21-auth-env.patch. The workflow must be reviewed/applied by an authorized maintainer and qualified before release. Cause unknown; no claim that a permission check specifically caused the error. No auth workaround attempted.
