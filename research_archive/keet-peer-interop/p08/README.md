# P08 — upstream-compatible daemon transport and native readiness check

P07 tested a streaming stdin fixture. However, the pinned upstream Keet-cli daemon reads non-TTY stdin to EOF before executing commands (daemon.js blob 57e5590d2b3670042cd0bcc3b9ce373a8cce8fc0). That makes the P07 live launcher unsuitable as written. Its documented persistent Unix socket mode is the supported alternative. P08 supersedes the P07 live launcher only; P07 signed inbox/outbox remain unchanged.

- Source: https://github.com/projectreturn/Keet-cli/blob/82ee3f93f9fa2b67e2ce8e75fc13f5b8076d234d/src/daemon.js
- Core: https://github.com/projectreturn/Keet-cli/blob/82ee3f93f9fa2b67e2ce8e75fc13f5b8076d234d/src/keet-core-session.js
- The CLI relies on the installed official Keet bundle (bare-sidecar, its core RPC client and worker). An NPM install of the CLI alone is not sufficient.
- On a compatible, explicitly authorized persistent Linux host, use the pinned clean CLI, official app extracted separately, and a dedicated, already paired direct conversation. Shut down any other process using that profile. Run preflight first; keep profile, socket, room ID and secrets private. The P08 runner does not provision anything or change network policy.
- Native environment today: AF_UNIX and AF_NETLINK both return EPERM; official worker/manifest absent. This is a genuine host capability blocker, not an adapter test failure. No live daemon was launched and no Keet message was sent. No external runner initiated.
- 7 wire-contract tests pass using synthetic sockets (including fragmentation, mismatched IDs, unknown sends/no retry, frame bounds, error and unsupported commands). 20 P07 regression checks pass separately. Actual Keet transport and recipient delivery remain unqualified.

Use `python run_service.py --keet-app /approved/extracted/Keet/resources/app --preflight-only` on the intended host. The supported live launcher uses --socket with a private temporary directory; it verifies the room before enabling the existing local HTTP bridge. Review the upstream dependency and official package before activation. Do not use a public endpoint or attempt to bypass environment restrictions.
