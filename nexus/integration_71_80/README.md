# I71–I80 — Reliable federation delivery
The original I01–I70 roadmap ended at live federation. This extension adds operator-controlled reliability without changing production NeuralMesh, existing host operations, or OpenAI.

| Step | Implementation |
|---|---|
| I71 | Pin I70 baseline, explicit extension plan |
| I72 | Durable content-addressed SQLite outbox |
| I73 | Exclusive bounded delivery leases and attempts |
| I74 | Destination-signed receipt tied to exact transfer and packet hashes |
| I75 | Retry after lost acknowledgement, I70 idempotent receiver |
| I76 | Operator-pinned active/revoked key registry and monotonic policy revision |
| I77 | Opt-in existing signed-host extension; scoped operations and kill switch |
| I78 | Ledger backup, destination brain restore, controlled reconciliation |
| I79 | Concurrent failure/recovery and prior federation regression |
| I80 | Consolidated sandbox-brain commit, CI evidence, private checkpoint |

Usage is via the existing trusted host: construct DeliveryHost with server-owned delivery_db and delivery_config alongside the existing FederationHost settings. The host must grant each delivery-* operation explicitly. Chat can query its own outgoing status only; specialist/swarm roles may perform permitted operations. No arbitrary commands, URLs, or credential paths from callers. Separate hosts may use separate outbox DBs and configure matching pinned public keys. The operator copies the signed envelope and returned ack through an approved transport. There is no new queue service, deployment, automatic scheduler, or public endpoint.

Policy config: revision (strictly increasing for changes), enabled, grants (subset of host exchange), keys mapping canonical repo to public PEM path, SHA-256 pin and active/revoked state, max_attempts (1–8), lease_seconds (1–120). Trusted operator owns config and signing key files. A key rotation replaces the pin in a new revision; old queued work does not automatically re-sign. Revoked key rejects later sends/receipts. Existing I70 permissions are unchanged; the delivery kill switch controls only the new delivery operations. To stop all federation, revoke host's old federation operations separately. Rollback protection depends on preserving the current ledger and policy anchor, not restoring a stale copy in isolation.

Enqueue exact I70 envelope; claim returns exclusive lease and its envelope; transport it through authorized infrastructure; receive durably imports the I70 packet and signs the receipt; acknowledge verifies destination key, transfer digest and packet scope. Retries must use same unexpired envelope. Release requires current lease token. After expiry or exhausted attempts, reconcile before any explicit reissue. A crash after receiver commit but before acknowledgement is recovered by retry while the envelope is valid; destination I70 idempotency prevents a second insert. Signed acknowledgement attests the configured receiving key's claim, not remote model reasoning. No exactly-once transport guarantee.

Backup contains queued signed data and must stay private. Restore ledger and affected project brains plus existing host replay state and latest policy before enabling dispatch. Restore across hosts is not transactional; reconciliation is operator-controlled. Do not restore an old policy/ledger to bypass revocation. No persistent private keys or private data in public CI. Public qualification uses synthetic digest tasks with ephemeral keys, real cryptography/SQLite and the prior I70 regression. Actual production rollout and inter-repo service deployment are not performed.

I70 regression uses the public reference set observed at the I70 checkpoint (not a fresh discovery). This avoids unauthenticated GitHub API rate limits while exercising the actual signed import and Node host. The first I80 runner passed the new checks but hit HTTP 403 in fresh I70 discovery; this corrected workflow retains full transport checks and labels the input as previously connector-verified references.
