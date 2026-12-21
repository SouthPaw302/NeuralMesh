// Run from embedded/ after existing pinned expanded-models.py download --role coding.
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import {createReadStream} from 'node:fs';
const baseline=JSON.parse(await fs.readFile('../nexus/n21_n30/model-baseline.json','utf8'));
const candidate=JSON.parse(await fs.readFile('expanded-model-lock.json','utf8')).coding;
const modelRoot=path.resolve('models',candidate.repo);
for(const [n,f] of Object.entries(candidate.artifacts)){
 const p=path.join(modelRoot,n);if((await fs.stat(p)).size!==f.bytes)throw Error('model size mismatch');
 const h=createHash('sha256');for await(const c of createReadStream(p))h.update(c);if(h.digest('hex')!==f.sha256)throw Error('model hash mismatch');
}
const {pipeline,env}=await import(pathToFileURL(path.resolve('node_modules/@huggingface/transformers/dist/transformers.node.mjs')).href);
env.allowRemoteModels=false;env.allowLocalModels=true;env.localModelPath=path.resolve('models')+'/';
const start=performance.now();
const g=await pipeline('text-generation',candidate.repo,{dtype:candidate.dtype,device:'cpu',local_files_only:true,session_options:{intraOpNumThreads:2,interOpNumThreads:1}});
const load_ms=performance.now()-start,rows=[];
try{
 for(const {kind,prompt,expected} of baseline.rows){
  const t=performance.now(),o=await g([{role:'user',content:prompt}],{max_new_tokens:16,do_sample:false,return_full_text:false});
  const v=o[0]?.generated_text,answer=Array.isArray(v)?v.at(-1)?.content:v;
  if(typeof answer!=='string')throw Error('no output');rows.push({kind,prompt,expected,answer,pass:expected.toLowerCase()===answer.trim().toLowerCase(),ms:performance.now()-t});
 }
}finally{await g.dispose();}
console.log(JSON.stringify({status:'executed',model:candidate.repo,revision:candidate.revision,weight_sha256:candidate.artifacts['onnx/model_q4.onnx'].sha256,bytes:candidate.artifacts['onnx/model_q4.onnx'].bytes,baseline_exact:baseline.exact,exact:rows.filter(r=>r.pass).length,total:rows.length,load_ms,elapsed_ms:performance.now()-start,peak_rss_kib:process.resourceUsage().maxRSS,rows},null,2));
