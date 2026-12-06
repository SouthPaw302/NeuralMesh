# Second Brain private persistence

The private Second Brain is a SQLite snapshot stored in an explicitly authorized Google Drive file. The writer serializes mutations, checks the original checksum and verifies upload and readback. Source records, knowledge, relationships, approved memories, embeddings and checkpoints are separate data structures. Private snapshots are not published as Git artifacts.

Source: [repository evidence](https://github.com/SouthPaw302/NeuralMesh/blob/1d26fe63e811fd5fa71baee068a56a7ce454ff41/docs/STAGE23_CLOSEOUT.md).

Related: [provenance](./provenance-v1.md) · [browser](./browser-v1.md) · [overview](./overview-v1.md).
