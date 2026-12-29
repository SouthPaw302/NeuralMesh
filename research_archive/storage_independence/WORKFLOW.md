# Nexus storage research — ordered workflow

Owner direction, 2026-12-29: requests marked "log" are recorded at the end of the workflow/backlog unless they are a necessary dependency for the active task or the owner explicitly changes priority. Do not interrupt current work merely because a new idea is logged. Distinguish planning from implementation authorization.

## Current order

1. **SI04:** portable content-addressed local storage and exact restore — qualified synthetic pilot.
2. **HS-ST01–ST03 / SI05:** hybrid encrypted storage, independent stress test and architecture review, authenticated manifest and signed checkpoint witnesses, exact fresh encrypted replica restore — qualified synthetic pilot.
3. **HS-ST04:** owner-only key provisioning, offline backup challenges and detached signatures — qualified on Linux with disposable keys.
4. **Owner offline signing and recovery workflow:** active. Complete tooling and independent qualification for trusted pin assembly, separate signature handoffs, two independently pinned witness challenge responses, exact restoration, and fail-closed stale or wrong pins. No real key generation on an ephemeral worker.
5. **Physical owner key ceremony:** when owner-controlled hardware and separate removable storage are available, provision genuine recovery/signature/witness identities, verify independent physical backups, and encrypt the preserved Genesis checkpoint. Keep raw recovery/signing keys local.
6. **HS trained verifier model expansion:** previously logged project goal; reuse existing synthetic-trained classifier, develop protocol/anomaly/reviewer models with deterministic verification gates. No deployment until independent qualification. Can proceed independently while physical provisioning is blocked.
7. **SI06:** [HS-governed device mesh](SI06-DEVICE-MESH-PLAN.md) — logged later, appended to backlog, not active. Research and test an overlay only once preceding work has concluded or its dependency takes precedence and the owner authorizes starting device work. No network changes.

Production migration is a separate explicit decision. No provider-bound key custody, unsafe fallback, or unauthorized production changes.
