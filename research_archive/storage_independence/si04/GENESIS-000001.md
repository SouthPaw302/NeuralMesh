# Nexus vault genesis — message 000001

Date: 2026-12-29. Owner-approved genesis designation. The payload is held in the owner's private checkpoint `NEXUS-GENESIS-000001.zip`; it is intentionally not published in this repository.

- Entry ID: NEXUS-GENESIS-000001
- Sequence: 1 (reserved across the new message-vault generation)
- Payload SHA-256: `56c950820a64f00e459da80fe2c59a66874646fbc9af95e693ff9bbb99e24ee3`
- Payload size: 1033 bytes.
- SI04 adapter revision: `1f78c2018e0914a558f932877c9c3db92883f4fe`
- Primary logical vault manifest: `371a677726baa52f90b7e646d6863226afa7d9e9ab7c604cb8cda321d6712331`
- Replica logical vault manifest: `69057132bea627fe938fb8b7085256e2065a529a46c3bd9287c594da0d1dc002`

Actual qualification: both initially empty logical scopes accepted one entry; both verified the blob and restored it byte-for-byte into fresh directories using the original SI04 adapter. The owner checkpoint contains the original payload, both canonical manifests and the qualification receipt. In subsequent vault bootstraps, retrieve the owner-held checkpoint, verify the payload digest, import idempotently as entry 000001, and do not assign it a new sequence.

These were two logical vaults on one cloud computer, not two independent physical backups. HS integration, encryption and durable physical replication remain unqualified for this payload. Do not infer a native experiment anchor, authenticated signature, production migration or physics validation from these integrity receipts.
