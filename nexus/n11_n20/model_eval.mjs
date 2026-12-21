import {readFile,stat} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {createReadStream} from 'node:fs';
import {resolve,join,sep} from 'node:path';
import {pathToFileURL} from 'node:url';
import {performance} from 'node:perf_hooks';
const root=resolve(process.argv[2]);
const m=JSON.parse(await readFile(join(root,'manifest.json'),'utf8'));
const sha='eb0d67c7e3b7d40f42d681b5f2eff4cef78968afe3f76c954f987dd870327a2a';
async function hash(path){const h=createHash('sha256');for await(const c of createReadStream(path))h.update(c);return h.digest('hex')}
if(m.revision!=='b8a5c0f183b78c55955a5364f610c36668b5e681'||m.weight_sha256!==sha||await hash(join(root,'models/smollm2/onnx/model_q4.onnx'))!==sha)throw Error('wrong model');
for(const [f,d] of Object.entries(m.files)){const p=resolve(root,f);if(!p.startsWith(root+sep)||await hash(p)!==d)throw Error('manifest mismatch')}
const {pipeline,env}=await import(pathToFileURL(join(root,'node_modules/@huggingface/transformers/dist/transformers.node.mjs')).href);
env.allowRemoteModels=false;env.allowLocalModels=true;env.localModelPath=join(root,'models')+sep;
const start=performance.now(), g=await pipeline('text-generation','smollm2',{dtype:'q4',device:'cpu',local_files_only:true,session_options:{intraOpNumThreads:2,interOpNumThreads:1}});
const load_ms=performance.now()-start;
const tests=[
 ['arithmetic','What is 14 + 27? Reply with only the number.','41'],
 ['arithmetic','What is 16 minus 9? Reply with only the number.','7'],
 ['statistics','What is the median of 3, 7, 9? Reply with only the number.','7'],
 ['temperature','Convert 0 Celsius to Fahrenheit. Reply with only the number.','32'],
 ['extraction','The ticket identifier is J84. Reply only with the identifier.','J84'],
 ['classification','Classify as positive or negative: I hate this experience. Reply with one word.','negative'],
 ['logic','All kites are shapes. A red kite is a kite. Is it a shape? Reply yes or no.','yes'],
 ['arithmetic','What is 8 times 7? Reply only with the number.','56']
];
let rows=[];
try{for(const [kind,prompt,expected] of tests){const t=performance.now();const o=await g([{role:'user',content:prompt}],{max_new_tokens:16,do_sample:false,return_full_text:false});const v=o[0]?.generated_text;const answer=Array.isArray(v)?v.at(-1)?.content:v;
if(typeof answer!=='string')throw Error('no output');rows.push({kind,prompt,expected,answer,pass:expected.toLowerCase()===answer.trim().toLowerCase(),ms:performance.now()-t})}}
finally{await g.dispose()}
console.log(JSON.stringify({model:'SmolLM2-135M Q4',weight_sha256:sha,load_ms,rows,exact:rows.filter(r=>r.pass).length,total:rows.length,elapsed_ms:performance.now()-start},null,2));
