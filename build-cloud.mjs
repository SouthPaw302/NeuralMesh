import fs from 'node:fs/promises';
import assert from 'node:assert/strict';
for(const file of ['cloud/public/index.html','cloud/public/studio.js','cloud/api/mesh.mjs','cloud/lib/protocol.mjs','api/mesh.js'])assert((await fs.stat(file)).isFile(),file);
await import('./api/mesh.js');
await import('./api/connect.js');
await import('./api/evidence.js');
await import('./build-browser.mjs');
await import('./build-wiki.mjs');
console.log('NeuralMesh cloud assets and API entry point verified.');
