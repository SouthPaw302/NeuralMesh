import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {pipeline,env,RawImage} from '@huggingface/transformers';
const lock=JSON.parse(await fs.readFile('verified-model-lock.json','utf8'));
const fixtures=JSON.parse(await fs.readFile('semantic-fixtures.json','utf8'));
const [mode,role,replicaArg,inputDir,outputDir]=process.argv.slice(2);
const replica=Number(replicaArg);
assert(Number.isInteger(replica)&&replica>=0&&replica<4);
const digest=x=>crypto.createHash('sha256').update(typeof x==='string'?x:JSON.stringify(x)).digest('hex');
const run=process.env.GITHUB_RUN_ID,commit=process.env.GITHUB_SHA;
env.allowRemoteModels=false;env.allowLocalModels=true;env.localModelPath=path.resolve('models')+'/';
async function model(r){
 const m=lock[r];assert(m);
 assert.equal(crypto.createHash('sha256').update(await fs.readFile(path.join('models',m.repo,m.file))).digest('hex'),m.sha256);
 return pipeline(m.task,m.repo,{device:'cpu',dtype:m.dtype,local_files_only:true});
}
const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0);
const vector=v=>Array.isArray(v)&&v.length===384&&v.every(Number.isFinite)&&Math.abs(dot(v,v)-1)<.001;
async function embed(pipe,texts){const v=(await pipe(texts,{pooling:'mean',normalize:true})).tolist();assert(v.every(vector));return v;}
function canonical(r,input,native){
 switch(r){
 case 'embedding':return input;
 case 'sentiment':return input+' Sentiment: '+native[0].label;
 case 'entities':return input+' Named entities: '+native.map(x=>x.word+' ('+x.entity+')').join(', ');
 case 'generation':return input+' '+native[0].generated_text.trim();
 case 'vision':return native.map(x=>x.label).join('; ');
 default:throw Error('unknown role');
 }
}
async function write(dir,name,payload){await fs.mkdir(dir,{recursive:true});await fs.writeFile(path.join(dir,name+'.json'),JSON.stringify({payload,sha256:digest(payload)},null,2)+'\n');}
async function readPackets(dir){
 const rows=[];
 for(const sub of await fs.readdir(dir,{withFileTypes:true})){
  const files=sub.isDirectory()?(await fs.readdir(path.join(dir,sub.name))).map(f=>path.join(dir,sub.name,f)):[path.join(dir,sub.name)];
  for(const file of files.filter(f=>f.endsWith('.json'))){
   const w=JSON.parse(await fs.readFile(file,'utf8')),p=w.payload;
   assert.equal(w.sha256,digest(p));assert.equal(p.schema,'neuralmesh-semantic-packet-v1');
   assert.equal(p.run,run);assert.equal(p.commit,commit);assert.deepEqual(p.model,lock[p.role]);
   assert.equal(p.node,p.role+'-'+p.replica);assert.equal(p.input_digest,digest(p.input));
   assert.equal(p.text,canonical(p.role,p.input,p.native));
   if(p.role==='embedding')assert(vector(p.native));
   rows.push(w);
  }
 }
 rows.sort((a,b)=>a.payload.node.localeCompare(b.payload.node));
 assert.equal(rows.length,20);assert.equal(new Set(rows.map(x=>x.payload.node)).size,20);
 assert.deepEqual(rows.map(x=>x.payload.node).sort(),Object.keys(lock).flatMap(r=>[0,1,2,3].map(i=>r+'-'+i)).sort());
 return rows;
}
if(mode==='produce'){
 const input=fixtures.inputs[role][replica],pipe=await model(role);
 let native;
 switch(role){
 case 'embedding':native=(await embed(pipe,[input]))[0];break;
 case 'sentiment':native=await pipe(input);assert(native.length===1&&['POSITIVE','NEGATIVE'].includes(native[0].label));break;
 case 'entities':native=await pipe(input);assert(native.length>0);break;
 case 'generation':native=await pipe(input,{max_new_tokens:16,do_sample:false,return_full_text:false});assert(native[0].generated_text.trim());break;
 case 'vision':native=await pipe(await RawImage.read(path.resolve(input)),{topk:5});assert(native.length===5);break;
 default:throw Error('unknown role');
 }
 const p={schema:'neuralmesh-semantic-packet-v1',node:role+'-'+replica,role,replica,run,commit,model:lock[role],input,input_digest:digest(input),native,text:canonical(role,input,native),status:role==='generation'?'unverified-generation':'model-observation'};
 assert(p.text.trim());await write(outputDir,p.node,p);console.log(p.node,p.text);await pipe.dispose();
}else if(mode==='consume'){
 const rows=await readPackets(inputDir),pipe=await model('embedding');
 const vectors=[];
 for(const w of rows) vectors.push((await embed(pipe,[w.payload.text]))[0]);
 const roundtrip=rows.flatMap((w,i)=>w.payload.role==='embedding'?[{node:w.payload.node,cosine:dot(vectors[i],w.payload.native)}]:[]);
 console.log('Embedding round-trip:',JSON.stringify(roundtrip));
 assert(roundtrip.every(x=>x.cosine>=.999));
 const queries=fixtures.queries.filter(q=>q.consumer===replica);
 const qv=[];
 for(const q of queries) qv.push((await embed(pipe,[q.text]))[0]);
 const results=queries.map((q,i)=>({id:q.id,vector:qv[i],rank:rows.map((w,j)=>({node:w.payload.node,cosine:dot(qv[i],vectors[j])})).sort((a,b)=>b.cosine-a.cosine||a.node.localeCompare(b.node))}));
 const p={schema:'neuralmesh-semantic-reader-v1',reader:replica,run,commit,model:lock.embedding,corpus_digest:digest(rows.map(w=>w.sha256)),index:rows.map((w,i)=>({node:w.payload.node,sha256:w.sha256,vector:vectors[i]})),roundtrip,results};
 await write(outputDir,'reader-'+replica,p);console.log(JSON.stringify({reader:replica,packets:rows.length,results:results.map(x=>({id:x.id,top3:x.rank.slice(0,3)}))},null,2));await pipe.dispose();
}else throw Error('unknown mode');
