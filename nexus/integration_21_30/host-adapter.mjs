// Trusted NeuralMesh host passes an already authenticated, signed scoped request.
// No browser cookies, API credentials, or user-controlled paths accepted.
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
const script=fileURLToPath(new URL('./orchestrator.py',import.meta.url));
export function invokeNexus(envelope,env=process.env){
 if(env.NEXUS_ORCHESTRATION_ENABLED!=='1')return Promise.resolve(null);
 if(!env.NEXUS_STATE_ROOT||!env.NEXUS_POLICY_PATH)return Promise.reject(Error('Nexus host config absent'));
 const input=JSON.stringify(envelope);
 if(Buffer.byteLength(input)>128000)return Promise.reject(Error('request too big'));
 return new Promise((resolve,reject)=>{
  const p=spawn(env.NEXUS_PYTHON||'python3',[script,'--root',env.NEXUS_STATE_ROOT,'--policy',env.NEXUS_POLICY_PATH],{shell:false,env,stdio:['pipe','pipe','pipe']});
  let output='';const timer=setTimeout(()=>{p.kill();reject(Error('Nexus timeout; reconcile nonce before retry'))},45000);
  p.on('error',e=>{clearTimeout(timer);reject(e)});
  p.stdout.on('data',x=>{output+=x;if(output.length>128000)p.kill()});
  p.stderr.resume();p.stdin.on('error',()=>{});
  p.on('close',code=>{clearTimeout(timer);if(code!==0)return reject(Error('Nexus request rejected'));try{resolve(JSON.parse(output))}catch(e){reject(e)}});
  p.stdin.end(input);
 });
}
