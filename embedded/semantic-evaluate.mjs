import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
const [packetDir,readerDir,out]=process.argv.slice(2);
const lock=JSON.parse(await fs.readFile('verified-model-lock.json','utf8'));
const fixtures=JSON.parse(await fs.readFile('semantic-fixtures.json','utf8'));
const truth=JSON.parse(await fs.readFile('semantic-truth.json','utf8'));
const digest=x=>crypto.createHash('sha256').update(typeof x==='string'?x:JSON.stringify(x)).digest('hex');
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const unit=v=>Array.isArray(v)&&v.length===384&&v.every(Number.isFinite)&&Math.abs(dot(v,v)-1)<.001;
async function read(dir){
 const files=[];
 for(const item of await fs.readdir(dir,{withFileTypes:true})){
  const p=path.join(dir,item.name);
  if(item.isDirectory()) files.push(...(await fs.readdir(p)).filter(f=>f.endsWith('.json')).map(f=>path.join(p,f)));
  else if(p.endsWith('.json')) files.push(p);
 }
 return Promise.all(files.map(async f=>{const w=JSON.parse(await fs.readFile(f,'utf8'));assert.equal(w.sha256,digest(w.payload));return w;}));
}
function provenance(p){assert.equal(p.run,process.env.GITHUB_RUN_ID);assert.equal(p.commit,process.env.GITHUB_SHA);}
const packets=(await read(packetDir)).sort((a,b)=>a.payload.node.localeCompare(b.payload.node));
const nodes=Object.keys(lock).flatMap(r=>[0,1,2,3].map(i=>r+'-'+i)).sort();
assert.deepEqual(packets.map(w=>w.payload.node).sort(),nodes);
for(const w of packets){const p=w.payload;provenance(p);assert.equal(p.schema,'neuralmesh-semantic-packet-v1');assert.deepEqual(p.model,lock[p.role]);assert.equal(p.node,p.role+'-'+p.replica);assert.equal(p.input,fixtures.inputs[p.role][p.replica]);assert.equal(p.input_digest,digest(p.input));assert(p.text.trim());if(p.role==='embedding')assert(unit(p.native));if(p.role==='generation')assert.equal(p.status,'unverified-generation');if(p.role==='vision')assert.equal(p.text,p.native.map(x=>x.label).join('; '));}
const corpus=digest(packets.map(w=>w.sha256));
const readers=await read(readerDir);assert.deepEqual(readers.map(w=>w.payload.reader).sort(),[0,1,2,3]);
const details=[];const seen=new Set();
for(const w of readers){
 const p=w.payload;provenance(p);assert.equal(p.schema,'neuralmesh-semantic-reader-v1');assert.deepEqual(p.model,lock.embedding);assert.equal(p.corpus_digest,corpus);
 assert.equal(p.index.length,20);
 for(let i=0;i<20;i++){const row=p.index[i];assert.equal(row.node,packets[i].payload.node);assert.equal(row.sha256,packets[i].sha256);assert(unit(row.vector));if(packets[i].payload.role==='embedding')assert(dot(row.vector,packets[i].payload.native)>=.999);}
 assert.equal(p.roundtrip.length,4);assert(p.roundtrip.every(x=>x.cosine>=.999));
 assert.equal(p.results.length,5);
 for(const r of p.results){
  assert(!seen.has(r.id));seen.add(r.id);assert.equal(fixtures.queries.find(x=>x.id===r.id).consumer,p.reader);assert(unit(r.vector));
  const rank=p.index.map(x=>({node:x.node,cosine:dot(r.vector,x.vector)})).sort((a,b)=>b.cosine-a.cosine||a.node.localeCompare(b.node));
  assert.deepEqual(r.rank,rank);
  const place=rank.findIndex(x=>x.node===truth[r.id])+1;assert(place>0);
  details.push({query:r.id,target:truth[r.id],rank:place,top:rank[0].node,top3:rank.slice(0,3)});
 }
}
assert.equal(seen.size,20);assert.deepEqual([...seen].sort(),Object.keys(truth).sort());
const families=Object.fromEntries(Object.keys(lock).map(r=>[r,details.filter(d=>d.target.startsWith(r+'-')&&d.rank<=3).length]));
const top1=details.filter(x=>x.rank===1).length,top3=details.filter(x=>x.rank<=3).length;
const accepted=top1>=14&&top3>=16&&Object.values(families).every(x=>x>=3);
const report={schema:'neuralmesh-semantic-proof-v1',producers:20,readers:4,packet_deliveries:80,dimension:384,corpus_digest:corpus,top1,top3,per_family_top3:families,accepted,details};
await fs.mkdir(out,{recursive:true});await fs.writeFile(path.join(out,'metrics.json'),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report,null,2));
