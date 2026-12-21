# I101–I110: Human-centered NeuralMesh workspaces

Additive UI changes on sandbox-brain; no production deployment or backend changes. Existing owner token, chat, modes, model selection, 8/20 contribution slots, activity, tools, research, memory, graph and journal controls preserved.

## Research and design
Applied the earlier PossiblyEngine human-centered GUI design (docs/GUI_DESIGN.md on PossiblyEngine main), LibertyDJ GUI redesign (docs/GUI_REDESIGN.md on LibertyDJ main), GodRender native six-stage Studio, and NeuralMesh previous cockpit decisions. Recognition over recall, reduce cognitive load, progressive disclosure, reversible drafting, stable chat, meaningful affordances, visible focus and motion preference. Graphite with warm accents; no new remote image assets or runtime dependencies. These remain design hypotheses, not a completed novice-user study or WCAG certification.

- I101: Recovered prior UI research and project-specific workflows.
- I102: New graphite theme and workspace directory, eight navigable project surfaces.
- I103: App destinations replace project source links: repository homepages for LibertyDJ, Origo and PossiblyEngine; documented loopback GodRender Studio; documented Alchul Pages; earlier user-tested PlanetaryOverwatch Netlify. Lume has no verified browser app destination; its local-first runtime remains separate. No new live health proof or guessed deployment. Origo is the correct repo name.
- I104: GodRender workspace prepares image, product, voice, video and music briefs; opens existing Studio, generates deterministic device-only layout PNG and requests device text-to-speech preview. Actual GodRender model generation/voice/media rendering requires native runtime and approved bridge. Draft is not a production manifest or submitted job.
- I105: LibertyDJ and Origo open their actual apps; task preparation and synthetic PCM WAV pulse fixture (not a song/remix model).
- I106: PlanetaryOverwatch and PossiblyEngine open their app and stage research requests. No new scientific simulation or execution asserted.
- I107: Nexus lab shows pinned I91–I100 measured evidence and auth-disabled state.
- I108: Same mounted owner chat and optional persistent browser history; view-independent dock opens the existing chat without dispatch, preserves unsent drafts, reset clears project/voice preview state.
- I109: Existing checkpoint, role, execution, contribution-slot and trace controls retained. New benchmark display is evidence only; no adapter promotion, unsupported model variant or invented worker count.
- I110: local contract tests and HTML structure checks; retained Chromium proof harness. Browser viewport/visual/device voice and end-to-end native workflow remain pending because browser binary missing; test in user environment before release. All app links open separate tabs and do not transmit auth.

## Qualification
After normal build generates local-arithmetic.mjs, run node --test cloud/workspace-contract.test.mjs. For independent browser proof, from repository root set CHROMIUM_PATH to an installed executable, ensure Playwright is installed locally, and run node cloud/workspace-browser-proof.mjs. It uses loopback fixture health with no POST allowed, actual local arithmetic, generated PNG and WAV, navigation, mobile overflow and lock cleanup. Voice and app live health still require real-device checks.
