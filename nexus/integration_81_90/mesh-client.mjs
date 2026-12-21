// Nexus-side client for NeuralMesh's existing stateless authenticated Project Connect.
import {randomUUID} from 'node:crypto';
export class NeuralMeshProject{
 constructor({origin,project,token}){
  const u=new URL(origin);
  if(u.protocol!=='https:'||u.username||u.password||u.pathname!=='/'||u.search||u.hash||!/^[a-z][a-z0-9-]{1,47}$/.test(project)||!/^[A-Za-z0-9_-]{32,256}$/.test(token))throw Error('Invalid project connector');
  this.url=new URL('/api/connect',u);this.project=project;this.token=token;
 }
 async request(query,body){
  const url=new URL(this.url);for(const [k,v] of Object.entries(query))url.searchParams.set(k,v);
  const res=await fetch(url,{redirect:'error',signal:AbortSignal.timeout(10000),method:body?'POST':'GET',headers:{'x-neuralmesh-project':this.project,authorization:'Bearer '+this.token,'content-type':'application/json'},...(body?{body:JSON.stringify(body)}:{})});
  if(!res.ok)throw Error('NeuralMesh project connection rejected');
  const chunks=[];let size=0;const reader=res.body.getReader();
  try{while(true){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>128000)throw Error('Response too large');chunks.push(Buffer.from(value));}}finally{await reader.cancel().catch(()=>{})}
  const x=JSON.parse(Buffer.concat(chunks).toString('utf8'));if(x.version!==1)throw Error('Protocol mismatch');return x;
 }
 health(){return this.request({version:'1',health:'1'})}
 submit({message,mode='auto',context='',history=[],id=randomUUID()}){
  return this.request({}, {version:1,id,message,mode,context,history});
 }
 poll(id,runId){return this.request({version:'1',id,...(runId?{runId:String(runId)}:{})})}
}
