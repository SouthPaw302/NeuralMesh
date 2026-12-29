import {SwarmEngine} from './ts-build/dist/core/engine.js';
import {SwarmHttpServer} from './ts-build/dist/server/http-server.js';
import {Mailbox} from '../gemini-restore/nexus/integration_agent_bridge/mailbox.mjs';
import {Worker,isMainThread,parentPort,workerData} from 'node:worker_threads';
import {mkdtempSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {performance} from 'node:perf_hooks';
const n=240, workers=4;
function engine(dir){return new SwarmEngine({dataDir:dir,rateLimitBurst:10000,rateLimitPerMinute:10000});}
function summary(v){v.sort((a,b)=>a-b);return {median_ms:v[Math.floor(v.length/2)],p95_ms:v[Math.floor(v.length*.95)]};}
function run(kind,dir,sid,start,amount,slot){const v=[];let e=kind==='ts'?engine(dir):new Mailbox(join(dir,'mail.sqlite'));for(let j=0;j<amount;j++){const i=start+j,nonce='bench-'+String(i).padStart(6,'0');let t=performance.now();if(kind==='ts') e.dispatchPostMessage(sid,'coordinator',{text:'Synthetic payload '+i,request_id:nonce});else e.send('atlas',{recipient:'gemi',nonce,body:'Synthetic payload '+i});v.push(performance.now()-t);}if(kind==='nexus')e.close();return v;}
if(!isMainThread){try{const {kind,dir,sid,start,amount,slot}=workerData;parentPort.postMessage({v:run(kind,dir,sid,start,amount,slot)});}catch(e){parentPort.postMessage({error:String(e)});}}
else{
const out={};
for(const kind of ['ts','nexus']){
  out[kind]={};
  for(const concurrency of [1,workers]){
    const dir=mkdtempSync(join(tmpdir(),'swarm-qualification-'));
    try{
      const sid=kind==='ts'?engine(dir).createSwarm({title:'Bench'}).swarm_id:null;
      if(kind==='nexus'){new Mailbox(join(dir,'mail.sqlite')).close();}
      const t=performance.now(); let results=[];
      if(concurrency===1)results=[{v:run(kind,dir,sid,0,n,0)}];
      else results=await Promise.all(Array.from({length:concurrency},(_,slot)=>new Promise((res,rej)=>{const w=new Worker(new URL(import.meta.url),{workerData:{kind,dir,sid,start:slot*n/concurrency,amount:n/concurrency,slot}});w.on('message',res);w.on('error',rej);})));
      const wall=performance.now()-t;let rows=[];
      if(kind==='ts')rows=engine(dir).store.readBoard(sid);
      else{let b=new Mailbox(join(dir,'mail.sqlite')),after=0;while(true){let r=b.inbox('gemi',{after,limit:50});if(!r.messages.length)break;rows.push(...r.messages);after=r.next_cursor;}b.close();}
      const errors=results.filter(r=>r.error).map(r=>r.error);
      const all=results.flatMap(r=>r.v||[]);out[kind][concurrency]={wall_ms:wall,rows:rows.length,unique_sequences:new Set(rows.map(r=>r.seq)).size,unique_payloads:new Set(rows.map(r=>r.text||r.body)).size,errors,...summary(all)};
    }finally{rmSync(dir,{recursive:true,force:true});}
  }
}
const dir=mkdtempSync(join(tmpdir(),'swarm-auth-'));
try{
const e=engine(dir),sid=e.createSwarm({title:'Auth check'}).swarm_id;
e.dispatchSwarm(sid,'coordinator',{action:'add',name:'worker',brief:'Synthetic'});
let first=e.dispatchPostMessage(sid,'coordinator',{text:'Original',request_id:'same'});
let changed=e.dispatchPostMessage(sid,'worker',{text:'Changed',request_id:'same'});
let server=new SwarmHttpServer({engine:e,webDir:resolve('ts/web'),host:'127.0.0.1',port:0});let {url}=await server.start();
try{let r=await fetch(url+'/api/actions/post',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({swarm_id:sid,agent:'coordinator',text:'Synthetic unauthenticated request'})});out.ts.boundary={unauthenticated_write_status:r.status,cross_sender_duplicate:changed.duplicate===true,same_sequence:first.seq===changed.seq};}finally{await server.stop();}
}finally{rmSync(dir,{recursive:true,force:true});}
console.log(JSON.stringify(out,null,2));
}
