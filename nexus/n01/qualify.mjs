import {readFile,stat} from 'node:fs/promises';
import {createReadStream} from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {join,resolve,sep} from 'node:path';
import {performance} from 'node:perf_hooks';
const root=fileURLToPath(new URL('.',import.meta.url));
const sha='eb0d67c7e3b7d40f42d681b5f2eff4cef78968afe3f76c954f987dd870327a2a';
const size=180581125;
const rev='b8a5c0f183b78c55955a5364f610c36668b5e681';
async function hash(path){const h=createHash('sha256');for await(const c of createReadStream(path))h.update(c);return h.digest('hex')}
const t=performance.now();let report={status:'blocked',platform:process.platform,arch:process.arch,node:process.version,revision:rev};
try{
 const m=JSON.parse(await readFile(join(root,'manifest.json'),'utf8'));
 if(m.revision!==rev||m.weight_sha256!==sha||m.weight_bytes!==size||m.runtime!=='@huggingface/transformers@3.5.2')throw Error('model lock mismatch');
 const weight=join(root,'models','smollm2','onnx','model_q4.onnx');
 if((await stat(weight)).size!==size||await hash(weight)!==sha)throw Error('weight mismatch');
 for(const [file,digest] of Object.entries(m.files)){
  const p=resolve(root,file);if(!p.startsWith(resolve(root)+sep))throw Error('invalid manifest path');
  if(await hash(p)!==digest)throw Error('manifest mismatch: '+file);
 }
 // No remote model fetches or hosted inference. Only use explicit local bundle.
 const {pipeline,env}=await import('@huggingface/transformers');
 env.allowRemoteModels=false;env.allowLocalModels=true;env.localModelPath=join(root,'models')+sep;
 const start=performance.now();
 const generator=await pipeline('text-generation','smollm2',{dtype:'q4',device:'cpu',local_files_only:true});
 const load_ms=performance.now()-start;
 const tests=[
 {id:'arithmetic',prompt:'What is 2 + 3? Reply with only the number.',expect:/^\s*5[.!]?\s*$/},
 {id:'extraction',prompt:'The task ID is K17. Reply with only the task ID.',expect:/^\s*K17[.!]?\s*$/i},
 {id:'classification',prompt:'Classify this as positive or negative: I love this book. Reply with one word.',expect:/^\s*positive[.!]?\s*$/i}];
 const results=[];
 for(const test of tests){
  const s=performance.now();
  const out=await generator([{role:'user',content:test.prompt}],{max_new_tokens:24,do_sample:false,return_full_text:false});
  let value=out[0]?.generated_text;
  if(Array.isArray(value)){const last=value.at(-1);value=last?.role==='assistant'?last.content:''}
  if(typeof value!=='string'||!value.trim())throw Error('Empty or unsupported output: '+test.id);
  results.push({id:test.id,prompt:test.prompt,output:value,exact_pass:test.expect.test(value),inference_ms:performance.now()-s});
 }
 report={...report,status:'executed',load_ms,tests:results,exact_pass:results.filter(x=>x.exact_pass).length,rss_bytes:process.memoryUsage().rss,peak_rss_kib:process.resourceUsage().maxRSS};
 await generator.dispose();
}catch(e){report={...report,error:String(e)};process.exitCode=2}
report.elapsed_ms=performance.now()-t;console.log(JSON.stringify(report,null,2));
