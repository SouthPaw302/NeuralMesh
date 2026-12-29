# Nexus storage research — ordered workflow

Owner direction, 2026-12-29: requests marked "log" are recorded at the end of the workflow/backlog unless they are a necessary dependency for the active task or the owner explicitly changes priority. Do not interrupt current work merely because a new idea is logged. Distinguish planning from implementation authorization.

## Current order

1. **SI04:** portable content-addressed local storage and exact restore — qualified synthetic pilot.
2. **HS-ST01–ST03 / SI05:** hybrid encrypted storage, independent stress test and architecture review, authenticated manifest and signed checkpoint witnesses, exact fresh encrypted replica restore — qualified synthetic pilot.
3. **HS-ST04:** owner-only key provisioning, offline backup challenges and detached signatures — qualified on Linux with disposable keys.
4. **HS-ST05 owner offline signing and recovery workflow:** [qualified](https://github.com/SouthPaw302/HeterogeneousSecurity/blob/research/pq-storage-nexus/docs/research/HS-ST05-OFFLINE-WORKFLOW.md), six executable CLI tests and 21 signed-vault regressions. Trusted pin assembly, detached signer and witness file handoffs, two fresh challenge responses and exact restore tested with disposable keys. No real key generation on an ephemeral worker.
5. **Physical owner key ceremony:** when owner-controlled hardware and separate removable storage are available, provision genuine recovery/signature/witness identities, verify independent physical backups, and encrypt the preserved Genesis checkpoint. Keep raw recovery/signing keys local.
6. **HS-ST06 verifier research:** [three trained specialist models and benchmarks preserved](https://github.com/SouthPaw302/HeterogeneousSecurity/blob/research/hs-verifier-models/docs/research/HS-ST06-RESULTS.md). Engineering batch complete; no broad promotion. Protocol and reviewer failed preregistered shifted-holdout gate; anomaly passed narrow gate then failed harder frozen challenge. Deterministic enforcement unchanged. Further model development is separate. Physical owner-key and backup ceremony remains the next vault dependency.
7. **SI06:** [HS-governed device mesh](SI06-DEVICE-MESH-PLAN.md) — logged later, appended to backlog, not active. Research and test an overlay only once preceding work has concluded or its dependency takes precedence and the owner authorizes starting device work. No network changes.

Production migration is a separate explicit decision. No provider-bound key custody, unsafe fallback, or unauthorized production changes.
