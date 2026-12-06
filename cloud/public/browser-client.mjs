import {localAnswer} from './browser-policy.mjs';
import {rankWiki,validateWiki,formatWiki} from './wiki-ranking.mjs';
let wikiCache=null,warming=null;
let worker=null,serial=0,pending=new Map(),ready=false;
function stop(){
 worker?.terminate();worker=null;ready=false;wikiCache=null;warming=null;
 for(const x of pending.values()){clearTimeout(x.timer);x.reject(Error('Local worker stopped'));}
 pending.clear();
}
function call(kind,text=''){
 if(!worker){
  worker=new Worker('/browser-worker.mjs',{type:'module'});
  worker.onmessage=e=>{const x=pending.get(e.data.id);if(!x)return;pending.delete(e.data.id);clearTimeout(x.timer);e.data.ok?x.resolve(e.data):x.reject(Error(e.data.error));};
  worker.onerror=()=>stop();
 }
 return new Promise((resolve,reject)=>{
  const id=++serial,timer=setTimeout(()=>{stop();},kind==='warm'?90000:30000);
  pending.set(id,{resolve,reject,timer});worker.postMessage({id,kind,text});
 });
}
async function wiki(query){
 if(!ready||typeof query!=='string'||!query.trim()||query.length>1200)throw Error('Local wiki unavailable');
 const active=worker,start=performance.now();
 wikiCache??=(async()=>{
  const response=await fetch('/wiki-snapshot.json',{signal:AbortSignal.timeout(10000)});
  if(!response.ok)throw Error('Public wiki unavailable');
  const pages=validateWiki(await response.json()),vectors=[];
  for(const p of pages){
   if(!ready||worker!==active)throw Error('Local worker changed');
   vectors.push((await call('wiki-vector',p.title+' '+p.body)).vector);
  }
  if(worker!==active||!ready)throw Error('Local worker changed');
  return {pages,vectors};
 })();
 const pendingIndex=wikiCache;
 let index;
 try { index=await pendingIndex; } catch (error) {
  if(wikiCache===pendingIndex)wikiCache=null;
  throw error;
 }
 if(worker!==active||!ready)throw Error('Local worker changed');
 const vector=(await call('wiki-vector',query)).vector;
 if(worker!==active||!ready)throw Error('Local worker changed');
 const ranked=rankWiki(query,index.pages,vector,index.vectors);
 return {rows:ranked.map(({slug,score,locator,revision})=>({slug,score,locator,revision})),keyword:rankWiki(query,index.pages).map(p=>p.slug),output:ranked.length?formatWiki(ranked):'',ms:performance.now()-start};
}
window.meshLocal={
 wiki,
 localAnswer,
 get ready(){return ready;},
 warm(){
  if(ready)return call('warm');
  if(warming)return warming;
  const request=call('warm'),active=worker;
  warming=request.then(result=>{
   if(worker!==active)throw Error('Local worker changed');
   ready=true;return result;
  }).catch(error=>{
   if(worker===active)stop();
   throw error;
  });
  return warming;
 },
 route:text=>call('route',text),
 embed:text=>call('embedding',text),
 stop
};
