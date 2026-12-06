# Browser-local computation

The browser Web Worker runs the pinned MiniLM ONNX model using WebAssembly. It can produce semantic embeddings and routing hints; exact arithmetic is separately implemented in the browser. Browser execution is opt-in and unsupported requests can use the authenticated remote route.

Source: [repository evidence](https://github.com/SouthPaw302/NeuralMesh/blob/1d26fe63e811fd5fa71baee068a56a7ce454ff41/cloud/public/browser-worker.mjs).

Related: [models](./models-v1.md) · [routing](./routing-v1.md) · [memory](./memory-v1.md).
