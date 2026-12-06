# Resource-aware scheduling

The Stage 17 scheduler groups compatible tasks by specialist role and enforces worker, model-byte and work-unit budgets. It can defer tasks when constraints are exceeded and preserve urgent tasks. The existing experiment uses GitHub Actions workers and reports model loads and measured execution.

Source: [repository evidence](https://github.com/SouthPaw302/NeuralMesh/blob/1d26fe63e811fd5fa71baee068a56a7ce454ff41/docs/STAGE17_RESOURCE_ALLOCATION.md).

Related: [routing](./routing-v1.md) · [models](./models-v1.md) · [research](./research-v1.md).
