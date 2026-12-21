import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
const script=fileURLToPath(new URL('./host_cli.py',import.meta.url));
// Trusted server only; caller must already be authenticated. No public endpoint.
export function invokeFederation(envelope,env=process.env){
 if(env.NEXUS_FEDERATION_ENABLED!=='1')return Promise.resolve(null);
 if(!env.NEXUS_FEDERATION_CONFIG)return Promise.reject(Error('Federation host config absent'));
 const input=JSON.stringify(envelope);
 if(Buffer.byteLength(input)>128000)return Promise.reject(Error('request too large'));
 return new Promise((resolve,reject)=>{
  const p=spawn(env.NEXUS_PYTHON||'python3',[script,'--config',env.NEXUS_FEDERATION_CONFIG],{shell:false,env,stdio:['pipe','pipe','pipe']});
  let output='';const timer=setTimeout(()=>{p.kill();reject(Error('Federation timeout; reconcile nonce'))},45000);
  p.on('error',e=>{clearTimeout(timer);reject(e)});
  p.stdout.on('data',x=>{output+=x;if(output.length>128000)p.kill()});p.stderr.resume();p.stdin.on('error',()=>{});
  p.on('close',code=>{clearTimeout(timer);if(code!==0)return reject(Error('Federation rejected'));try{resolve(JSON.parse(output))}catch(e){reject(e)}});
  p.stdin.end(input);
 });
}
