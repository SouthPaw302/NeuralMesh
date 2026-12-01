import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import fs from 'node:fs/promises';
import {loadModel,encode} from './cognitive-router.mjs';
import {verify} from './continuous-learning.mjs';
import {candidateFor} from './cloud-learning.mjs';
import {key,open,validate} from '../cloud/lib/protocol.mjs';
import {brainCommand,brainCorrection,brainQuery} from './brain-intent.mjs';
const root=fileURLToPath(new URL('../',import.meta.url));
export function ipc(action,db,payload=null,secret=false){return new Promise((resolve,reject)=>{
 const env=secret?process.env:{PATH:process.env.PATH,LANG:'C.UTF-8',PYTHONDONTWRITEBYTECODE:'1',GITHUB_RUN_ID:process.env.GITHUB_RUN_ID??'local'};
 const p=spawn('python',['-m','neural_mesh.second_brain.maintenance',action,db],{cwd:root,env,stdio:['pipe','pipe','ignore']});let chunks=[],n=0;
 const timer=setTimeout(()=>{p.kill();reject(Error('Private IPC timeout'));},120000);p.on('error',()=>{clearTimeout(timer);reject(Error('Private IPC unavailable'));});
 p.stdout.on('data',b=>{n+=b.length;if(n>8_000_000)p.kill();else chunks.push(b);});
 p.on('close',c=>{clearTimeout(timer);try{if(c!==0||n>8_000_000)throw Error();resolve(JSON.parse(Buffer.concat(chunks).toString('utf8')));}catch{reject(Error('Private IPC failed'));}});
 p.stdin.on('error',()=>{});p.stdin.end(JSON.stringify(payload));
});}
export async function persistVectors(db,pipe){
 const rows=await ipc('rows',db);if(rows.length>512)throw Error('Maintenance batch exceeds bound');
 const values=[];for(const r of rows)values.push({id:r.id,vector:await encode(pipe,r.title+' '+r.body)});
 if(values.length)await ipc('vectors',db,values);
 return values.length;
}
export async function acceptedCheckpoint(db){const cp=await ipc('checkpoint',db);if(cp)verify(cp);return cp;}
async function run(){
 const db=process.env.NEURALMESH_BRAIN_DB;let pipe;
 try{
  if(process.argv[2]==='seed'){
   pipe=await loadModel('embedding');
   const original=JSON.parse(await fs.readFile('evidence/stage16/generation-2.json','utf8'));verify(original);
   if(!await acceptedCheckpoint(db))await ipc('set-checkpoint',db,{payload:original,metrics:{source:'Stage 16 accepted public checkpoint',events:70}});
   await ipc('remember',db,{rid:'stage23-durable-proof',text:'NeuralMesh Stage 23 durable storage restoration sentinel; synthetic experiment, not a user fact.',kind:'episodic',proof:true});
   await persistVectors(db,pipe);
   console.log('VECTORS_PERSISTED=true CHECKPOINT_REPLAY_VERIFIED=true');
  }else if(process.argv[2]==='write'){
   const id=process.env.MESH_REQUEST_ID,q=validate(open(process.env.MESH_ENVELOPE,key(process.env.NEURALMESH_BRIDGE_KEY),id,'request'));
   if(q.id!==id||!Number.isFinite(q.issued)||Math.abs(Date.now()-q.issued)>7200000)throw Error();
   const cmd=brainCommand(q);if(!['remember','learn','correct'].includes(cmd))throw Error();
   let receipt={command:cmd};
   if(cmd==='remember'){
    const m=brainQuery(q).match(/^remember(?:\s+(semantic|episodic|procedural))?\s*:\s*(.+)$/is);if(!m||m[2].length>1000)throw Error();
    await ipc('remember',db,{rid:id,text:m[2].trim(),kind:m[1]?.toLowerCase()??'semantic'});receipt.saved=true;
   }else if(cmd==='correct'){
    const correction=brainCorrection(q);if(!correction)throw Error();
    const lesson=await ipc('correct-episode',db,{rid:id,...correction});
    pipe=await loadModel('embedding');
    await ipc('vectors',db,[{id:lesson.id,vector:await encode(pipe,lesson.title+' '+lesson.body)}]);
    receipt.saved=true;
   }else{
    const cp=await acceptedCheckpoint(db);if(!cp)throw Error();
    pipe=await loadModel('embedding');
    const result=await candidateFor(cp,q.feedback??[],pipe);if(result.stats.promoted)await ipc('set-checkpoint',db,{payload:result.checkpoint,metrics:result.stats});receipt.learning=result.stats;
   }
   if(cmd!=='correct'){
    if(!pipe)pipe=await loadModel('embedding');
    await persistVectors(db,pipe);
   }
   await fs.writeFile(process.env.RUNNER_TEMP+'/brain-write-receipt.json',JSON.stringify(receipt),{mode:0o600});
  }else throw Error();
 }catch{console.log('PRIVATE_MAINTENANCE_FAILED');process.exitCode=1;}finally{if(pipe)await pipe.dispose();}
}
if(process.argv[1]===fileURLToPath(import.meta.url))await run();
