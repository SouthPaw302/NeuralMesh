# SI06 — device mesh and HS-governed network bridge

Date: 2026-12-29. Rafael's direction: start adding other devices to the Nexus mesh, beginning with a bridge such as ZeroTier or a similar overlay running behind/under HS security. Specific connectivity stack is undecided. **Planning only; do not enroll devices or install network software without explicit resumption.**

## Goal

Move from a single sandbox with logical replicas to separately controlled physical nodes: storage, local compute, recovery custody, independent witnesses and agent/runners. Existing Nexus Brain, Pulse, ledger, authenticated agent bridge and SI05 encrypted store remain authoritative components, not replacements.

## Proposed separation

- **Connectivity:** evaluate ZeroTier, WireGuard-based overlays (including self-hosted control plane options such as Headscale), and existing network infrastructure. Compare NAT traversal, direct vs relay performance, Android/Windows/Linux support, device enrollment/revocation, provider dependency, management overhead, cost, auditability and offline recovery. No vendor selected until verified.
- **HS control plane:** authenticate per-device identity and scoped operations; deterministic authorization and revocation, signed receipts, replay resistance, explicit trust domains and separate recovery custody. An overlay membership or reachable IP is not permission to invoke Nexus services. Do not give agent/model inference unrestricted network or owner-key access.
- **Nexus data plane:** use existing typed protocols/worker ledger and content-addressed encrypted replica adapter. Encrypt sensitive artifacts before transit or storage; authenticate object-bound manifests and independently pinned witness heads. Overlay traffic encryption is complementary, never the sole trust boundary.
- **Failure regimes:** start beneath HS policy, with fail-closed behavior on missing authentication, stale witnesses, revoked devices or compromised nodes; use explicit offline recovery paths. Distinguish logical domains from actual physical/administrative independence.

## Device enrollment research sequence

1. Inventory owner-authorized Windows PC, Android phone(s), Linux or other devices, storage media, and current Nexus sandbox/cloud connectivity; no assumed access or automatic discovery beyond authorized endpoints.
2. Select candidate overlay after comparing requirements and documenting deployment, firewall, costs and rollback. Create an isolated test network using synthetic traffic and no public service exposure.
3. Bootstrap a dedicated device identity, public pins and role (storage, compute, witness, operator, or recovery). Preserve owner recovery/signing private keys separately; do not copy to an inference worker. Verify exact identity before enrollment.
4. Test a restricted bridge from two test devices; measure round-trip latency, data throughput, direct vs relay, reconnect, address changes, device restart and transport loss.
5. Route a signed Nexus test job and encrypted synthetic artifact across it. Verify HS authorization, scoped identity, expiration, replay/duplicate handling, exact hash and signed receipt; exercise denied and revoked nodes.
6. Qualify physically independent encrypted replica restore and independent checkpoint witness custody; address intermittent/offline devices and recovery. Never call two logical folders on one disk independent.
7. Document operational ownership, key rotation/revocation, network loss and access-denial recovery; show verified results before choosing production topology.

No network, firewall, account, subscription, device or production changes authorized by this logging request. Preserve SI05 and existing branches.
