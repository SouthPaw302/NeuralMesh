// Zero-dependency server-side Node.js client. Never put the token in browser code.
import {randomUUID} from 'node:crypto';
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
export class NeuralMeshClient{
 constructor({project,token,endpoint='https://neuralmesh-ten.vercel.app/api/connect'}){
  const u=new URL(endpoint);
  if(u.protocol!=='https:'||u.username||u.password||u.search||u.hash||!project||!token)throw Error('Invalid server client configuration');
  this.endpoint=u.href;this.project=project;this.token=token;
 }
 async request(query={},body){
  const u=new URL(this.endpoint);for(const [k,v] of Object.entries(query))u.searchParams.set(k,String(v));
  const r=await fetch(u,{method:body?'POST':'GET',headers:{Authorization:'Bearer '+this.token,'X-NeuralMesh-Project':this.project,'Content-Type':'application/json'},...(body?{body:JSON.stringify(body)}:{}),redirect:'error',signal:AbortSignal.timeout(30000)});
  if(!r.ok)throw Error('NeuralMesh HTTP '+r.status);
  const x=await r.json();if(x.version!==1)throw Error('Unsupported response version');return x;
 }
 health(){return this.request({version:1,health:1});}
 submit(message,{id=randomUUID(),mode='auto',context='',history=[]}={}){return this.request({}, {version:1,id,message,mode,context,history});}
 poll(id,{runId,activity=false}={}){return this.request({version:1,id,...(runId?{runId}:{}),...(activity?{activity:1}:{})});}
 async wait(id,{runId,timeoutMs=900000,intervalMs=15000}={}){
  const until=Date.now()+timeoutMs;
  while(Date.now()<until){const x=await this.poll(id,{runId});runId=x.runId??runId;if(x.status==='completed'){if(x.error||!x.answer)throw Error('NeuralMesh result rejected');return x;}await sleep(Math.max(5000,intervalMs));}
  throw Error('NeuralMesh polling timeout; resume using the same request ID');
 }
}
