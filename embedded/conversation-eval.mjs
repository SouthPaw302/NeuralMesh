import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {seal,open,validate} from '../cloud/lib/protocol.mjs';
import {format,history,screen} from './conversation-eval-lib.mjs';
const fixture=JSON.parse(await fs.readFile('conversation-baseline-001.json','utf8'));
const lane=process.argv[2]??'session';assert(['session','isolated','recall-control'].includes(lane));
const selection=lane==='session'?fixture.cases:lane==='isolated'?fixture.cases.filter(x=>['identity','logic','collective','uncertainty'].includes(x.id)):fixture.cases.filter(x=>['acquire','recall'].includes(x.id));
const dir=await fs.mkdtemp(path.join(process.env.RUNNER_TEMP??os.tmpdir(),'mesh-eval-')),rows=[],messages=[];
const hash=x=>crypto.createHash('sha256').update(JSON.stringify(x)).digest('hex');
const run=process.env.GITHUB_RUN_ID??'local',commit=process.env.GITHUB_SHA??'local';
try{
 for(const c of selection){
 const id=crypto.randomUUID(),k=crypto.randomBytes(32),h=lane==='session'?history(messages):[];
 const q=validate({id,mode:'auto',message:c.message,context:'',history:h,issued:Date.now()});
 const file=path.join(dir,'response.txt');await fs.rm(file,{force:true});
 const start=Date.now(),child=spawnSync(process.execPath,['cloud-chat.mjs'],{env:{...process.env,RUNNER_TEMP:dir,NEURALMESH_BRIDGE_KEY:k.toString('hex'),MESH_REQUEST_ID:id,MESH_ENVELOPE:seal(q,k,id,'request'),RUNTIME_FETCH_MODELS:'1'},stdio:['ignore','pipe','pipe'],maxBuffer:2000000,timeout:600000});
 let a,transport='ok';
 try{assert.equal(child.status,0);a=open((await fs.readFile(file,'utf8')).trim(),k,id,'response');assert.equal(a.id,id);assert.equal(a.runId,process.env.GITHUB_RUN_ID);assert.equal(a.commit,process.env.GITHUB_SHA);}catch{transport='failed';a={error:'Worker or authenticated response verification failed',trace:[]};}
 const display=format(a)??'';
 const row={case:c.id,request:id,historyTurns:h.length,historyHash:hash(h),transport,wallMs:Date.now()-start,actualRole:a.role??null,learnedRoute:a.route??null,trace:a.trace??[],inferenceMs:a.inferenceMs??null,error:a.error??null,output:a.output??null,display,screen:screen(c.id,a)};
 rows.push(row);console.log(JSON.stringify(row));
 if(lane==='session'&&transport==='ok')messages.push({role:'user',content:c.message},{role:'assistant',content:display});
 }
 const proof={schema:'neuralmesh-conversation-eval-v1',run,commit,lane,fixtureSha:hash(fixture),workerSha:hash(await fs.readFile('cloud-chat.mjs','utf8')),rows,transportPassed:rows.filter(x=>x.transport==='ok').length,modelErrors:rows.filter(x=>x.error).length,reviewRequired:true};
 await fs.writeFile(path.join(process.env.RUNNER_TEMP??os.tmpdir(),'conversation-'+lane+'.json'),JSON.stringify(proof,null,2)+'\n');
 console.log(JSON.stringify({lane,cases:rows.length,transportPassed:proof.transportPassed,modelErrors:proof.modelErrors}));assert.equal(proof.transportPassed,rows.length);assert.equal(proof.modelErrors,0);
}finally{await fs.rm(dir,{recursive:true,force:true});}
