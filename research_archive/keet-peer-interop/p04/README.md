# Nexus ↔ Keet worker bridge (P04)

The restored Nexus Brain owns the request and validates the returned receipt. GitHub holds reviewed code and evidence; owner-only Drive stores portable receipts. An independently authorized worker executes the single registered operation `peer_fixture` and returns a bound HMAC receipt. No generic remote shell, proxy, third-party contact, or arbitrary endpoint is exposed to Nexus requests. Qt/WebKit/Keet client integration and real message delivery remain unqualified.

## Qualification
- 10/10 local tests (schema, signature, expiry, operation binding, replay and receipt integrity).
- Vercel isolated worker: 5/5 pinned P01 protocol checks; private DHT/Noise roundtrip 28 ms, native exit 0.
- Repeated request returned semantically identical signed JSON and one journal row; original raw stdout order differed because the journal canonicalizes JSON. No second execution.
- Native controller independently checked the returned signature, request digest, status and results, then registered verified job KEET-P04-083ccb7183, parent P03. Anchor: 70c793c419e2ac548d885f88bc2fa2e09e6e1dfead1037f0399ac600ee48fed0.
- Worker stopped after 78.675s provisioned / 6.570s active CPU; no exposed ports, NPM registry-only network policy; zero GitHub Actions.
- This is a host-mediated connector dispatch, not a deployed background service, not a real Keet message, and not continuous multi-worker shared-journal deduplication. Avoid repeating unknown executions.

## Run
Copy the original P01's pinned native-proof.cjs, package.json and package-lock.json to this directory. npm ci --ignore-scripts --no-audit --no-fund. Run python -m unittest -v test_bridge.py. Generate a fresh 32-byte ephemeral fixture key with secrets.token_bytes(32); set NEXUS_BRIDGE_KEY in the isolated worker command environment (never Git, logs, Drive, or request content). Create request with bridge.request(key, bridge.fixture_hash('.')); pass only the signed JSON to the host-authorized Vercel or GitHub worker. Run python worker.py request.json journal.sqlite there. Receive receipt in the host and verify with bridge.verify_receipt; optional nexus_register.py takes explicit runtime, state, project, prior anchor, request, return wrapper and ephemeral secret file. Persist verified receipt to private Drive only. Controller reads a returned file; it never lets a message specify a command, URL, adapter, or credential.

## Next gate
A desktop-capable worker with the official Keet application and dedicated identity, or a reviewed compatible headless client, must pass an actual invited conversation test. Bind the recipient securely outside the public repository, use a single approved test message, and verify phone receipt with the owner. Do not put a real contact QR, room invite or identity seed into GitHub, build logs, or synthetic fixtures. Enable a distinct Keet send operation only after this gate, and distinguish local submission, network replication and recipient receipt. No automatic sends. The external worker is a supported extension, not a way to change or circumvent the native sandbox's restrictions.
