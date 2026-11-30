import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {spawn} from 'node:child_process';
import {setTimeout as delay} from 'node:timers/promises';
import {Store} from './operational-runtime.mjs';
import {ToolGateway,verifyAudit,listTools} from './tool-gateway.mjs';
const read=async f=>JSON.parse(await fs.readFile(f,'utf8'));
const save=async(f,p)=>{await fs.mkdir(path.dirname(f),{recursive:true});await fs.writeFile(f,JSON.stringify(p)+'\n');};
const sha=async f=>crypto.createHash('sha256').update(await fs.readFile(f)).digest('hex');
const [mode,arg,dir='tool-proof']=process.argv.slice(2),fixtures=await read('tool-fixtures.json');
const base=await read('memory/expanded-state-v2.json');
const run=process.env.GITHUB_RUN_ID??'local',commit=process.env.GITHUB_SHA??'local';
async function init(f){const s=new Store(f);s.restore(base);s.close();}
async function apiTests(dir){
 const db=path.join(dir,'api.db');await init(db);
 const token=crypto.randomBytes(24).toString('hex'),port=18768;
 async function withServer(enabled,fn){
  const child=spawn(process.execPath,['runtime-cli.mjs','serve',db,String(port)],{env:{...process.env,NEURALMESH_TOKEN:token,NEURALMESH_ENABLE_TOOLS:enabled?'1':'0'},stdio:['ignore','ignore','inherit']});
  const call=(method,url,body,auth=true)=>fetch('http://127.0.0.1:'+port+url,{method,headers:{...(auth?{authorization:'Bearer '+token}:{}),'content-type':'application/json'},...(body===undefined?{}:{body:JSON.stringify(body)})});
  try{let ready=false;for(let i=0;i<100;i++){try{if((await call('GET','/health')).ok){ready=true;break;}}catch{}await delay(100);}assert(ready);await fn(call);}
  finally{child.kill('SIGTERM');await new Promise(resolve=>child.once('exit',resolve));}
 }
 const q={id:'api-add',tool:'mcp.add',args:{a:8,b:9}};
 await withServer(false,async call=>{assert.equal((await call('GET','/tools')).status,404);assert.equal((await call('POST','/tools',q)).status,404);});
 await withServer(true,async call=>{
  assert.equal((await call('GET','/tools',undefined,false)).status,401);assert.equal((await call('POST','/tools',q,false)).status,401);
  assert.deepEqual((await (await call('GET','/tools')).json()).tools,listTools());
  const r=await call('POST','/tools',q);assert.equal(r.status,200);const w=await r.json();assert.deepEqual(w.payload.result,{sum:17});
  assert.deepEqual(await (await call('POST','/tools',q)).json(),w);
  assert.equal((await call('POST','/tools',{...q,args:{a:1,b:2}})).status,409);
  const denied=await call('POST','/tools',{id:'api-denied',tool:'shell.execute',args:{command:'echo no'}});assert.equal(denied.status,403);
  assert.equal((await call('POST','/tools',{id:'bad id',tool:'mcp.add',args:{a:1,b:2}})).status,400);
  assert.equal((await (await call('GET','/health')).json()).records,112);
 });
 const g=new ToolGateway({runtimeDb:db,auditDb:db+'.tools.sqlite',enabled:true,cap:2});
 try{const audit=g.entries();assert.equal(audit.length,2);verifyAudit(audit);assert.equal(audit[0].payload.result.sum,17);assert.equal(audit[1].payload.status,'denied');await assert.rejects(()=>g.call({id:'cap-test',tool:'mcp.add',args:{a:1,b:2}}),/call_cap/);
 const bad=structuredClone(audit);bad[0].payload.result.sum=99;assert.throws(()=>verifyAudit(bad));}finally{g.close();}
 const s=new Store(db);assert.deepEqual(s.read(),base);s.close();
 return {disabled:true,auth:true,discovery:true,api_call:true,idempotent:true,conflict:true,denied:true,malformed:true,cap:true,tamper:true,source_unchanged:true};
}
if(mode==='worker'){
 await fs.mkdir(dir,{recursive:true});const i=Number(arg);assert(Number.isInteger(i)&&i>=0&&i<10);
 const db=path.join(dir,'runtime.db'),audit=path.join(dir,'audit.db');await init(db);const before=await sha(db);
 const g=new ToolGateway({runtimeDb:db,auditDb:audit,enabled:true});let receipts;
 try{const a=fixtures.slice(i*2,i*2+2);for(const q of a)await g.call(q);receipts=g.entries();assert.equal(receipts.length,2);verifyAudit(receipts);
 assert.deepEqual(await g.call(a[0]),receipts[0]);await assert.rejects(()=>g.call({...a[0],tool:'changed'}),/conflicting_id/);
 }finally{g.close();}
 assert.equal(await sha(db),before);await save(path.join('tool-out','worker-'+i+'.json'),{worker:i,run,commit,source_unchanged:true,receipts});
 console.log(JSON.stringify({worker:i,results:receipts.map(r=>({id:r.payload.request.id,status:r.payload.status,error:r.payload.error,result:r.payload.result,source:r.payload.source}))}));
}else if(mode==='evaluate'){
 await fs.mkdir(dir,{recursive:true});const truth=await read('tool-truth.json'),results=[],all=[];
 for(let i=0;i<10;i++){const w=await read(path.join(arg,'worker-'+i+'.json'));assert.equal(w.worker,i);assert.equal(w.run,run);assert.equal(w.commit,commit);assert(w.source_unchanged);verifyAudit(w.receipts);assert.equal(w.receipts.length,2);all.push(w);
 for(let j=0;j<2;j++){const p=w.receipts[j].payload,q=fixtures[i*2+j],t=truth[q.id];assert.deepEqual(p.request,q);assert.equal(p.run,run);assert.equal(p.commit,commit);let correct=false;
 if(t.error)correct=p.status==='denied'&&p.error===t.error&&p.source===null;
 else if(p.status==='ok'){correct=Object.entries(t.expected).every(([k,v])=>p.result[k]===v);
  const transport={'github.repository':'https-get','research.article':'https-get','database.job':'sqlite-readonly','mcp.add':'mcp-stdio','compute.stats':'fixed-python-subprocess'}[q.tool];assert.equal(p.source.transport,transport);
  if(transport==='https-get'){assert.equal(p.source.status,200);assert(/^[a-f0-9]{64}$/.test(p.source.body_sha256));assert(p.source.bytes>0);}
  if(transport==='mcp-stdio'){assert.equal(p.source.protocol,'2025-06-18');assert.equal(p.source.tool,'add');}
 }
 results.push({id:q.id,tool:q.tool,status:p.status,correct,error:p.error,result:p.result});}}
 const api=await apiTests(dir);
 const passed=results.filter(r=>r.correct).length,ok=results.filter(r=>r.status==='ok'&&r.correct).length,denied=results.filter(r=>r.status==='denied'&&r.correct).length;
 const metrics={schema:'neuralmesh-tool-proof-v1',accepted:passed===20&&ok===12&&denied===8&&Object.values(api).every(Boolean),run,commit,workers:10,passed,ok,denied,api,results};
 await save(path.join(dir,'metrics.json'),metrics);await save(path.join(dir,'receipts.json'),all);console.log(JSON.stringify(metrics));
}else throw Error('unknown mode');
