# P09 — Nexus Keet GitHub service stack

Reuses the existing GitHub runner bridge's registered operation/request/receipt architecture (jobs/README.md), plus P07's signed and durable service and P08's corrected daemon transport. GitHub is the source, installation and qualification plane. The service is a single long-lived process on an approved compatible Linux host, not one new Actions runner for every message.

```
Nexus controller
  -> signed private request file (submit/status/receive)
  -> private Drive folder or authorized file transfer
  -> single mailbox process -> local P07 HTTP service -> P08 Keet daemon -> approved direct room
  <- signed response file <- durable P07 inbox/outbox
```

GitHub is not a permanent compute host; conventional Actions are bounded jobs. No chat, identity, seed, key, contact QR, room ID or raw receipts go into the public repository. Only code, synthetic test receipts and fixed qualification workflows go there. Do not put a private payload into an Actions input, public issue or branch. A GitHub Actions qualification workflow is staged on the research branch, manual only; activation requires reviewed default-branch approval. The same file is included here as a portable template. It does not send messages, use credentials, start a durable service or consume Actions minutes until manually dispatched. The local suite uses no runners.

## Deployment contract

On a compatible Linux host, copy the reviewed p07, p08 and p09 directories to /opt/nexus-keet/ with the same layout. Install Python 3.10+ and Node 20+, the official Keet application in /opt/keet/resources/app and the reviewed, pinned clean Keet-cli checkout in /opt/keet-cli. Do not open the same dedicated paired profile concurrently with any other Keet client. The operator creates the unprivileged nexus-keet service account and private profile at /var/lib/nexus-keet/profile, and an owner-only directory /var/lib/nexus-keet/mailbox with requests/ and receipts/ subdirectories. The environment file /etc/nexus-keet/bridge.env provides NEXUS_BRIDGE_KEY and /etc/nexus-keet/room.env provides NEXUS_KEET_ROOM_ID. Both are private 0600, never committed. The dedicated profile and exact approved direct room must already exist. Run P08 --preflight-only first. Review the systemd units, then install/enable only on the approved host; these files do not install or activate themselves. No public endpoint.

An authorized private file transport must sync the requests/ and receipts/ directories, or transfer individual files using existing Drive connector. The stack does not configure a publicly writable sync, remote shell, generic proxy or new runner. The sync client is not bundled or claimed operational. Sync must preserve file content and permissions; request expires within 90s per P07 contract. Keep messages small; verify returned request binding, and never issue a new ID automatically after an unknown send. Status and receive are separate read operations. Archive old request/receipt pairs off the active folder after verification (do not delete unresolved entries). File publisher relies on same-filesystem atomic hardlink and supported private Linux filesystem.

Run local commands with a secure bridge key in the environment:
```sh
python3 p09/mailbox.py --mailbox /approved/private/mailbox submit --text-file /approved/private/message.txt
python3 p09/mailbox.py --mailbox /approved/private/mailbox receipt REQUEST_ID
python3 p09/mailbox.py --mailbox /approved/private/mailbox status MESSAGE_ID
python3 p09/mailbox.py --mailbox /approved/private/mailbox receive --cursor 0
```
No model is required. A transport_submitted receipt means submission, not recipient delivery. Peer reply is independent. Real Keet delivery remains to be qualified. The synthetic suite uses actual native separate processes, a signed file-only handoff, replay dedupe and inbound receipt. All 30 test cases/checks passed in the exact repository layout. Workflow YAML parsed and manual-only trigger verified. Systemd runtime validation is pending: the local verifier cannot create /run/systemd on this sandbox. P08 preflight currently fails on Nexus sandbox's required sockets; code on GitHub does not alter that fact.
