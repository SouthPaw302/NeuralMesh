# AS04 — Live native swarm event funnel (read-only)

Official Antigravity CLI 1.6.5, existing authorized OAuth, synthetic protocol-only task. This tool observes only the explicit, newly created native swarm board/roster and coordinator's CLI tool metadata. It does not modify the native board, inspect private reasoning/conversation transcripts, intercept network/TLS or attempt to retrieve model weights. No external sends, credentials, runners, or production changes.

## Observer
50 ms bounded polling loop; reads incremental board JSONL, including incomplete final lines, detects duplicate/gap/out-of-order sequences and truncation/rotation, emits whitelisted roster changes. Output `NEXUS/SWARM-TRACE/1` NDJSON has ordered observation timestamps, typed events, previous-record SHA256 and current digest. The digest chain is tamper-evident if the final hash is independently retained, not a signature. Default omits board text; synthetic demonstration explicitly opts in. It is not a network proxy or agent control plane. 5/5 unit tests passed.

## Actual test
Three separate native sessions, Gemini Helium Low, local coordination backend. Both workers instructed to explicitly park before dependent messages. Captured 50 events: 25 member changes, 14 coordinator tool updates (active/done), 7 board messages, plus four lifecycle records. Zero sequence gaps or duplicates in this small run. Native SUCCESS, 21.004 seconds (wrapper including startup and final observation 27.617 seconds).

| Event | Observer time (ms) | Actual board seq |
|---|---:|---:|
| Alpha brief | 9606 | 1 |
| Beta brief | 9721 | 2 |
| Alpha posts READY; wake_mode becomes mentions | 11700 | 3 |
| Beta posts READY; wake_mode becomes mentions | 12220 | 4 |
| Coordinator START; alpha wake_mode becomes working | 15992 | 5 |
| Alpha last_nudged_seq becomes 5 | 16042 | — |
| Alpha last_read_seq becomes 5 | 17616 | — |
| Alpha sends DATA=703; beta wake_mode becomes working | 19518 | 6 |
| Beta last_nudged_seq becomes 6 | 19620 | — |
| Beta last_read_seq becomes 6 | 20901 | — |
| Alpha returns to mentions mode | 21156 | — |
| Beta posts VERIFIED=1025; returns to mentions mode | 23664 | 7 |

The observed transitions, cursor propagation, and explicit native coordinator swarm_wait tool establish asynchronous message-driven coordination. Exact sleeping process/CPU state and service-internal model events are not observable; "mentions" vs "working" are native reported wake modes, not proof of zero tokens while parked. Worker mode changed in the same poll as the addressed message; nudge cursors followed at about 50 ms and 102 ms. These are observer-relative times, not precise scheduler latency. Agent read and compute took longer. The native roster's phase remained RUNNING, so do not use it alone as a worker activity indicator.

Board includes request IDs and author references; trace records their presence, not the actual private IDs. Applied model metadata was gemini-helium-low for all three. Remote inference implementation not needed for this orchestration experiment. Reported coordinator token metrics saved in summary, not full worker quota measurements.

## Reproduce
Run `python -m unittest -v test_observer`. For authorized existing synthetic board only: `python swarm_observer.py /path/to/explicit/swarm ./trace.jsonl --seconds 10`; add `--include-synthetic-text` only for a controlled nonprivate fixture. For a new test use `python native_observed_probe.py /path/to/authorized-CLI-root ./fresh-output` (root contains bin/agy and already authenticated home; consumes normal subscription quota). No extra permissions are requested. Output fresh path required. Analyze or import normalized records into Nexus in a separate adapter; do not direct untrusted board messages into command execution. This local polling prototype does not guarantee recovery of same-size in-place rewrites, adversarial symlink races, overload or indefinite operation; no production integration.
