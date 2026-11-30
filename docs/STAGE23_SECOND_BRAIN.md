# Stage 23 — Second Brain foundation

NeuralMesh owns its knowledge database. Other repositories are **read-only sources and examples**, not integration targets. Source project instructions and authority remain independent. The owner-held private SQLite seed is external to Git; do not commit its content, private repository identifiers, Drive locator, credentials, transcripts, or generated embeddings to this public repo.

## Schema and operations
Version 1 includes repository inventory, pinned sources, knowledge and FTS5 search, callable capability references, evidence, associations, scoped memory, future 384-dimensional vectors, learning checkpoint pointers, ingestion queue and audit events. Catalog entries are not execution authorization. Documentary claims, validated runs, and manual assessments remain distinct.

Run `python -m neural_mesh.second_brain --db /private/path/brain.sqlite3 check` for counts and integrity. Use `search --query 'Hermes memory'` locally or in an owner-controlled application; search output is blocked in hosted CI. `init` creates a blank schema and refuses to overwrite data. Store only the SQLite snapshot privately in Drive. Keep SQLite transactions local; one authorized coordinator may later publish snapshots. Do not edit the same remote snapshot concurrently.

## Runtime authorization
Optional read-only restore uses a service account authorized for the exact owner-created private Drive file, with `NEURALMESH_DRIVE_SA_JSON` and `NEURALMESH_BRAIN_FILE_ID` configured privately (google-auth and requests required). These credentials are not automatically inherited from the GodRender project or ChatGPT. Do not paste them in chat. Restore verifies size, checksum when supplied, schema and integrity before atomic replacement; no search content is printed in CI. Unit tests use synthetic data and mock Drive; live credentials have not been tested. No automatic upload, chat integration, external repo modifications, vector population, autonomous learning checkpoint persistence, or inter-project API is claimed here. The next gate is authorized runtime retrieval of the private database.
