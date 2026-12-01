import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import {candidateFor} from './cloud-learning.mjs';
import {persistVectors} from './brain-maintenance.mjs';
import {loadModel,encode} from './cognitive-router.mjs';
import {lookup} from './brain-lookup.mjs';
import {acceptedCheckpoint,ipc} from './brain-maintenance.mjs';
import {verify} from './continuous-learning.mjs';
let pipe;try{
 const db=process.env.NEURALMESH_BRAIN_DB;pipe=await loadModel('embedding');
 for(const [q,purpose] of [['NeuralMesh distributed reasoning','evidence'],['NeuralMesh continuous learning','evidence'],['Stage 23 durable storage restoration sentinel','history']]){
  const r=await lookup(db,q,t=>encode(pipe,t),{purpose});assert.equal(r.status,'matched');assert.equal(r.method,'semantic-lexical');assert(r.records.every(x=>x.locator&&x.confidence&&x.vector?.length===384));
 }
 const cp=await acceptedCheckpoint(db);assert(verify(cp).events.length>=70);
 const graph=await ipc('graph',db);assert(graph.nodes.length>10&&graph.edges.length>0);
 const scratch=db+'.synthetic-test';await fs.copyFile(db,scratch);try{
  const mid=crypto.randomUUID();await ipc('remember',scratch,{rid:mid,text:'Synthetic Stage 23 verification: the quartz lantern is stored in the fictional test archive.',kind:'episodic'});
  await persistVectors(scratch,pipe);
  const found=await lookup(scratch,'quartz lantern fictional test archive',t=>encode(pipe,t),{purpose:'history'});
  assert(found.records.some(x=>x.body.includes('quartz lantern')));
  const baseline=JSON.parse(await fs.readFile('evidence/stage16/generation-2.json','utf8'));verify(baseline);
  const candidate=await candidateFor(baseline,[{id:crypto.randomUUID(),text:'Explain how rain forms in clouds.',role:'generation'}],pipe);
  assert(candidate.stats.promoted&&candidate.stats.heldoutAfter>candidate.stats.heldoutBefore&&candidate.stats.retentionAfter>=candidate.stats.retentionBefore);
  await ipc('set-checkpoint',scratch,{payload:candidate.checkpoint,metrics:candidate.stats});
  assert.equal((await acceptedCheckpoint(scratch)).sha256,candidate.checkpoint.sha256);
  console.log('SYNTHETIC_MEMORY_WRITE_RECALL=true EVALUATED_CHECKPOINT_SAVE_REPLAY=true');
 }finally{await fs.rm(scratch,{force:true});}
 console.log('RESTORED_SEMANTIC_RETRIEVAL=true ROUTER_REPLAY=true GRAPH_CONTRACT=true');
}catch{console.log('RESTORED_CLOSEOUT_FAILED');process.exitCode=1;}finally{if(pipe)await pipe.dispose();}
