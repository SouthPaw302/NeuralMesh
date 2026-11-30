import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import crypto from 'node:crypto';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {spawn,execFile} from 'node:child_process';
import {promisify} from 'node:util';
import readline from 'node:readline';
const exec=promisify(execFile),hash=x=>crypto.createHash('sha256').update(JSON.stringify(x)).digest('hex'),zero='0'.repeat(64);
const run=process.env.GITHUB_RUN_ID??'local',commit=process.env.GITHUB_SHA??'local';
const bounded=x=>Number.isSafeInteger(x)&&Math.abs(x)<=1000000000;
const validId=x=>typeof x==='string'&&/^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/.test(x);
const keys=(a,k)=>a&&typeof a==='object'&&!Array.isArray(a)&&Object.keys(a).sort().join(',')===[...k].sort().join(',');
const tools=Object.freeze({
 'github.repository':{description:'Read public NeuralMesh repository metadata',keys:[],valid:()=>true},
 'research.article':{description:'Read Crossref metadata for an approved publication',keys:['article'],valid:a=>a.article==='deep-learning'},
 'database.job':{description:'Read task status by exact ID from the local runtime database',keys:['id'],valid:a=>validId(a.id)},
 'mcp.add':{description:'Call bundled MCP integer addition tool',keys:['a','b'],valid:a=>bounded(a.a)&&bounded(a.b)},
 'compute.stats':{description:'Run fixed numeric statistics in an isolated-mode Python process',keys:['values'],valid:a=>Array.isArray(a.values)&&a.values.length>=1&&a.values.length<=128&&a.values.every(bounded)}
});
export function listTools(){return Object.entries(tools).map(([name,t])=>({name,description:t.description,arguments:t.keys}));}
const error=code=>Object.assign(new Error(code),{code});
function request(q){if(!keys(q,['id','tool','args'])||!validId(q.id)||typeof q.tool!=='string'||q.tool.length>80||!q.args||typeof q.args!=='object'||Array.isArray(q.args)||JSON.stringify(q).length>16384)throw error('invalid_request');return structuredClone(q);}
async function publicGet(url){
 const token=url==='https://api.github.com/repos/SouthPaw302/NeuralMesh'?process.env.NEURALMESH_GITHUB_READ_TOKEN:null;
 const r=await fetch(url,{method:'GET',redirect:'error',signal:AbortSignal.timeout(15000),headers:{accept:'application/json','user-agent':'NeuralMesh-Stage18/1.0',...(token?{authorization:'Bearer '+token}:{})}});
 if(!r.ok)throw error('external_unavailable');
 const reader=r.body.getReader(),chunks=[];let bytes=0;
 try{for(;;){const {done,value}=await reader.read();if(done)break;bytes+=value.byteLength;if(bytes>262144)throw error('response_limit');chunks.push(Buffer.from(value));}}
 finally{await reader.cancel().catch(()=>{});}
 const raw=Buffer.concat(chunks);return {data:JSON.parse(raw.toString('utf8')),source:{transport:'https-get',url,status:r.status,bytes,body_sha256:crypto.createHash('sha256').update(raw).digest('hex')}};
}
async function mcpAdd(args){
 const server=fileURLToPath(new URL('./bundled-mcp-server.mjs',import.meta.url));
 const child=spawn(process.execPath,[server],{stdio:['pipe','pipe','ignore'],env:{PATH:process.env.PATH??''}});
 const rl=readline.createInterface({input:child.stdout,crlfDelay:Infinity});
 const pending=new Map();let next=0;
 const fail=()=>{for(const p of pending.values())p.reject(error('mcp_unavailable'));pending.clear();};
 child.on('error',fail);child.on('exit',fail);child.stdin.on('error',fail);
 rl.on('line',line=>{try{if(line.length>8192)throw Error();const r=JSON.parse(line),p=pending.get(r.id);if(!p)return;pending.delete(r.id);if(r.jsonrpc!=='2.0'||r.error)p.reject(error('mcp_protocol'));else p.resolve(r.result);}catch{fail();child.kill();}});
 const send=(method,params)=>new Promise((resolve,reject)=>{const id=++next;pending.set(id,{resolve,reject});child.stdin.write(JSON.stringify({jsonrpc:'2.0',id,method,params})+'\n');});
 const timer=setTimeout(()=>{fail();child.kill();},5000);
 try{
  const init=await send('initialize',{protocolVersion:'2025-06-18',capabilities:{},clientInfo:{name:'neuralmesh',version:'1.0.0'}});
  assert.equal(init.protocolVersion,'2025-06-18');assert(init.capabilities.tools);
  child.stdin.write(JSON.stringify({jsonrpc:'2.0',method:'notifications/initialized'})+'\n');
  const catalog=await send('tools/list',{});assert.deepEqual(catalog.tools.map(x=>x.name),['add']);
  const r=await send('tools/call',{name:'add',arguments:args});assert.equal(r.isError,false);assert.equal(r.content.length,1);assert.equal(r.content[0].type,'text');
  const result=JSON.parse(r.content[0].text);assert.deepEqual(result,{sum:args.a+args.b});
  return {result,source:{transport:'mcp-stdio',protocol:init.protocolVersion,server:init.serverInfo,tool:'add',catalog_sha:hash(catalog),result_sha:hash(r)}};
 }finally{clearTimeout(timer);rl.close();child.stdin.end();child.kill();}
}
const fixedPython='import sys,json\na=json.load(sys.stdin)\nprint(json.dumps(dict(count=len(a),sum=sum(a),mean=sum(a)/len(a),min=min(a),max=max(a))))';
async function stats(values){
 return new Promise((resolve,reject)=>{
  const child=spawn('python3',['-I','-S','-c',fixedPython],{env:{PATH:process.env.PATH??'/usr/bin:/bin'},stdio:['pipe','pipe','ignore']});let out='',done=false;
  const finish=(e,r)=>{if(done)return;done=true;clearTimeout(timer);e?reject(e):resolve(r);};
  const timer=setTimeout(()=>{child.kill();finish(error('compute_timeout'));},5000);
  child.on('error',()=>finish(error('compute_unavailable')));child.stdin.on('error',()=>finish(error('compute_unavailable')));
  child.stdout.on('data',c=>{out+=c;if(out.length>4096){child.kill();finish(error('response_limit'));}});
  child.on('close',code=>{if(code!==0)return finish(error('compute_failed'));try{finish(null,{result:JSON.parse(out),source:{transport:'fixed-python-subprocess',isolatedMode:true,program_sha:hash(fixedPython)}});}catch{finish(error('compute_failed'));}});
  child.stdin.end(JSON.stringify(values));
 });
}
async function execute(q,dbFile){
 const a=q.args;
 if(q.tool==='github.repository'){
  const {data,source}=await publicGet('https://api.github.com/repos/SouthPaw302/NeuralMesh');
  assert.equal(data.full_name,'SouthPaw302/NeuralMesh');return {result:{full_name:data.full_name,html_url:data.html_url,default_branch:data.default_branch},source};
 }
 if(q.tool==='research.article'){
  const {data,source}=await publicGet('https://api.crossref.org/works/10.1038/nature14539'),m=data.message;
  assert.equal(m.DOI.toLowerCase(),'10.1038/nature14539');return {result:{doi:m.DOI.toLowerCase(),title:m.title[0],publisher:m.publisher},source};
 }
 if(q.tool==='database.job'){
  const db=new DatabaseSync(dbFile,{readOnly:true});try{
   const j=db.prepare("SELECT json_extract(value,'$.task.id') AS id, json_extract(value,'$.status') AS status, json_extract(value,'$.deliveries') AS deliveries FROM state,json_each(state.doc,'$.jobs') WHERE json_extract(value,'$.task.id')=? LIMIT 1").get(a.id);
   return {result:j?{found:true,...j}:{found:false},source:{transport:'sqlite-readonly',query:'job-by-id-v1'}};
  }finally{db.close();}
 }
 if(q.tool==='mcp.add')return mcpAdd(a);
 if(q.tool==='compute.stats')return stats(a.values);
 throw error('unknown_tool');
}
export function verifyAudit(entries){let prev=zero;const ids=new Set();for(const w of entries){assert.equal(w.sha256,hash(w.payload));const p=w.payload;assert.equal(p.previous,prev);assert.equal(p.request_sha,hash(p.request));assert(!ids.has(p.request.id));ids.add(p.request.id);assert(['ok','denied','error'].includes(p.status));if(p.status==='ok'){assert(p.result&&p.source&&p.error===null);}else assert(p.result===null&&p.source===null&&typeof p.error==='string');prev=w.sha256;}return prev;}
export class ToolGateway{
 constructor({runtimeDb,auditDb,enabled=false,cap=20}){assert(typeof runtimeDb==='string'&&typeof auditDb==='string'&&path.resolve(runtimeDb)!==path.resolve(auditDb));assert(Number.isInteger(cap)&&cap>=1&&cap<=20);this.runtimeDb=runtimeDb;this.enabled=enabled;this.cap=cap;this.db=new DatabaseSync(auditDb);this.db.exec('PRAGMA busy_timeout=5000; CREATE TABLE IF NOT EXISTS requests(id TEXT PRIMARY KEY, digest TEXT NOT NULL, receipt TEXT); CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY, receipt TEXT NOT NULL);');}
 tx(fn){this.db.exec('BEGIN IMMEDIATE');try{const r=fn();this.db.exec('COMMIT');return r;}catch(e){this.db.exec('ROLLBACK');throw e;}}
 entries(){return this.db.prepare('SELECT receipt FROM audit ORDER BY seq').all().map(x=>JSON.parse(x.receipt));}
 async call(raw){
  if(!this.enabled)throw error('tools_disabled');const q=request(raw),digest=hash(q);
  const duplicate=this.tx(()=>{const old=this.db.prepare('SELECT digest,receipt FROM requests WHERE id=?').get(q.id);if(old){if(old.digest!==digest)throw error('conflicting_id');if(!old.receipt)throw error('pending_id');const r=JSON.parse(old.receipt),entries=this.entries();verifyAudit(entries);assert.deepEqual(entries.find(x=>x.payload.request.id===q.id),r);return r;}
   if(this.db.prepare('SELECT count(*) n FROM requests').get().n>=this.cap)throw error('call_cap');this.db.prepare('INSERT INTO requests(id,digest) VALUES (?,?)').run(q.id,digest);return null;});
  if(duplicate)return duplicate;
  let status='ok',result=null,source=null,err=null;
  const spec=Object.hasOwn(tools,q.tool)?tools[q.tool]:null;
  if(!spec){status='denied';err='unknown_tool';}
  else if(!keys(q.args,spec.keys)||!spec.valid(q.args)){status='denied';err='invalid_arguments';}
  else try{({result,source}=await execute(q,this.runtimeDb));}catch(e){status='error';err=['external_unavailable','response_limit','mcp_unavailable','mcp_protocol','compute_timeout','compute_unavailable','compute_failed'].includes(e.code)?e.code:'tool_failed';}
  return this.tx(()=>{const previous=verifyAudit(this.entries()),payload={schema:'neuralmesh-tool-receipt-v1',run,commit,request:q,request_sha:digest,status,result,source,error:err,previous},w={payload,sha256:hash(payload)};
   this.db.prepare('INSERT INTO audit(receipt) VALUES (?)').run(JSON.stringify(w));this.db.prepare('UPDATE requests SET receipt=? WHERE id=?').run(JSON.stringify(w),q.id);return w;});
 }
 close(){this.db.close();}
}
