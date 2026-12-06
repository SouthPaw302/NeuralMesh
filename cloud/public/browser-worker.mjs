import {pipeline,env} from '/vendor/transformers/transformers.min.js';
import {rankLocal} from './browser-policy.mjs';
env.allowRemoteModels=false;env.allowLocalModels=true;env.localModelPath='/local-models/';env.useBrowserCache=true;
env.backends.onnx.wasm.wasmPaths='/vendor/transformers/';
env.backends.onnx.wasm.numThreads=1;env.backends.onnx.wasm.proxy=false;
let pipe,route,loading;
async function load(){
 if(!loading)loading=(async()=>{
  const r=await fetch('/local-models/routing.json');if(!r.ok)throw Error('Local route state missing');route=await r.json();
  pipe=await pipeline('feature-extraction',route.model,{device:'wasm',dtype:'q8',local_files_only:true});
 })();
 return loading;
}
self.onmessage=async e=>{
 const {id,kind,text}=e.data??{};
 try{
  const start=performance.now(),reused=Boolean(pipe);await load();
  if(kind==='warm'){self.postMessage({id,ok:true,kind,reused,ms:performance.now()-start,model:route.model,revision:route.revision,checkpoint:route.checkpoint});return;}
  if(!['embedding','route','wiki-vector'].includes(kind)||typeof text!=='string'||!text.trim()||text.length>2000)throw Error('Invalid browser task');
  const v=(await pipe([text],{pooling:'mean',normalize:true})).tolist()[0];
  if(kind==='wiki-vector'){self.postMessage({id,ok:true,kind,vector:v});return;}
  const rank=rankLocal(v,route.centroids);
  self.postMessage({id,ok:true,kind,ms:performance.now()-start,model:route.model,revision:route.revision,checkpoint:route.checkpoint,rank:rank.slice(0,3),...(kind==='embedding'?{vector:v}:{})});
 }catch{self.postMessage({id,ok:false,kind,error:'Local semantic runtime unavailable'});}
};
