import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
const root='cloud/public',vendor=path.join(root,'vendor/transformers');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const locks=JSON.parse(await fs.readFile('embedded/verified-model-lock.json','utf8')),m=locks.embedding;
const source='node_modules/@huggingface/transformers/dist';
await fs.mkdir(vendor,{recursive:true});
const selected=(await fs.readdir(source)).filter(x=>x==='transformers.min.js'||/^ort-wasm.*\.(?:mjs|wasm)$/.test(x));
assert(selected.includes('transformers.min.js')&&selected.some(x=>x.endsWith('.wasm'))&&selected.some(x=>x.endsWith('.mjs')));
for(const file of selected)await fs.copyFile(path.join(source,file),path.join(vendor,file));
await fs.copyFile('node_modules/@huggingface/transformers/LICENSE',path.join(vendor,'LICENSE'));
const model=path.join(root,'local-models',m.repo);
const files=['config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json',m.file],manifest={...m,files:{}};
for(const file of files){
 const target=path.join(model,file);await fs.mkdir(path.dirname(target),{recursive:true});
 let bytes;
 try{bytes=await fs.readFile(target);if(file===m.file&&sha(bytes)!==m.sha256)bytes=null;}catch{}
 if(!bytes){
  const res=await fetch('https://huggingface.co/'+m.repo+'/resolve/'+m.revision+'/'+file,{signal:AbortSignal.timeout(180000)});
  if(file==='special_tokens_map.json'&&res.status===404)continue;
  assert(res.ok,'Pinned model file unavailable: '+file);
  bytes=Buffer.from(await res.arrayBuffer());assert(bytes.length>0&&bytes.length<40000000);await fs.writeFile(target,bytes);
 }
 if(file===m.file){assert.equal(bytes.length,m.bytes);assert.equal(sha(bytes),m.sha256);}
 manifest.files[file]={bytes:bytes.length,sha256:sha(bytes)};
}
await fs.writeFile(path.join(model,'manifest.json'),JSON.stringify(manifest));
const checkpoint=JSON.parse(await fs.readFile('embedded/evidence/stage16/generation-2.json','utf8'));
assert.equal(sha(JSON.stringify(checkpoint.payload)),checkpoint.sha256);
assert.deepEqual(checkpoint.payload.encoder,m);
const centroids=Object.fromEntries(Object.entries(checkpoint.payload.stats).map(([role,s])=>{const n=Math.hypot(...s.sum);assert(s.sum.length===384&&n>0);return [role,s.sum.map(x=>x/n)];}));
await fs.writeFile(path.join(root,'local-models','routing.json'),JSON.stringify({checkpoint:checkpoint.sha256,centroids,model:m.repo,revision:m.revision}));
await fs.copyFile('embedded/fast-arithmetic.mjs',path.join(root,'local-arithmetic.mjs'));
console.log('Browser assets: pinned MiniLM weights, existing learned centroids, bundled WASM; no new model.');
