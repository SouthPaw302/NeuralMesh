# N01 closeout — pretrained local inference verified

Run 50747959451, job 156598015272, artifact 17415206323. Two earlier attempts failed during HTTP acquisition: the pinned model revision lacks its README.md (non-inference asset). No external model inference API was used.

The third run acquired the exact pinned 180,581,125-byte weight, generated three outputs on CPU and uploaded a 230,015,309-byte artifact. The artifact was downloaded through the authorized GitHub connector to the conversational sandbox; the GitHub artifact digest and inner archive digest matched, and the archive was extracted with path and link safeguards. The sandbox qualification verified model and bundle file digests and executed three local generations using Transformers.js 3.5.2 with remote models disabled. Output strings matched the hosted runner exactly. On the sandbox, loading took 6.8s; the three tests took 7.80, 8.01 and 7.54s. Peak RSS 731,564 KiB. Strict answer accuracy was 0/3 on both hosts: arithmetic correct but not in the requested format, extraction omitted K, sentiment response unrelated.

**N01 passes portability and inference execution only.** It does not pass instruction-following quality, demonstrate cooperative reasoning, or establish cross-session persistence. Model and native dependencies are not checked into Git. The workflow artifact expires after one day. Next: select a more capable model and/or route deterministic tasks to deterministic workers. Preserve finite explicit task scopes; no remote actions or unattended execution.

Evidence: n01-evidence.json. No main changes. 
