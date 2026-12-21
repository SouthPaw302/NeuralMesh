import {test} from 'node:test';
import assert from 'node:assert/strict';
import {nexusAddition,NexusRemoteClient,configuredNexus} from './nexus-client.mjs';
const q={id:'01234567-0123-4123-8123-0123456789ab',message:'2 + 3',recordExperience:true},on={NEXUS_REMOTE_ENABLED:'1'};
test('default disabled and no consent/external project never invokes',async()=>{
 const fail=()=>{throw Error('must not call')};
 assert.equal(configuredNexus('chat',{}),null);
 assert.equal(await nexusAddition(q,'5','chat',{},fail),null);
 assert.equal(await nexusAddition({...q,recordExperience:false},'5','chat',on,fail),null);
 assert.equal(await nexusAddition({...q,externalProject:'test'},'5','chat',on,fail),null);
 assert.equal(await nexusAddition({...q,message:'write a song'},'5','chat',on,fail),null);
});
test('typed request contains no chat history or user credentials',async()=>{
 const client=()=>({call:async(op,args)=>{
  assert.equal(op,'verified-addition');assert.deepEqual(args,{id:q.id+'-nexus-add',values:[2,3]});return {sum:5,sha256:'a'.repeat(64)};
 }});
 assert.equal((await nexusAddition({...q,history:[{role:'user',content:'private'}]},'5','chat',on,client)).verified,true);
});
test('failure and disagreement are non-authoritative',async()=>{
 for(const f of [()=>{throw Error('offline')},()=>({call:async()=>({sum:6,sha256:'a'.repeat(64)})})])assert.equal((await nexusAddition(q,'5','chat',on,f)).verified,false);
});
test('invalid origins, roles and credentials rejected',()=>{
 const cfg={endpoint:'https://nexus.example/v1/operation',repo:'fixture/test',principal:'test',key:'a'.repeat(64),role:'chat'};
 assert.throws(()=>new NexusRemoteClient({...cfg,endpoint:'http://nexus.example/v1/operation'}));
 assert.throws(()=>new NexusRemoteClient({...cfg,endpoint:'https://x:y@nexus.example/v1/operation'}));
 assert.throws(()=>new NexusRemoteClient({...cfg,role:'admin'}));
 assert.throws(()=>new NexusRemoteClient({...cfg,key:'abcd'}));
});
