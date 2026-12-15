// Separate versioned project endpoint; never exposes owner authentication.
import {handleMesh} from './mesh.mjs';
import {key,validate} from '../lib/protocol.mjs';
import {version,projectConfig,authorizeProject,scopedId,requestId,projectTask,projectModes} from '../lib/project-policy.mjs';
const send=(res,code,data)=>res.status(code).json({version,...data});
export default async function connect(req,res){
 res.setHeader('Cache-Control','no-store');res.setHeader('X-Content-Type-Options','nosniff');
 let cfg;
 try{cfg=projectConfig(process.env.NEURALMESH_PROJECT_KEYS);}catch{return send(res,503,{error:'Project access is not configured'});}
 if(!cfg?.size)return send(res,503,{error:'Project access is not configured'});
 const project=req.headers['x-neuralmesh-project'];
 if(!authorizeProject(cfg,project,req.headers.authorization))return send(res,401,{error:'Access denied'});
 let k;try{k=key(process.env.NEURALMESH_BRIDGE_KEY);}catch{return send(res,503,{error:'Bridge unavailable'});}
 if(req.method!=='GET'&&req.method!=='POST'){res.setHeader('Allow','GET, POST');return send(res,405,{error:'Method not allowed'});}
 let internal,externalId=null;
 try{
  if(req.method==='POST'){
   const body=typeof req.body==='string'?JSON.parse(req.body):req.body;
   if(JSON.stringify(body??null).length>9000)throw Error('Request too large');
   const task=projectTask(project,body);externalId=body.id.toLowerCase();
   const id=scopedId(project,externalId,k);
   validate({...task,id});
   internal={method:'POST',headers:{},body:{...task,clientRequestId:id}};
  }else{
   const query=req.query??{};
   if(query.version!=='1'||Object.keys(query).some(x=>!['version','health','id','runId','activity'].includes(x)))throw Error('Invalid query');
   if(query.health==='1'){
    if(Object.keys(query).some(x=>!['version','health'].includes(x)))throw Error('Invalid health query');
    internal={method:'GET',headers:{},query:{health:'1'}};
   }else{
    if(query.health!==undefined||!requestId(query.id)||query.runId!==undefined&&!/^\d{1,16}$/.test(query.runId)||query.runId!==undefined&&typeof query.runId!=='string'||query.activity!==undefined&&query.activity!=='1')throw Error('Invalid poll');
    externalId=query.id.toLowerCase();
    internal={method:'GET',headers:{},query:{id:scopedId(project,externalId,k),...(query.runId?{runId:query.runId}:{}),...(query.activity?{activity:'1'}:{}),skipPreview:'1'}};
   }
  }
 }catch{return send(res,400,{error:'Invalid project request or unsupported permission'});}
 const bridge={code:500,data:null,setHeader(){},status(n){this.code=n;return this;},json(x){this.data=x;return this;}};
 try{await handleMesh(internal,bridge,project);}catch{return send(res,503,{error:'Bridge unavailable'});}
 const x=bridge.data??{};
 if(bridge.code>=400)return send(res,bridge.code,{error:x.error??'Bridge unavailable'});
 if(externalId===null)return send(res,200,{status:x.status,project,modes:projectModes,capabilities:['submit','poll','activity'],memory:'disabled',workflow:x.workflow,ref:x.ref,commit:x.commit});
 const answer=x.answer,successful=x.status==='completed'&&x.conclusion==='success';
 // Only final, accepted results are usable by project clients; never expose previews or private journal/trace fields.
 const good=successful&&answer&&!answer.error&&Array.isArray(answer.quality)&&!answer.quality.length&&answer.output!==undefined;
 const e=answer?.execution;
 const execution=e?Object.fromEntries(['planned','assigned','accepted','retried','recovered','jobs','manifestSha','policy'].filter(k=>e[k]!==undefined).map(k=>[k,e[k]])):undefined;
 return send(res,bridge.code,{id:externalId,status:x.status,runId:x.runId,conclusion:x.conclusion,activity:x.activity,
  ...(good?{answer:{output:answer.output,role:answer.role,origin:answer.origin,qualification:answer.qualification,quality:answer.quality,inferenceMs:answer.inferenceMs,execution}}:
   x.status==='completed'?{error:successful?'Result unavailable or rejected':'Runner did not complete successfully'}:{} )});
}
