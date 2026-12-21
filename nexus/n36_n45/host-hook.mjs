// Host-only, opt-in durable typed job interface. No new sandbox in NeuralMesh.
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
const worker=fileURLToPath(new URL('./lab.py',import.meta.url));
export function nexusJob(op,row,context,env=process.env){
 if(env.NEXUS_RUNTIME_ENABLED!=='1'||!env.NEXUS_STATE_ROOT||
    context?.authorized!==true||context?.recordExperience!==true||
    !['chat','specialist','swarm'].includes(context.role)||
    !['submit','status','work','memory'].includes(op))return Promise.resolve(null);
 return new Promise((resolve,reject)=>{
  const p=spawn(env.NEXUS_PYTHON||'python3',[worker,op,'--root',env.NEXUS_STATE_ROOT,'--project','neuralmesh'],{shell:false,stdio:['pipe','pipe','pipe']});
  let out=''; const timer=setTimeout(()=>{p.kill();reject(Error('Nexus timeout'))},40000);
  p.on('error',e=>{clearTimeout(timer);reject(e)});
  p.stdout.on('data',b=>{out+=b;if(out.length>8000000)p.kill()});
  p.stderr.resume();p.stdin.on('error',()=>{});
  p.on('close',code=>{clearTimeout(timer);if(code!==0)return reject(Error('Nexus job rejected'));try{resolve(JSON.parse(out))}catch(e){reject(e)}});
  p.stdin.end(op==='submit'?JSON.stringify(row):'');
 });
}
