import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
const root=fileURLToPath(new URL('../',import.meta.url));
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
function privateRead(db,query){return new Promise((resolve,reject)=>{
 const p=spawn('python',['-m','neural_mesh.second_brain.private_query',db],{cwd:root,stdio:['pipe','pipe','ignore'],env:{PATH:process.env.PATH,LANG:'C.UTF-8',PYTHONDONTWRITEBYTECODE:'1'}});
 let chunks=[],n=0;const timer=setTimeout(()=>{p.kill();reject(Error('Private lookup timeout'));},20000);
 p.on('error',()=>{clearTimeout(timer);reject(Error('Private lookup unavailable'));});
 p.stdout.on('data',b=>{n+=b.length;if(n>8000000){p.kill();return;}chunks.push(b);});
 p.on('close',code=>{clearTimeout(timer);try{if(code!==0||n>8000000)throw Error();resolve(JSON.parse(Buffer.concat(chunks).toString('utf8')));}catch{reject(Error('Private lookup failed'));}});
 p.stdin.on('error',()=>{});p.stdin.end(JSON.stringify(query));
});}
export async function rankRecords(records,query,embed,options={}){
 if(!Array.isArray(records)||records.length>512)throw Error('Invalid candidate set');
 let ranked;
 if(options.bounded){let missing=0;records=records.filter(r=>r.vector||(r.lexical&&missing++<4));}
 try{
  const q=await embed(query);if(q.length!==384||q.some(v=>!Number.isFinite(v)))throw Error();
  ranked=[];for(const r of records){const v=r.vector??await embed(r.title+' '+r.body);if(v.length!==384||v.some(n=>!Number.isFinite(n)))throw Error();const similarity=dot(q,v);if(r.lexical||similarity>=.55)ranked.push({...r,similarity,rank:similarity+(r.lexical?.15:0)});}
  ranked.sort((a,b)=>b.rank-a.rank||a.id.localeCompare(b.id));return {records:ranked.slice(0,3),method:'semantic-lexical'};
 }catch{return {records:records.filter(r=>r.lexical).slice(0,3),method:'lexical-fallback'};}
}
export async function lookup(db,query,embed,options={}){
 if(!db||!query)return {status:'unavailable',records:[],method:'none'};
 const data=await privateRead(db,query);
 const result=await rankRecords(data.records,query,embed,options);
 return {...result,coverage:data.coverage,status:result.records.length?'matched':'no-match'};
}
export function formatBrain(result){
 if(result.status==='unavailable')return 'Second Brain storage is unavailable for this request. Check the authorized Drive connection.';
 if(!result.records.length)return 'No matching evidence was found in the current Second Brain snapshot. This does not establish that the knowledge does not exist.';
 return 'Second Brain — retrieved evidence (not newly verified):\n\n'+result.records.map((r,i)=>'['+(i+1)+'] '+r.title+' ('+r.confidence+')\n'+r.body.slice(0,1000)+(r.body.length>1000?'…':'')+'\nSource: '+r.locator+(r.revision?'\nRevision: '+r.revision:'')).join('\n\n');
}
