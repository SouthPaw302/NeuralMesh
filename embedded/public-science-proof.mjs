import {spawnSync} from 'node:child_process';
import {mkdtemp,readFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import {seal,open} from '../cloud/lib/protocol.mjs';
const tmp=await mkdtemp(path.join(tmpdir(),'science-proof-'));
try{
 for(const [message,expected] of [['Science: Mars orbital period','687.0 days'],['Science: Mars mass in 1980','No exact supported record']]){
  const id=crypto.randomUUID(),k=crypto.randomBytes(32),q={id,mode:'auto',message,context:'PRIVATE-CANARY',history:[],issued:Date.now(),recordExperience:true};
  const env={...process.env,RUNNER_TEMP:tmp,GITHUB_RUN_ID:process.env.GITHUB_RUN_ID??'test',NEURALMESH_BRIDGE_KEY:k.toString('hex'),MESH_REQUEST_ID:id,MESH_ENVELOPE:seal(q,k,id,'request'),NEURALMESH_BRAIN_DB:'/nonexistent/private-db',RUNTIME_FETCH_MODELS:'0'};
  const x=spawnSync(process.execPath,['cloud-chat.mjs'],{env,encoding:'utf8',timeout:30000});
  assert.equal(x.status,0,x.stderr);const answer=open((await readFile(path.join(tmp,'response.txt'),'utf8')).trim(),k,id,'response');
  assert.equal(answer.id,id);assert.equal(answer.role,'public-science');assert.equal(answer.error,undefined);assert(answer.output.includes(expected));assert(!answer.output.includes('PRIVATE-CANARY'));assert.deepEqual(answer.trace,[]);assert.deepEqual(answer.operations,[]);assert.equal(answer.experienceJournal,'disabled');assert(!x.stdout.includes(message));assert(!x.stdout.includes(expected));
 }
 console.log('Public science encrypted direct-worker proof: matched and unavailable; no model, no private restore, no experience journal.');
}finally{await rm(tmp,{recursive:true,force:true});}
