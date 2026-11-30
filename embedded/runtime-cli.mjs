import http from 'node:http';
import crypto from 'node:crypto';
import {ToolGateway,listTools} from './tool-gateway.mjs';
import {Store,read,save,work} from './operational-runtime.mjs';
const [mode,db,...args]=process.argv.slice(2);
if(!mode||!db)throw Error('usage: runtime-cli.mjs MODE DB [arguments]');
const store=new Store(db);
const emit=x=>console.log(JSON.stringify(x));
if(mode==='serve'){
 const token=process.env.NEURALMESH_TOKEN;
 if(!token||token.length<24)throw Error('NEURALMESH_TOKEN must be at least 24 characters');
 const port=Number(args[0]??8765);if(!Number.isInteger(port)||port<1||port>65535)throw Error('invalid port');
 const equal=(a,b)=>{const x=Buffer.from(a),y=Buffer.from(b);return x.length===y.length&&crypto.timingSafeEqual(x,y);};
 const gateway=process.env.NEURALMESH_ENABLE_TOOLS==='1'?new ToolGateway({runtimeDb:db,auditDb:db+'.tools.sqlite',enabled:true}):null;
 const server=http.createServer(async(req,res)=>{
  const send=(status,data)=>{res.writeHead(status,{'content-type':'application/json','cache-control':'no-store'});res.end(JSON.stringify(data));};
  try{
   if(!equal(req.headers.authorization??'','Bearer '+token)){send(401,{error:'unauthorized'});return;}
   const u=new URL(req.url,'http://localhost');
   if(u.pathname==='/tools'&&gateway){
    if(req.method==='GET'){send(200,{tools:listTools()});return;}
    if(req.method!=='POST'){send(405,{error:'method not allowed'});return;}
    const chunks=[];let bytes=0;for await(const c of req){bytes+=c.length;if(bytes>16384){send(413,{error:'body too large'});return;}chunks.push(c);}
    let t;try{t=JSON.parse(Buffer.concat(chunks).toString('utf8'));}catch{send(400,{error:'invalid JSON'});return;}
    try{const receipt=await gateway.call(t);send(receipt.payload.status==='denied'?403:receipt.payload.status==='error'?502:200,receipt);}
    catch(e){send(e.code==='call_cap'?429:['conflicting_id','pending_id'].includes(e.code)?409:400,{error:['call_cap','conflicting_id','pending_id','invalid_request'].includes(e.code)?e.code:'tool request failed'});}
   }else if(req.method==='POST'&&u.pathname==='/tasks'){
    const chunks=[];let bytes=0;for await(const c of req){bytes+=c.length;if(bytes>1500000){send(413,{error:'body too large'});return;}chunks.push(c);}
    let t;try{t=JSON.parse(Buffer.concat(chunks).toString('utf8'));}catch{send(400,{error:'invalid JSON'});return;}
    send(202,store.submit(t));
   }else if(req.method==='GET'&&u.pathname==='/health'){const s=store.read();send(200,{status:'ok',records:s.memory.records.length,root:s.memory.root});}
   else if(req.method==='GET'&&/^\/tasks\/[A-Za-z0-9_-]+$/.test(u.pathname)){
    const s=store.read(),j=s.jobs.find(x=>x.task.id===u.pathname.slice(7));if(!j){send(404,{error:'not found'});return;}
    const rec=j.status==='completed'?s.memory.records.find(r=>r.content.id==='runtime:'+j.task.id):null;
    send(200,{id:j.task.id,status:j.status,deliveries:j.deliveries,result:rec?.content.receipt.payload.outputs??null});
   }else send(404,{error:'not found'});
  }catch(e){send(e.status??500,{error:e.status?e.message:'runtime error'});}
 });
 server.requestTimeout=30000;server.headersTimeout=10000;server.listen(port,'127.0.0.1',()=>emit({listening:port,host:'127.0.0.1'}));
 for(const sig of ['SIGTERM','SIGINT'])process.on(sig,()=>server.close(()=>{gateway?.close();store.close();process.exit(0);}));
}else try{
 switch(mode){
 case 'init':store.init(await read(args[0]??'memory/snapshot-v3.json'));emit({initialized:true});break;
 case 'restore':store.restore(await read(args[0]));emit({restored:true,records:store.read().memory.records.length});break;
 case 'submit':emit(store.submit(await read(args[0])));break;
 case 'claim':{const t=store.claim();if(t)await save(args[0],t);emit({claimed:Boolean(t)});break;}
 case 'finish':emit(store.finish(await read(args[0]),await read(args[1])));break;
 case 'reject':emit({status:store.reject(await read(args[0]))});break;
 case 'work':{const t=await read(args[0]);await save(args[1],await work(t));emit({completed:t.payload.task.id});break;}
 case 'run-one':{
  const t=store.claim();if(!t){emit({claimed:false});break;}
  let receipt;try{receipt=await work(t);}catch(e){store.reject(t);throw e;}
  emit(store.finish(t,receipt));break;
 }
 case 'export':{const s=store.read();if(s.jobs.some(j=>j.status==='leased'))throw Error('cannot export while leased');await save(args[0],s);emit({records:s.memory.records.length,root:s.memory.root});break;}
 case 'status':{const s=store.read();emit({records:s.memory.records.length,root:s.memory.root,jobs:s.jobs.map(j=>({id:j.task.id,status:j.status,deliveries:j.deliveries}))});break;}
 default:throw Error('unknown command');
 }
}finally{store.close();}
