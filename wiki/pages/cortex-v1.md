# Cortex and conversational execution

Cortex uses the locked Qwen3.5-4B GGUF model through llama.cpp. Model responses are not independently verified merely because inference succeeds. The runtime records model execution, completion status and quality flags. Explicit specialist modes remain available.

Source: [repository evidence](https://github.com/SouthPaw302/NeuralMesh/blob/1d26fe63e811fd5fa71baee068a56a7ce454ff41/docs/CORTEX_EXECUTIVE.md).

Related: [overview](./overview-v1.md) · [routing](./routing-v1.md) · [memory](./memory-v1.md).
