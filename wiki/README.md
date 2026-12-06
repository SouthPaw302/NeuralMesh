# NeuralMesh knowledge library

Reviewed public operational pages; no private memory export. Pages are immutable by slug and revision, linked via the manifest. Update by adding a new file and explicit supersession. Git is the source of page revisions; the authorized Drive SQLite snapshot contains the indexed pages and their relationships. Gollum (https://github.com/gollum/gollum) is a Git wiki reference; MkDocs (https://www.mkdocs.org/) is a static Markdown alternative. Neither needs to be installed because the cabin already provides the authenticated UI and Git already versions the Markdown. The initial scope is public project knowledge, not the general world-reference scope.

Use Second Brain: wiki: <query>, Second Brain: wiki-history: cabin@v1, or Second Brain: wiki-ask: <question>. Browser-local wiki search is opt-in and restricted to the public build snapshot. The authenticated remote search uses the Drive-backed index. No general internet lookup is enabled.
