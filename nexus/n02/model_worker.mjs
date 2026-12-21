// One finite generation task, no tools or external calls. Explicit trusted N01 bundle path.
import {readFile,stat} from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {createHash} from 'node:crypto';
import {resolve,join,sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {performance} from 'node:perf_hooks';
const SHA='eb0d67c7e3b7d40f42d681b5f2eff4cef78968afe3f76c954f987dd870327a2a';
const REV='b8a5c0f183b78c55955a5364f610c36668b5e681';
const SIZE=180581125;
async function hash(path){const h=createHash('sha256');for await(const c of createReadStream(path))h.update(c);return h.digest('hex')}
const start=performance.now();
let task, report;
try{
 const [bundle,taskPath]=process.argv.slice(2);
 if(!bundle||!taskPath||process.argv.length!==4)throw Error('usage: node model_worker.mjs TRUSTED_BUNDLE TASK_JSON');
 const root=resolve(bundle);
 if((await stat(taskPath)).size>4096)throw Error('task too large');
 task=JSON.parse(await readFile(taskPath,'utf8'));
 if(!task||Object.keys(task).sort().join(',')!=='id,kind,payload'||task.kind!=='generate'||typeof task.id!=='string'||!task.id||task.id.length>64)throw Error('invalid task contract');
 if(!task.payload||Object.keys(task.payload).sort().join(',')!=='max_new_tokens,prompt'||typeof task.payload.prompt!=='string'||!task.payload.prompt.trim()||task.payload.prompt.length>2000||!Number.isInteger(task.payload.max_new_tokens)||task.payload.max_new_tokens<1||task.payload.max_new_tokens>32)throw Error('invalid generation payload');
 const m=JSON.parse(await readFile(join(root,'manifest.json'),'utf8'));
 if(m.revision!==REV||m.weight_sha256!==SHA||m.weight_bytes!==SIZE||m.runtime!=='@huggingface/transformers@3.5.2')throw Error('model lock mismatch');
 const bytes=join(root,'models/smollm2/onnx/model_q4.onnx');
 if((await stat(bytes)).size!==SIZE||await hash(bytes)!==SHA)throw Error('weight mismatch');
 for(const [f,d] of Object.entries(m.files)){
  const p=resolve(root,f);if(!p.startsWith(root+sep))throw Error('invalid manifest path');
  if(await hash(p)!==d)throw Error('manifest mismatch: '+f);
 }
 const entry=join(root,'node_modules/@huggingface/transformers/dist/transformers.node.mjs');
 const {pipeline,env}=await import(pathToFileURL(entry).href);
 env.allowRemoteModels=false;env.allowLocalModels=true;env.localModelPath=join(root,'models')+sep;
 const t=performance.now();
 const g=await pipeline('text-generation','smollm2',{dtype:'q4',device:'cpu',local_files_only:true,session_options:{intraOpNumThreads:2,interOpNumThreads:1}});
 const model_load_ms=performance.now()-t;
 try{
  const t2=performance.now();const out=await g([{role:'user',content:task.payload.prompt}],{max_new_tokens:task.payload.max_new_tokens,do_sample:false,return_full_text:false});
  const value=out[0]?.generated_text;const answer=Array.isArray(value)?value.at(-1)?.content:value;
  if(typeof answer!=='string'||!answer.trim())throw Error('no completion');
  report={id:task.id,kind:'generate',status:'done',result:{text:answer},verified_weight_sha256:SHA,model_load_ms,inference_ms:performance.now()-t2,peak_rss_kib:process.resourceUsage().maxRSS};
 }finally{await g.dispose()}
}catch(e){report={id:task?.id??null,kind:'generate',status:'blocked',error:String(e)};process.exitCode=2}
report.elapsed_ms=performance.now()-start;console.log(JSON.stringify(report,null,2));
