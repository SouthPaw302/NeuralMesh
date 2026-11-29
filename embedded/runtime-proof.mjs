import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {spawn} from 'node:child_process';
import {setTimeout as delay} from 'node:timers/promises';
import {Store,read,save,work,verifyReceipt,CAP,LEASE_MS} from './operational-runtime.mjs';
import {unwrap} from './experiential-memory.mjs';
const [mode,dir='runtime-proof']=process.argv.slice(2);
const db=path.join(dir,'queue.db');
const base=await read('memory/snapshot-v3.json');
const specs=[
['embedding','Create a normalized semantic vector for this passage','An amber lighthouse guides ships through the midnight fog.'],
['sentiment','Classify the emotional polarity of this review','I loved the magnificent concert and wonderful performance.','POSITIVE'],
['entities','Extract named people and locations from this text','Emma met Alice in London.',['Emma','Alice','London']],
['generation','Generate a short continuation of this unfinished sentence','A forest is a place where'],
['vision','Recognize the main object in this photograph','cat.png','cat|tabby'],
['embedding','Generate a text embedding for meaning-based similarity search','A violinist rehearses a concerto.'],
['sentiment','Determine whether the customer feedback is positive or negative','The awful broken chair was a complete disappointment.','NEGATIVE'],
['entities','Identify personal names and geographic locations','James visited Paris with Mary.',['James','Paris','Mary']],
['generation','Write the next few words of the following incomplete phrase','The moon shines at night because'],
['vision','Classify the visible object in this picture','coffee.png','coffee|cup|espresso'],
['embedding','Map the following text to a dense semantic feature vector','A scientist studies the stars through a telescope.'],
['sentiment','Assess whether this review expresses praise or criticism','I am delighted with the fantastic service.','POSITIVE'],
['entities','Recognize the named individuals and places in the sentence','David traveled to Rome.',['David','Rome']],
['generation','Complete this opening sentence with new text','The birds fly over'],
['vision','Predict the category of the object in the attached image','rocket.png','rocket|missile|space shuttle|projectile'],
['embedding','Produce an embedding representing the meaning of the passage','A farmer grows wheat in a field.'],
['sentiment','Analyze the positive or negative sentiment of the opinion','I hated the terrible hotel room.','NEGATIVE'],
['entities','Tag the names of people and cities','Sophia lives in Berlin.',['Sophia','Berlin']],
['generation','Finish the supplied text with a short continuation','The river flows toward'],
['vision','Identify the main subject visible in the photo','astronaut.png','oxygen mask|space shuttle|helmet|respirator|astronaut']
];
const id=i=>'live-'+String(i).padStart(2,'0');
async function task(i){const [role,instruction,input]=specs[i];return {id:id(i),clauses:[role==='vision'?{instruction,image:{mime:'image/png',base64:(await fs.readFile(path.join('proof-images',input))).toString('base64')}}:{instruction,text:input}]};}
function checkOutput(i,n){const [role,, ,expected]=specs[i];assert.equal(n.role,role);if(role==='sentiment')assert.equal(n.native[0].label,expected);if(role==='entities')assert(expected.every(w=>n.native.some(x=>x.word.toLowerCase()===w.toLowerCase()&&/PER|LOC/.test(x.entity))));if(role==='vision')assert(n.native.some(x=>new RegExp(expected,'i').test(x.label)));if(role==='generation')assert(n.native[0].generated_text.trim()&&n.status==='unverified-generation');}
if(mode==='prepare'){
 await fs.mkdir(dir,{recursive:true});const s=new Store(db);s.init(base);s.close();
 const token=crypto.randomBytes(24).toString('hex'),port=18765;
 const server=spawn(process.execPath,['runtime-cli.mjs','serve',db,String(port)],{env:{...process.env,NEURALMESH_TOKEN:token},stdio:['ignore','inherit','inherit']});
 const api=async(method,url,body,auth=true)=>fetch('http://127.0.0.1:'+port+url,{method,headers:{...(auth?{authorization:'Bearer '+token}:{}),'content-type':'application/json'},...(body===undefined?{}:{body:JSON.stringify(body)})});
 try{
  let ready=false;for(let i=0;i<60;i++){try{if((await api('GET','/health')).ok){ready=true;break;}}catch{}await delay(100);}assert(ready);
  assert.equal((await api('GET','/health',undefined,false)).status,401);
  assert.equal((await api('POST','/tasks',{id:'bad',clauses:[]})).status,400);
  const tasks=await Promise.all(specs.map((_,i)=>task(i)));
  for(const t of tasks){const r=await api('POST','/tasks',t);assert.equal(r.status,202);assert.equal((await r.json()).duplicate,false);}
  assert.equal((await (await api('POST','/tasks',tasks[0])).json()).duplicate,true);
  assert.equal((await api('POST','/tasks',{...tasks[0],clauses:[{instruction:'Encode text',text:'different'}]})).status,409);
  assert.equal((await api('POST','/tasks',{...tasks[0],id:'overflow'})).status,429);
  const q=await (await api('GET','/tasks/'+id(0))).json();assert.equal(q.status,'pending');
 }finally{server.kill('SIGTERM');await new Promise(resolve=>server.once('exit',resolve));}
 const store=new Store(db);
 for(let i=0;i<20;i++){const t=store.claim();assert(t);await save(path.join(dir,'tickets',t.payload.task.id+'.json'),t);}
 assert.equal(store.claim(),null);store.close();
 // Isolated lease and failure tests; no mock output is published.
 const tmp=new Store(path.join(dir,'test.db'));tmp.init(base);
 tmp.submit({id:'lease-test',clauses:[{instruction:'Encode text',text:'test'}]});
 const first=tmp.claim(1000);const second=tmp.claim(1000+LEASE_MS+1);assert.equal(second.payload.delivery,2);
 assert.throws(()=>tmp.reject(first,1000+LEASE_MS+2),/stale lease/);
 assert.equal(tmp.reject(second,1000+LEASE_MS+2),'failed');
 assert.equal(tmp.read().memory.records.length,base.records.length);assert.equal(tmp.claim(),null);tmp.close();
 await save(path.join(dir,'intake-tests.json'),{auth:true,invalid:true,idempotent:true,conflict:true,capacity:true,lease_expiry:true,stale_token:true,failed_no_append:true,api_submissions:20});
 console.log('API accepted 20 caller tasks; all intake and lease tests passed');
}else if(mode==='evaluate'){
 const store=new Store(db),intake=await read(path.join(dir,'intake-tests.json'));
 const old=store.read().memory;assert.deepEqual(old,base);let completed=0;
 for(let i=0;i<20;i++){
  const t=await read(path.join(dir,'tickets',id(i)+'.json')),r=await read(path.join(dir,'receipts',id(i)+'.json'));
  const p=verifyReceipt(t,r);assert.equal(p.source.run,process.env.GITHUB_RUN_ID);assert.equal(p.source.commit,process.env.GITHUB_SHA);checkOutput(i,unwrap(p.outputs[0].packet));
  assert.equal(store.finish(t,r).duplicate,false);assert.equal(store.finish(t,r).duplicate,true);completed++;
 }
 const state=store.read();assert.equal(state.memory.records.length,90);assert.deepEqual(state.memory.records.slice(0,70),old.records);assert(state.jobs.every(j=>j.status==='completed'));
 await save(path.join(dir,'state.json'),state);const metrics={schema:'neuralmesh-runtime-proof-v1',accepted:true,completed,prior:70,records:90,root:state.memory.root,all_routes_and_behavior:true,duplicate_completion:true,intake};await save(path.join(dir,'metrics.json'),metrics);console.log(JSON.stringify(metrics));store.close();
}else if(mode==='restore-check'){
 const s=new Store(db),old=s.read();assert.equal(old.memory.records.length,90);assert.equal(old.jobs.filter(j=>j.status==='completed').length,20);
 s.submit({id:'followup-recall',clauses:[{recall:'embedding',query:'An amber lighthouse guides ships through the midnight fog.'}]});s.close();
}else if(mode==='restore-evaluate'){
 const s=new Store(db),state=s.read();assert.equal(state.memory.records.length,91);const prev=await read('memory/runtime-state-v1.json');assert.deepEqual(state.memory.records.slice(0,90),prev.memory.records);
 const last=state.memory.records.at(-1).content,packet=unwrap(last.receipt.payload.outputs[0].packet);
 assert.equal(packet.role,'recall');assert.equal(packet.record_id,'runtime:live-00:0');assert.equal(state.jobs.at(-1).status,'completed');
 await save(path.join(dir,'restored-state.json'),state);
 const metrics={accepted:true,restored:90,appended:1,records:91,recalled:packet.record_id,root:state.memory.root,prior_root:prev.memory.root};await save(path.join(dir,'restore-metrics.json'),metrics);console.log(JSON.stringify(metrics));s.close();
}else throw Error('unknown proof mode');
