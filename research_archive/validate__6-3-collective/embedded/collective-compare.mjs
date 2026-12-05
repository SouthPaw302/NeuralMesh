// Public benchmark only. Fixed transport key is not a production secret.
import fs from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {seal,open} from '../cloud/lib/protocol.mjs';
import {unwrap} from './experiential-memory.mjs';
import {meshTier} from './mesh-chat-contract.mjs';
import {cases} from './collective-cases.mjs';
const f=cases[process.env.CASE],id=process.env.MESH_REQUEST_ID,k=Buffer.from(process.env.NEURALMESH_BRIDGE_KEY,'hex'),tmp=process.env.RUNNER_TEMP,run=process.env.GITHUB_RUN_ID,commit=process.env.GITHUB_SHA;
assert(f&&id&&k.length===32);
const action=process.argv[2],request={id,mode:'auto',message:f.question,context:f.context??'',history:f.history??[],issued:Date.now(),recordExperience:false};
if(action==='init'){
 assert(meshTier(request)>0);
 await fs.appendFile(process.env.GITHUB_ENV,'MESH_ENVELOPE='+seal(request,k,id,'request')+'\n');
}else if(action==='report'){
 const read=async (p,kind)=>open((await fs.readFile(path.join(tmp,p),'utf8')).trim(),k,id,kind);
 const kind=p=>'mesh-chat-'+run+'-'+commit+'-'+p;
 const w=await read('mesh-plan/plan.txt',kind('plan')),plan=unwrap(w);
 const b=unwrap(await read('cortex-baseline/baseline.txt',kind('cortex-baseline')));
 const response=await read('response.txt','response');
 assert.equal(plan.q.message,f.question);assert.equal(plan.q.context,request.context);assert.deepEqual(plan.q.history,request.history);
 assert.equal(b.planHash,w.sha256);assert.equal(response.commit,commit);assert.equal(response.id,id);
 const score=(output,flags)=>({output,flags,checks:f.checks.map(x=>new RegExp(x,'is').test(output)),usable:!flags.length&&f.checks.every(x=>new RegExp(x,'is').test(output))});
 const baseline=score(b.text,b.flags),deliveredBaseline=score(b.flags.length?'I could not produce a reliable complete answer.':b.text,b.flags),final=score(response.output,response.quality);
 const peer=[];
 if(b.routing.assist){for(const t of plan.tasks){const p=unwrap(await read('mesh-workers/'+t.id+'.txt',kind('worker-'+t.id)));assert.equal(p.planHash,w.sha256);peer.push({slot:t.id,role:p.role,accepted:p.accepted,...score(p.text,p.accepted?[]:['rejected'])});}}
 const result={case:process.env.CASE,commit,question:f.question,evidenceSha:createHash('sha256').update(JSON.stringify([plan.q.context,plan.q.history,plan.records])).digest('hex'),tier:meshTier(plan.q),baseline,deliveredBaseline,final,routing:b.routing,origin:response.origin,peer,baselineMs:b.readyMs,finalMs:response.inferenceMs,cognition:response.cognition??null,comparison:final.usable&&!deliveredBaseline.usable?'win':!final.usable&&deliveredBaseline.usable?'loss':final.usable?'tie-pass':'tie-fail'};
 console.log(JSON.stringify(result));
 await fs.writeFile(path.join(tmp,'collective-report.json'),JSON.stringify(result,null,2));
}else throw Error('unknown benchmark action');
