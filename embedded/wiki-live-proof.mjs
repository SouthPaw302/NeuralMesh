import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {loadModel,encode} from './cognitive-router.mjs';
import {lookup,formatBrain} from './brain-lookup.mjs';
import {ipc} from './brain-maintenance.mjs';
import {seal,open} from '../cloud/lib/protocol.mjs';
const db=process.env.NEURALMESH_BRAIN_DB;
assert(db,'Private database unavailable');
let pipe;
try{
 pipe=await loadModel('embedding');
 const result=await lookup(db,'private Second Brain SQLite snapshot Google Drive file',t=>encode(pipe,t),{purpose:'wiki',strict:true});
 assert.equal(result.status,'matched');
 assert(result.records.every(r=>r.category==='wiki'&&r.scope==='public'&&r.vector?.length===384));
 const current=await ipc('wiki-exact',db,{query:'cabin'}),prior=await ipc('wiki-history',db,{query:'cabin@v1'});
 assert(current.body.includes('hosted cabin')&&prior.body.includes('earlier local Studio'));
 assert.notEqual(current.revision,prior.revision);
 assert.equal(await ipc('wiki-history',db,{query:'cabin@v99'}),null);
 const excerpt=formatBrain(result);
 assert.match(excerpt,/Google Drive/);
 assert.match(excerpt,/Revision: v1-/);
 assert.match(excerpt,/https:\/\/github\.com\/SouthPaw302\/NeuralMesh\/blob\/[0-9a-f]{40}\/wiki\/pages\//);
 console.log('WIKI_REAL_EMBEDDING_RETRIEVAL=true CURRENT_AND_HISTORICAL=true MISSING_REVISION_ABSTAINS=true');
}finally{if(pipe)await pipe.dispose();}
const id=crypto.randomUUID(),key=crypto.randomBytes(32),q={id,mode:'knowledge',message:'Second Brain: wiki-ask: Where is the private Second Brain snapshot stored? Quote the exact source sentence.',context:'',history:[],issued:Date.now(),recordExperience:false};
try{
 const child=spawnSync(process.execPath,['cloud-chat.mjs'],{env:{...process.env,NEURALMESH_BRIDGE_KEY:key.toString('hex'),MESH_REQUEST_ID:id,MESH_ENVELOPE:seal(q,key,id,'request'),RUNTIME_FETCH_MODELS:'1'},stdio:'inherit',timeout:600000});
 assert.equal(child.status,0,'Wiki chat worker exit');
 const a=open((await fs.readFile(process.env.RUNNER_TEMP+'/response.txt','utf8')).trim(),key,id,'response');
 assert.equal(a.role,'knowledge');assert.equal(a.error,undefined);assert.equal(a.experienceJournal,'disabled');
 assert.match(a.output,/Google Drive/i);
 assert.match(a.output,/https:\/\/github\.com\/SouthPaw302\/NeuralMesh\/blob\/[0-9a-f]{40}\/wiki\/pages\//);
 console.log(JSON.stringify({wikiChat:true,directCortex:a.qualification==='Exact quoted wiki evidence; project-scoped',excerptFallback:a.qualification!=='Exact quoted wiki evidence; project-scoped',cortexInvoked:a.trace?.some(x=>x.role==='cortex')??false}));
}finally{await fs.rm(process.env.RUNNER_TEMP+'/response.txt',{force:true});}
