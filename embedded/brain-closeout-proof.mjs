import assert from 'node:assert/strict';
import {loadModel,encode} from './cognitive-router.mjs';
import {lookup} from './brain-lookup.mjs';
import {acceptedCheckpoint,ipc} from './brain-maintenance.mjs';
import {verify} from './continuous-learning.mjs';
let pipe;try{
 const db=process.env.NEURALMESH_BRAIN_DB;pipe=await loadModel('embedding');
 for(const q of ['NeuralMesh distributed reasoning','NeuralMesh continuous learning','Stage 23 durable storage restoration sentinel']){
  const r=await lookup(db,q,t=>encode(pipe,t));assert.equal(r.status,'matched');assert.equal(r.method,'semantic-lexical');assert(r.records.every(x=>x.locator&&x.confidence&&x.vector?.length===384));
 }
 const cp=await acceptedCheckpoint(db);assert(verify(cp).events.length>=70);
 const graph=await ipc('graph',db);assert(graph.nodes.length>10&&graph.edges.length>0);
 console.log('RESTORED_SEMANTIC_RETRIEVAL=true ROUTER_REPLAY=true GRAPH_CONTRACT=true');
}catch{console.log('RESTORED_CLOSEOUT_FAILED');process.exitCode=1;}finally{if(pipe)await pipe.dispose();}
