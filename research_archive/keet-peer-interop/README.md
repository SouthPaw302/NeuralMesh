# Nexus / Keet interoperability — P01

**Native Nexus run:** KEET-P01-febc81c649  
**Verified artifact anchor:** 33dc1618f7596c2431e621409a2eb8aad22c56e7c89b292ae38e86fa96faf8a4  
**Result:** partial qualification, actual Keet room interoperability blocked by sandbox socket permissions.

## Results

| Test | Result |
|---|---|
| Exact open-source dependency installation | Pass, seven exact versions |
| Keet identity derivation and message signing | Pass; tampered message rejected |
| Hypercore encrypted replication and persistent reopen | Pass |
| Two independent Linux processes exchanging authenticated request/reply over loopback TCP | Pass 3/3; [753, 705, 696] ms total startup + exchange |
| Local Hyperswarm/HyperDHT private testnet | Blocked; UDX network-interface watcher returns EPERM |
| Official Keet Linux desktop 4.28.3 startup | Blocked; Chromium Unix socket creation returns EPERM |
| Actual Keet room join/message | Not tested; client did not start |

## Official client metadata

Downloaded official x64 archive directly from https://keet.io/download/ (file: https://static.keet.io/downloads/latest/Keet-x64.tar.gz). The downloaded archive SHA-256 was `33563eecf27fc41c8f458a040950c271422a3b1cefc24bd6c7ad0e278d3fe22b`. Its bundled package metadata confirms the user's versions: core 4.28.4, store 6.28.17, call-client 1.0.2, HyperDHT 6.37.0, Hyperswarm 4.17.2, Hypercore 11.43.2, Keet identity key 3.2.0, Corestore 7.16.1, Compact Encoding 3.7.1, Blind Peering 2.15.0. The scoped Keet core/store/call API packages return HTTP 404 from public npm.

## Next step

Use a normal Linux machine with OS permission for native UDP interface monitoring and Unix domain sockets; keep an independent identity and explicitly invited test room. Confirm real sends in both directions, reconnect, persistence and message deduplication before integrating into Nexus. No remote dispatch, no third-party rooms, no production edits, no existing profile or secrets used.

## Reproduction

On a suitable Node.js v24 Linux environment, extract this evidence kit, run `npm ci --ignore-scripts`, then `node storage-proof.cjs storage-proof.json storage-test`, `node tcp-peer-proof.cjs tcp-state tcp-proof.json`, and `node native-proof.cjs proof-state native-proof.json`. These scripts use synthetic data and isolated test identities. Each new run should use fresh temporary state directories. The historical registered Nexus runner script in evidence/ assumes the existing Nexus runtime and official client archive have been restored. Source code and dependencies are separate; do not copy profiles or private key stores.

The genuine Nexus receipt was verified against the original artifact manifest before export. Absolute workspace paths in the export's diagnostic logs have been removed; the receipt/manifest refer to original bytes.

## Archive scope
This research-only branch stores the test code, lockfile, selected sanitized evidence, and original verified receipt. The original manifest refers to the complete native artifact; exported evidence is deliberately limited to relevant synthetic records. No downloaded vendor executables, live identity secrets, profiles, or room content are included. No automatic CI or hosted deployment.
