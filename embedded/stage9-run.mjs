// Matched public fixtures; real runtime, no private Drive, no user data or live credential.
import fs from 'node:fs/promises';
import path from 'node:path';
import {pathToFileURL} from 'node:url';
import {spawn} from 'node:child_process';
import assert from 'node:assert/strict';
const fixtures=JSON.parse(await fs.readFile(new URL('./stage9-cases.json',import.meta.url)));
const base=path.resolve(process.env.ENGINE_ROOT??'engine'),cwd=path.join(base,'embedded'),temp=process.env.RUNNER_TEMP;
const {seal,open}=await import(pathToFileURL(path.join(base,'cloud/lib/protocol.mjs')));
const {meshTier}=await import(pathToFileURL(path.join(cwd,'mesh-chat-contract.mjs')));
const k=Buffer.alloc(32,43),id='00000000-0000-4000-8000-000000000091';
const version=process.env.ENGINE_VERSION,commit=process.env.ENGINE_COMMIT;
assert(['stable','candidate'].includes(version));assert(/^[a-f0-9]{40}$/.test(commit));
function task(c){return {id,mode:c.mode,message:c.message,context:c.context??'',history:c.history??[],issued:Date.now(),recordExperience:false};}
function child(file,args,q){return new Promise(resolve=>{
 const start=Date.now();const env={...process.env,GITHUB_SHA:commit,MESH_SYNTHETIC:'false',NEURALMESH_BRIDGE_KEY:k.toString('hex'),MESH_REQUEST_ID:id,MESH_ENVELOPE:seal(q,k,id,'request'),BRAIN_WRITE:'false',NEURALMESH_BRAIN_DB:'',RUNTIME_FETCH_MODELS:'1'};
 const p=spawn(process.execPath,[file,...args],{cwd,env,stdio:'inherit'});const timer=setTimeout(()=>p.kill(),900000);p.on('close',code=>{clearTimeout(timer);resolve({code,ms:Date.now()-start})});p.on('error',()=>{clearTimeout(timer);resolve({code:-1,ms:Date.now()-start})});
});}
async function answer(){const x=open((await fs.readFile(path.join(temp,'response.txt'),'utf8')).trim(),k,id,'response');assert.equal(x.commit,commit);return x;}
function score(c,x){const text=String(x?.output??'').trim(),matches=c.exact!==undefined?text===c.exact:(c.all??[]).every(p=>new RegExp(p,'i').test(text))&&!(c.none??[]).some(p=>new RegExp(p,'i').test(text));return !x?.error&&!x?.quality?.length&&!!text&&matches;}
async function report(file,data){await fs.writeFile(path.join(temp,file),JSON.stringify(data,null,2));console.log(JSON.stringify(data));}
const [phase,slot]=process.argv.slice(2);
if(phase==='direct'){
 const c=fixtures.direct.find(x=>x.id===slot);assert(c);const q=task(c),tier=meshTier(q);assert.equal(tier,0);
 const call=await child('cloud-chat.mjs',[],q);let x=null;try{if(call.code===0)x=await answer();}catch{}
 await report('comparison.json',{version,commit,case:c.id,kind:'direct',tier,wallMs:call.ms,passed:score(c,x),output:x?.output??null,quality:x?.quality??[],trace:x?.trace??[],operations:x?.operations??[],error:x?.error??(call.code===0?null:'execution failed')});
}else{
 const c=fixtures.mesh,q=task(c);assert.equal(meshTier(q),8);
 const call=await child('mesh-chat-runtime.mjs',[phase,...(slot?[slot]:[])],q);
 if(phase==='synthesize'){let x=null;try{if(call.code===0)x=await answer();}catch{}
  await report('comparison.json',{version,commit,case:c.id,kind:'mesh',tier:8,wallMs:x?.inferenceMs??null,synthesisWallMs:call.ms,passed:score(c,x),output:x?.output??null,quality:x?.quality??[],cognition:x?.cognition??null,trace:x?.trace??[],error:x?.error??(call.code===0?null:'execution failed')});
 }else assert.equal(call.code,0);
}
