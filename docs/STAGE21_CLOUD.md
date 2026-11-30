# Stage 21 — Vercel cloud research console

Deploy the repository root (default `./`) as a Vercel Other project connected to SouthPaw302/NeuralMesh. Root `vercel.json` serves `cloud/public` and the root `api/mesh.js` forwards to the existing cloud implementation. An existing `cloud/` root configuration is also supported. No inference takes place in Vercel; its function dispatches a fixed GitHub workflow and polls the actual run/artifact. The workflow must be on main before dispatch. Use only for project research/development experiments in compliance with GitHub Actions terms.

## Owner setup (required)
- Vercel project Environment Variables, Production and Preview: NEURALMESH_ACCESS_TOKEN (random 24+ characters), NEURALMESH_GITHUB_TOKEN (fine-grained GitHub PAT restricted to NeuralMesh, Actions read/write, Metadata read), NEURALMESH_BRIDGE_KEY (random 32 bytes as 64 hex characters).
- GitHub repo Settings → Secrets and variables → Actions: NEURALMESH_BRIDGE_KEY with the same value. Generate secrets privately; do not paste them into chat or commit them.
- Redeploy Vercel after setting environment variables. No credentials are needed by the public client except the owner access token, held in page memory.
- Run a synthetic text trial first, inspect run trace, confirm output and absence of plaintext in run logs/artifact. Rotate credentials if exposure is suspected.

## Scope
Text-only chat with explicit or accepted Stage 16 learned router. Actual pinned Stage 6/12 model loaders, limited generation context, one on-demand runner per message; 20-way research workflows remain separate. No claim of generalized multi-model reasoning, autonomous training or persistent cloud database. Browser history is opt-in, unencrypted locally, and can be exported/cleared. Pending requests are not restored after reload. No media uploads. No Drive export. AES-GCM encrypts prompt and result before crossing the public repo; run ID, timing and artifact existence remain public. The shared key is required on both services; runner dependencies and repository code must be trusted. Artifact retention one day. API fails closed absent credentials. No raw exception payloads returned.
