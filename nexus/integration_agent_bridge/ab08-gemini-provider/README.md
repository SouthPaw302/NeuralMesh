# AB08: Gemini research provider extension (native Nexus broker)
Research candidate only. Preserves AB01 messageboard, AB03 read-only probe and AB06/07 CLI experiments. No changes to production, OAuth scopes, external service settings or execution policies. No credentials or private task state in Git.

This module is a **native Nexus control plane**, not an unofficial Google browser API. It implements durable project-scoped authorization, request digest, one atomic dispatch claim, explicit sent/acknowledged/completed/uncertain states and a hash-linked audit. A trusted host must perform the actual external action through the authorized Google connector or browser session, verify the provider acknowledgement and observed result, and import the receipt. It may not assume an acknowledgement is execution or that a text reply is machine-authenticated. An uncertain send is never automatically retried.

## Observed coverage
- Gemini developer mode registered an existing read-only MCP probe and exposed two real request/response telemetry events for a one-call prompt (exactly-once instruction failed). Never expose side-effecting MCP tools until HS authorization and idempotency are implemented at the actual tool boundary.
- Consumer Task mode can run Python with network access off; an intentionally generated 7,599-byte synthetic file was read back byte-exact in the same conversation and a separate task using its exact absolute path. New tasks have different CWDs, and relative lookup failed. Not guaranteed permanent storage.
- Remote browser showed a public RFC in an actual remote Chrome view.
- Official email channel (when enabled on an authorized account) acknowledges a task through authenticated Google mail; link opens actual task result in Gemini. No native public consumer Task API or programmatic final-result polling API has been demonstrated. The Gmail connector/approved host handles sending; authorized browser host reads task results.
- Phone texting is an owner-operated channel only. No machine-to-machine text service or direct SMS authentication claimed.
- Official Workspace CLI/MCP is a potential direct connector route with scoped OAuth and is intentionally not configured by this module.
- Remote execution networking was not enabled; no private assets are sent.

## Native usage
Python 3.10+ standard library, SQLite; no Node, cloud API keys or runners necessary for the local broker. Keep the database under an owner-controlled private directory. Use an authorized host boundary; no untrusted agents should get arbitrary access to this CLI or database. Projects must be explicitly scoped.

```bash
python -m unittest -v test_provider.py
python provider.py --db /path/to/private/provider.sqlite --projects Nexus capabilities
python provider.py --db /path/to/private/provider.sqlite --projects Nexus submit --json '{"version":1,"project":"Nexus","nonce":"synthetic-001","capability":"task.compute","classification":"synthetic","route":"gemini-email","subject":"Synthetic test","body":"A bounded synthetic task."}'
```

Obtain the exact request digest from status, then the real owner authorization in the host. `approve` records the matching digest and approval reference; `claim` atomically returns a fixed destination/envelope only once. The host sends only that exact approved request through its normal connector. `sent` records provider acceptance and binds message reference; `ack` records a host-verified acknowledgement with task reference; `complete` binds the actual observed result to that task reference and artifact digest. Use `uncertain` for an unknown outcome instead of resending. `verify` validates the event hash chain and current state consistency. Provider evidence is supplied by a trusted operator, not automatically authenticated by this module. External HS signing and independent head pinning are required before production use.

Project isolation is enforced via an allowlist at the broker boundary; separate application data stores and credentials remain separate. QuickFixConnect, GodRender, HouseArchivist and Aurelia can later create project-specific extension instances and route only authorized bounded jobs. This is not an integration or deployment of those products today. Data classification is a caller assertion and does not replace data-loss prevention or human approval. No output is executed automatically.

## Qualifications
29 local regression tests cover approval digest, one-claim concurrency, duplicate detection, project isolation, rejection of private label, route/header/size limits, unknown outcomes, provider binding, replay, task binding, restart and tamper detection. Actual external qualification is retained privately as an evidence package, never committed with live account data.

### Native ExperimentLab backend registration
`nexus_backend.register(lab, broker, authorize, verify_provider)` installs two native backend handlers on the existing Nexus ExperimentLab. Both callbacks must come from the trusted host. The first stores only an exactly approved, one-time claim in the experiment's artifact; the second checks independently observed connector/session evidence and binds the provider completion to the original dispatch. The extra four tests cover callback denial, native-style prepare/finish and duplicate/import behavior. In the live qualification, the restored native Nexus experiment generated the dispatch from the same broker, an authorized host connector delivered the email, and the final native backend validated and stored the external result. The reusable registration wrapper was independently tested with synthetic callbacks. It does not itself call the Google consumer service.
