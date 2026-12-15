// Single bounded research demonstration. No models, Cortex, memory, or new engine.
// Reuses Stage 13 receipt primitives, the existing authenticated transport,
// typed graph, targeted repair and independent verifier without modifying them.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import {key as bridgeKey,seal,open} from '../cloud/lib/protocol.mjs';
import {hash,wrap,unwrap} from './computation-primitives.mjs';
import {createState} from './typed-computation-state.mjs';
import {observe,interpret,key} from './typed-computation-operators.mjs';
import {runTypedGraph} from './typed-computation-graph.mjs';
import {verifiedReceipt} from './typed-computation-verify.mjs';
const {GITHUB_RUN_ID:run,GITHUB_SHA:commit,GITHUB_RUN_ATTEMPT:attempt,RUNNER_TEMP:tmp}=process.env;
assert(run&&commit&&attempt&&tmp);
const secret=bridgeKey(process.env.NEURALMESH_BRIDGE_KEY);
const id='00000000-0000-4000-8000-000000000013',names=['observation-a','observation-b','rules'];
const kind=n=>'compositional-state-demo:'+run+':'+commit+':'+attempt+':'+n;
const field=n=>({entity:'equipment',field:n,revision:'r1'});
const requested=['residual','within','unrelated'].map(field);
const filename=n=>new URL('../research_archive/compositional-state-demo/shards/'+n+'.jsonl',import.meta.url);
const exists=async p=>!!(await fs.stat(p).catch(()=>null));
const initial=packets=>createState({request:'partitioned-demo',sources:packets.map(p=>p.source),requested});
const save=async(file,data)=>{await fs.mkdir(path.dirname(file),{recursive:true});await fs.writeFile(file,data+'\n',{mode:0o600});};
const valueMap=g=>Object.fromEntries(g.requested.map(x=>[x.target.field,x.value?.value??null]));
const verifiedMap=v=>Object.fromEntries(v.result.fields.map(x=>[x.target.field,x.verified]));
function decode(n,encoded){
 const p=unwrap(open(encoded,secret,id,kind(n)));
 assert.deepEqual([p.schema,p.run,p.commit,p.attempt,p.shard],['neuralmesh-partition-packet-v1',run,commit,attempt,n]);
 assert.equal(p.source.name,n);assert.equal(p.source.revision,'r1');
 assert(Array.isArray(p.rows)&&p.rows.length>0&&p.rows.length<=8);
 const state=initial([p]),source=state.payload.sources[0];
 for(const row of p.rows){assert.equal(row.type,n==='rules'?'rule':'observation');assert.equal(row.evidence.source,source.id);}
 return p;
}
async function worker(n){
 assert(names.includes(n));
 for(const other of names.filter(x=>x!==n))assert(!(await exists(filename(other))),'worker received another observation shard');
 const source={name:n,revision:'r1',text:await fs.readFile(filename(n),'utf8')};
 const state=initial([{source}]),rows=n==='rules'?interpret(state):observe(state);
 assert(rows.length>0);
 const packet=wrap({schema:'neuralmesh-partition-packet-v1',run,commit,attempt,shard:n,source,rows,runner:hash(run+':'+(process.env.RUNNER_NAME??'unknown'))});
 await save(path.join(tmp,'compositional','packet.txt'),seal(packet,secret,id,kind(n)));
 console.log(JSON.stringify({shard:n,records:rows.length,source:state.payload.sources[0].id,packetSha:packet.sha256}));
}
async function coordinator(){
 for(const n of names)assert(!(await exists(filename(n))),'coordinator unexpectedly has source shard file');
 const encoded=Object.fromEntries(await Promise.all(names.map(async n=>[n,(await fs.readFile(path.join(tmp,'compositional-in','composition-'+n,'packet.txt'),'utf8')).trim()])));
 const packets=names.map(n=>decode(n,encoded[n])),[a,b,rules]=packets;
 const state=initial(packets),correct={residual:4,within:false,unrelated:7};
 // The graph receives candidates only through the delivered packet rows. Its
 // default parser is deliberately not used by the candidate or repair path.
 const derive=(s,observations,repairOperator=()=>[],mode='interactive')=>runTypedGraph(s,{mode,observationOperator:()=>structuredClone(observations),ruleOperator:()=>structuredClone(rules.rows),repairOperator});
 const delivered=[...a.rows,...b.rows],full=await derive(state,delivered);
 const good=verifiedReceipt(state,full);
 assert.deepEqual(valueMap(full),correct);assert(good.result.complete);
 // Withhold the whole message and its source; the graph cannot invent the
 // missing operand. The unaffected branch must still produce its value.
 const withheldState=initial([a,rules]),withheld=await derive(withheldState,a.rows);
 const withheldProof=verifiedReceipt(withheldState,withheld);
 assert.deepEqual(valueMap(withheld),{residual:null,within:null,unrelated:7});
 assert.deepEqual(verifiedMap(withheldProof),{residual:false,within:false,unrelated:true});
 // Authenticate the actual packet, then simulate a sender/transport candidate
 // fault that changes an observation while retaining the authentic source span.
 // A valid digest is not evidence of truth. Repair supplies the original
 // authenticated message, not an answer manufactured by the verifier.
 const corrupted=structuredClone(b);
 corrupted.rows=corrupted.rows.map(n=>n.target.field==='reference'?{...n,value:{...n.value,value:13}}:n);
 const forged=decode('observation-b',seal(wrap(corrupted),secret,id,kind('observation-b')));
 const badRows=[...a.rows,...forged.rows];
 const one=await derive(state,badRows,()=>[],'one-shot');
 const badProof=verifiedReceipt(state,one);
 assert.deepEqual(valueMap(one),{residual:1,within:true,unrelated:7});
 assert.deepEqual(verifiedMap(badProof),{residual:false,within:false,unrelated:true});
 let repairRequests=0;
 const repaired=await derive(state,badRows,(_state,issues)=>{
  repairRequests++;
  const replay=decode('observation-b',encoded['observation-b']);
  const targets=new Set(issues.map(x=>key(x.target)));
  return replay.rows.filter(n=>targets.has(key(n.target)));
 });
 const repairedProof=verifiedReceipt(state,repaired);
 assert.equal(repairRequests,1);assert.deepEqual(valueMap(repaired),correct);assert(repairedProof.result.complete);
 const old=new Map(one.requested.map(x=>[x.target.field,x.node])),trace=repaired.trace[1];
 assert(trace.invalidated.includes(old.get('residual'))&&trace.invalidated.includes(old.get('within')));
 assert(!trace.invalidated.includes(old.get('unrelated')));
 assert(trace.computed.some(x=>x.id===old.get('unrelated')&&x.reused));
 // Also exercise bit corruption and wrong role replay before decoding any data.
 const bytes=Buffer.from(encoded['observation-b'],'base64url');bytes[bytes.length-1]^=1;
 assert.throws(()=>decode('observation-b',bytes.toString('base64url')));
 assert.throws(()=>decode('observation-a',encoded['observation-b']));
 // Equal-input direct parser control; verifies mechanism, not superiority.
 const direct=await runTypedGraph(state);assert.deepEqual(valueMap(direct),correct);
 const receipt={schema:'neuralmesh-compositional-state-demonstration-v1',run,commit,attempt,pass:true,modelCalls:0,cortexCalls:0,
  scope:'Three separate public shard operators; typed graph coordinator computes bounded deterministic operations; independent verifier checks only, does not supply missing outputs. Shared-key transport, not Byzantine isolation or general emergent intelligence.',
  packets:packets.map(p=>({shard:p.shard,source:p.source.name,packetSha:hash(p),rows:p.rows.length,runner:p.runner})),
  full:{values:valueMap(full),verified:good.result,trace:full.trace},
  withheld:{values:valueMap(withheld),verified:withheldProof.result,trace:withheld.trace},
  corruptOneShot:{values:valueMap(one),verified:badProof.result,trace:one.trace},
  repaired:{values:valueMap(repaired),verified:repairedProof.result,trace:repaired.trace,repairRequests},
  directControl:{values:valueMap(direct)},checks:{sourcePartition:true,authenticatedDelivery:true,withholdingBlocksDependents:true,corruptCiphertextRejected:true,wrongRoleReplayRejected:true,validlyResealedWrongObservationRejectedByVerifier:true,correctedPacketReplay:true,downstreamInvalidation:true,unrelatedWorkReused:true,equalInputControl:true}};
 await save(path.join(tmp,'compositional-state-proof.json'),JSON.stringify(receipt,null,2));
 console.log(JSON.stringify({pass:true,run,commit,checks:receipt.checks,full:receipt.full.values,withheld:receipt.withheld.values,repaired:receipt.repaired.values,cortexCalls:0}));
}
try{
 if(process.argv[2]==='worker')await worker(process.argv[3]);
 else if(process.argv[2]==='coordinator')await coordinator();
 else throw Error('unknown phase');
}catch(e){console.error('Compositional state demonstration failed:',e.message);process.exitCode=1;}
