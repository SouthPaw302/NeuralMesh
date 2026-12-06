# Stage 24 — NeuralMesh enhancement plan

**Status** — Proposed for implementation in stages.

Extend the current NeuralMesh with a Drive-backed wiki, on-demand web research, browser-local retrieval, and optional participation from personal devices. Keep Cortex as the conversational entry point, with the existing specialist routing, runtime, Second Brain, and authenticated access as the foundation. Each milestone should be independently testable through the current Mesh.

## Baseline and evidence

The [shared architecture inventory](https://chatgpt.com/s/t_6b14ee9ec14481918521ed92eff7f825) compares NeuralMesh's own implementations with mechanisms from other projects. It identifies existing equivalents for adaptive routing, multi-model contributions and Cortex synthesis, specialist orchestration, and shared semantic state. Its status labels reflect repository review and recorded experiments. Verify the relevant capability on the target revision before treating it as operational for a milestone. Record that revision, how the check was run, and the observed result.

The execution baseline is the current Cortex and specialist workflow with its existing models, tools, and sources. Use the [Stage 23 closeout](STAGE23_CLOSEOUT.md), [Stage 18 tool gateway](STAGE18_EXTERNAL_TOOLS.md), [browser-local proof](../cloud/browser-local-proof.mjs), and [consolidated research release](../research_archive/STEP10_RELEASE.md) as starting evidence. Apply the existing release and learning gates to any change proposed for wider use.

## 1. Drive-backed Second Brain wiki

- Start with 10–20 linked pages on one topic, such as NeuralMesh operations. Compare open-source wiki options against the needs of this collection. Favor portable Markdown, stable page links and version history, with a clear path to storing approved pages or exports in Drive.
- Retrieve approved pages through the existing authenticated Second Brain and its scoped index. Record each page's source link, revision, review date, and whether it supersedes an earlier page. Keep ingestion within the existing controlled write path.
- **Acceptance.** Answer a question with an excerpt and a citation to the current revision. Use the superseded revision when the question explicitly asks for it, and report insufficient evidence when the approved collection cannot answer.

## 2. On-demand public web research

- Add an opt-in Research capability through the existing tool gateway. Use it on explicit request or, when enabled for the session, when approved sources are stale or insufficient. Send only the public search terms needed for the lookup.
- Use bounded, read-only search and page retrieval. Prefer primary sources and return the source links, retrieval date, and any uncertainty. Treat retrieved text as evidence. Keep findings in the research session until the owner approves adding them to the wiki.
- **Acceptance.** Demonstrate a live lookup against a primary source, a question the wiki can already answer locally, and an unavailable source. Verify citation support, clear handling of missing evidence, and that private wiki or chat content stays out of the external request.

## 3. Embedded browser model

- Reuse the pinned MiniLM ONNX model and the existing browser Web Worker with WASM. Use it to rank passages from an approved, scoped snapshot for Second Brain retrieval. Keep the current retrieval path available when browser inference cannot run.
- **Acceptance.** Compare browser ranking with keyword search on the same fixed questions and sources. Measure relevant passages in the top results, citation support, model load time, and response latency. Use those results to decide whether a second embedded model or a WebGPU evaluation is warranted.

## 4. Heterogeneous device pilot

Start with one enrolled PC, one browser, and one phone. Use [Lume](https://github.com/SouthPaw302/Lume) as a reference for routing by device capability and recovery. The PC keeps durable task state and the browser contributes while it is open. A dated offline snapshot can be evaluated with Kiwix if the pilot needs public evidence while disconnected.

1. **Device discovery, inspired by EXO.** Let approved devices advertise their available models, resources, and supported task types. Verify that a worker can join, lose its connection, and rejoin. Show its current availability to the existing scheduler.
2. **Distributed task claiming, inspired by Agensh.** Let an eligible device claim a small job from the existing Mesh queue for a limited time. Disconnect it after it claims the job. Verify that another worker completes the job and that the Mesh records exactly one accepted result, including when the first worker returns late.
3. **Model partitioning, inspired by Petals.** Test one model split across two suitable computers as a separate experiment. Compare it against the same model and inputs on one computer. Measure output agreement, latency, peak memory per device, and recovery when a worker drops.

### Expansion decision

Run the same pilot jobs on the PC alone and on the small Mesh with matched sources, models, and tools. Compare answer quality, completion time, and recovery under the same disconnect scenarios. Use those results to decide which capabilities merit expansion toward five computers and three phones. Verify the multi-device run before describing it as operational.
