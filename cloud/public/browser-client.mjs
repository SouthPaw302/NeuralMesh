import {localAnswer} from './browser-policy.mjs';
let worker=null,serial=0,pending=new Map(),ready=false;
function stop(){
 worker?.terminate();worker=null;ready=false;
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
window.meshLocal={
 localAnswer,
 get ready(){return ready;},
 async warm(){try{const r=await call('warm');ready=true;return r;}catch(e){stop();throw e;}},
 route:text=>call('route',text),
 embed:text=>call('embedding',text),
 stop
};
