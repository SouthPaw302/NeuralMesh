# Nexus Keet interoperability P02 — Linux protocol qualification

**Result:** 5/5 native protocol tests passed. The official Keet desktop client remains unqualified.

P01's UDX network-interface watcher and official client IPC startup failed with EPERM in the original restricted environment. P02 reran the unchanged P01 native proof in an authorized, nonpersistent Vercel Hobby Linux sandbox, with no exposed ports and a private loopback DHT. The native result is not proof of public Keet room interoperability.

## Measured results

| Test | Result |
|---|---|
| Keet identity attestation and tamper rejection | PASS |
| Three-node private HyperDHT bootstrap | PASS |
| Two independent Hyperswarm peers discover, authenticate and exchange encrypted messages | PASS — 25 ms roundtrip |
| Hypercore signed-log replication on a separate authenticated DHT stream | PASS — read-only replica |
| Hypercore reopen verifies persisted entry | PASS |

Native script exit 0, receipt elapsed 124 ms; provider command duration 743 ms. All tests used synthetic identities, not real account credentials. The nonpersistent sandbox was explicitly stopped after 240.408 seconds provisioned and 19.410 seconds active CPU. No GitHub Actions were started.

## Reproduce

Use a regular authorized Linux development environment that supports local UDP/UDX, with Node 24 and no external rooms. Use the parent directory's original `package.json`, `package-lock.json` and `native-proof.cjs` from P01 commit `97e5f279c70d6efde843d1099c7b073d6d219c52`. From that directory:

```sh
npm ci --ignore-scripts --no-audit --no-fund
node native-proof.cjs
```

The original locked seven dependencies and all P01 evidence are preserved. P02 installed 92 packages using the lockfile.

## Official client qualification

The official Keet Linux x64 archive (4.28.3) matched the P01 SHA-256 and extracted using the standard AppImage extraction mechanism. Client startup exited 127 because the minimal Linux server image lacked libglib and other GUI libraries; no display was available. An ordinary dependency installation from official Ubuntu HTTPS repositories failed DNS resolution. No sandbox restriction was bypassed and no third-party rooms were accessed.

## Next gate

Use a desktop-capable, authorized Linux environment with appropriate dependencies, then verify official Keet startup and use an explicitly invited synthetic test room only. Public DHT, NAT traversal and actual Keet room compatibility remain separate unqualified gates.

See `sanitized-proof.json` for the measured evidence and hash of the original native receipt. The original unredacted provider record is retained separately; the public archive intentionally includes no account credentials, access identifiers, keys or private metadata.

Documentation: [Vercel Sandbox pricing and quotas](https://vercel.com/docs/sandbox/pricing).
