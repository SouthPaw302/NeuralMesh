import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {execFile,spawn} from 'node:child_process';
import {promisify} from 'node:util';
import {setTimeout as delay} from 'node:timers/promises';
import {Store,read,save,verifyReceipt} from './operational-runtime.mjs';
import {unwrap} from './experiential-memory.mjs';
import {expandedLock,expandedRoles} from './expanded-specialists.mjs';
const exec=promisify(execFile),[mode,dir='expanded-proof']=process.argv.slice(2);
const db=path.join(dir,'queue.db'),base=await read('memory/runtime-state-v2.json'),fixtures=await read('expanded-fixtures.json');
const instructions={math:'Solve the mathematics problem',coding:'Produce the requested Python code',reasoning:'Answer the question from the supplied document',translation:'Translate Spanish to English',audio:'Transcribe the supplied speech'};
async function task(x){
 const q={specialist:x.role,instruction:instructions[x.role]};
 if(x.role==='audio'){
  const wav=path.join(dir,x.id+'.wav'),raw=path.join(dir,x.id+'.pcm');
  await exec('espeak-ng',['-v','en-us','-s','140','-w',wav,x.speech]);
  await exec('ffmpeg',['-hide_banner','-loglevel','error','-y','-i',wav,'-ac','1','-ar','16000','-f','s16le',raw]);
  q.audio={encoding:'pcm_s16le',sample_rate:16000,base64:(await fs.readFile(raw)).toString('base64')};
  await fs.rm(wav);await fs.rm(raw);
 }else{q.text=x.text;if(x.role==='reasoning')q.context=x.context;}
 return {id:x.id,clauses:[q]};
}
function semantic(x,n,expected){
 if(n.role==='math'){
  const nums=n.native[0].generated_text.match(/-?\d+(?:\.\d+)?/g)??[];
  return nums.length>0&&Number(nums.at(-1))===expected;
 }
 if(n.role==='coding')return new RegExp(expected).test(n.native[0].generated_text);
 if(n.role==='reasoning')return n.native.answer.trim().toLowerCase()===expected.toLowerCase();
 const text=n.role==='translation'?n.native[0].translation_text:n.native.text;
 return expected.every(w=>new RegExp(w,'i').test(text));
}
if(mode==='prepare'){
 await fs.mkdir(dir,{recursive:true});const s=new Store(db);s.restore(base);s.close();
 const token=crypto.randomBytes(24).toString('hex'),port=18767;
 const server=spawn(process.execPath,['runtime-cli.mjs','serve',db,String(port)],{env:{...process.env,NEURALMESH_TOKEN:token},stdio:['ignore','inherit','inherit']});
 const api=async(method,url,body)=>fetch('http://127.0.0.1:'+port+url,{method,headers:{authorization:'Bearer '+token,'content-type':'application/json'},...(body===undefined?{}:{body:JSON.stringify(body)})});
 try{
  let ready=false;for(let i=0;i<60;i++){try{if((await api('GET','/health')).ok){ready=true;break;}}catch{}await delay(100);}assert(ready);
  assert.equal((await api('POST','/tasks',{id:'bad-audio',clauses:[{specialist:'audio',instruction:'Transcribe',audio:{encoding:'pcm_s16le',sample_rate:44100,base64:'AAAA'}}]})).status,400);
  assert.equal((await api('POST','/tasks',{id:'bad-role',clauses:[{specialist:'unknown',instruction:'Do something',text:'x'}]})).status,400);
  for(const x of fixtures){const r=await api('POST','/tasks',await task(x));assert.equal(r.status,202,await r.clone().text());assert.equal((await r.json()).duplicate,false);}
 }finally{server.kill('SIGTERM');await new Promise(resolve=>server.once('exit',resolve));}
 const store=new Store(db);
 for(const x of fixtures){const t=store.claim();assert.equal(t.payload.task.id,x.id);await save(path.join(dir,'tickets',x.id+'.json'),t);}
 assert.equal(store.claim(),null);store.close();console.log('Accepted 20 explicit specialist API requests');
}else if(mode==='evaluate'){
 const truth=await read('expanded-truth.json'),store=new Store(db),old=store.read().memory;
 assert.deepEqual(old,base.memory);const details=[],families=Object.fromEntries(expandedRoles.map(r=>[r,{passed:0,total:0,bytes:Object.values(expandedLock[r].artifacts).reduce((s,x)=>s+x.bytes,0)}]));
 for(const x of fixtures){
  const t=await read(path.join(dir,'tickets',x.id+'.json')),r=await read(path.join(dir,'receipts',x.id+'.json')),p=verifyReceipt(t,r),n=unwrap(p.outputs[0].packet);
  assert.equal(p.source.run,process.env.GITHUB_RUN_ID);assert.equal(p.source.commit,process.env.GITHUB_SHA);assert.equal(n.role,x.role);
  const pass=semantic(x,n,truth[x.id]);families[x.role].total++;families[x.role].passed+=Number(pass);
  details.push({id:x.id,role:x.role,pass,output:n.role==='reasoning'?n.native.answer:n.role==='translation'?n.native[0].translation_text:n.role==='audio'?n.native.text:n.native[0].generated_text});
  assert.equal(store.finish(t,r).duplicate,false);assert.equal(store.finish(t,r).duplicate,true);
 }
 const s=store.read();assert.equal(s.memory.records.length,111);assert.deepEqual(s.memory.records.slice(0,91),old.records);
 const passed=details.filter(x=>x.pass).length,accepted=passed>=18&&Object.values(families).every(x=>x.passed>=3&&x.total===4);
 const m={schema:'neuralmesh-expansion-proof-v1',accepted,passed,total:20,structural:20,original_records:91,records:111,root:s.memory.root,prior_root:old.root,families,details};
 await save(path.join(dir,'state.json'),s);await save(path.join(dir,'metrics.json'),m);console.log(JSON.stringify(m));store.close();
}else if(mode==='restore-check'){
 const store=new Store(db);assert.equal(store.read().memory.records.length,111);
 store.submit({id:'expand-recall',clauses:[{recall:'translation',query:'El gato duerme en la silla.'}]});store.close();
}else if(mode==='restore-evaluate'){
 const store=new Store(db),s=store.read(),prior=await read('memory/expanded-state-v1.json');assert.equal(s.memory.records.length,112);assert.deepEqual(s.memory.records.slice(0,111),prior.memory.records);
 const n=unwrap(s.memory.records.at(-1).content.receipt.payload.outputs[0].packet);assert.equal(n.record_id,'runtime:expand-12:0');assert.equal(n.native.payload.role,'translation');
 const m={accepted:true,restored:111,appended:1,records:112,recalled:n.record_id,root:s.memory.root};await save(path.join(dir,'restored-state.json'),s);await save(path.join(dir,'restore-metrics.json'),m);console.log(JSON.stringify(m));store.close();
}else throw Error('unknown proof mode');
