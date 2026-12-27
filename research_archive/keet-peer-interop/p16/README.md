# Keet interoperability — paused checkpoint P16

**Status:** paused at the owner's request. Nothing was sent; no persistent live relay is established. No new job should be dispatched until work is explicitly resumed.

## Verified evidence

- P01–P09: protocol research, native/sandbox limitations, signed requests, local mailbox/relay and service definitions archived in this branch. P09 passed 30 local checks.
- P10: 35 checks passed, including private synthetic DHT/Noise/Hypercore networking on GitHub-hosted Linux. [Run](https://github.com/SouthPaw302/NeuralMesh/actions/runs/52043928381)
- P11: official Linux Keet 4.28.3 launched with normal display dependencies; first-run screen identified by OCR. [Run](https://github.com/SouthPaw302/NeuralMesh/actions/runs/52045373240)
- P12: original dedicated identity archive retained encrypted in a private snapshot; cross-host recovery not completed.
- P13: new dedicated identity created and verified by its displayed name. Encrypted profile stored in owner-controlled private Drive; independent download, integrity and decryption verification passed. [Run](https://github.com/SouthPaw302/NeuralMesh/actions/runs/52047443070)
- P14: one-time encrypted profile transfer, checksum, archive extraction and private receipt verified; the application identity/contact was not verified. No invitation submitted. [Run](https://github.com/SouthPaw302/NeuralMesh/actions/runs/52048063423)
- P15: adjusted welcome-screen recognition; the restored UI still did not match the expected labels. No invitation submitted. [Run](https://github.com/SouthPaw302/NeuralMesh/actions/runs/52048546958)
- P16: diagnostic-only code prepared and Python syntax checked. Never executed against the official app. Its manual workflow requires a fresh owner-allocated private request; no automatic push trigger.

## Resume sequence

1. Restore the existing verified P13 encrypted profile with its separate recovery key, not a new account.
2. Allocate fresh private certificate/result slots and use the one-time recipient handshake. Do not reuse prior run IDs or pending local envelopes.
3. Dispatch diagnostic-only P16 manually on the research branch. Inspect the actual restored UI and sanitized receipt; do not send or create an identity in this phase.
4. Resolve any confirmed profile or display issue. Verify the intended account and exact authorized contact before the single send/receive qualification.
5. For an always-on relay, qualify a compatible persistent service on an authorized host. A finite GitHub Actions execution is not an always-on listener and doesn't by itself connect messages to an assistant.

## Storage

Only source, workflow definitions, sanitized receipts and research notes belong in Git. The live identity, contact QR, recovery material, encrypted private profile and diagnostic frames remain outside the public repository. No production changes.
