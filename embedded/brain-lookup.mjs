import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('../',import.meta.url));
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const validVector=v=>Array.isArray(v)&&v.length===384&&v.every(Number.isFinite);
function privateRead(db,request){return new Promise((resolve,reject)=>{
 const p=spawn('python',['-m','neural_mesh.second_brain.private_query',db],{cwd:root,stdio:['pipe','pipe','ignore'],env:{PATH:process.env.PATH,LANG:'C.UTF-8',PYTHONDONTWRITEBYTECODE:'1'}});
 let chunks=[],n=0;const timer=setTimeout(()=>{p.kill();reject(Error('Private lookup timeout'));},20000);
 p.on('error',()=>{clearTimeout(timer);reject(Error('Private lookup unavailable'));});
 p.stdout.on('data',b=>{n+=b.length;if(n>8000000){p.kill();return;}chunks.push(b);});
 p.on('close',code=>{clearTimeout(timer);try{if(code!==0||n>8000000)throw Error();resolve(JSON.parse(Buffer.concat(chunks).toString('utf8')));}catch{reject(Error('Private lookup failed'));}});
 p.stdin.on('error',()=>{});p.stdin.end(JSON.stringify(request));
});}
export async function rankRecords(records,query,embed,queryVector,{strict=false}={}){
 if(!Array.isArray(records)||records.length>512)throw Error('Invalid candidate set');
 let ranked;
 try{
  const q=queryVector===undefined?await embed(query):queryVector;if(!validVector(q))throw Error();
  ranked=[];for(const r of records){const v=r.vector??await embed(r.title+' '+r.body);if(!validVector(v))throw Error();const similarity=dot(q,v);if((!strict&&r.lexical)||similarity>=.55)ranked.push({...r,similarity,rank:similarity+(r.lexical?.15:0)});}
  ranked.sort((a,b)=>b.rank-a.rank||a.id.localeCompare(b.id));return {records:ranked.slice(0,3),method:'semantic-lexical'};
 }catch{return {records:strict?[]:records.filter(r=>r.lexical).slice(0,3),method:'lexical-fallback'};}
}
export async function lookup(db,query,embed,{purpose='general',projectName=null,strict=false}={}){
 if(!db||!query)return {status:'unavailable',records:[],method:'none'};
 let vector=null;
 try{const v=await embed(query);if(validVector(v))vector=v;}catch{}
 const data=await privateRead(db,{query,purpose,project_name:projectName,vector});
 const result=await rankRecords(data.records,query,embed,vector,{strict});
 return {...result,purpose,coverage:data.coverage,status:result.records.length?'matched':'no-match'};
}
export function formatBrain(result){
 if(result.status==='unavailable')return 'Second Brain storage is unavailable for this request. Check the authorized Drive connection.';
 if(!result.records.length)return 'No matching evidence was found in the current Second Brain snapshot. This does not establish that the knowledge does not exist.';
 const heading=result.purpose==='history'?'Second Brain conversation history':result.purpose==='wiki-history'?'Second Brain historical wiki revision':result.purpose==='wiki'?'Second Brain current wiki excerpts':'Second Brain source excerpts';
 return heading+'\n\n'+result.records.map((r,i)=>'['+(i+1)+'] '+r.title+' ('+[r.category,r.confidence].filter(Boolean).join(', ')+')\n'+r.body.slice(0,1000)+(r.body.length>1000?'…':'')+'\nSource: '+r.locator+(r.revision?'\nRevision: '+r.revision:'')+(r.reviewed?'\nReviewed: '+r.reviewed:'')).join('\n\n');
}
