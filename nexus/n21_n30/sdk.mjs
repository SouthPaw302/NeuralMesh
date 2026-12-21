// Server-side Node SDK for chat, specialists and swarm. Host owns project identity.
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
const script=fileURLToPath(new URL('./federation.py',import.meta.url));
export class NexusClient {
 constructor({root,project,python='python3',sources=[]}) {
  this.root=root;this.project=project;this.python=python;this.sources=[...sources];
 }
 call(op,body,extra=[]){
  return new Promise((resolve,reject)=>{
   const p=spawn(this.python,[script,op,'--root',this.root,'--project',this.project,...this.sources.flatMap(s=>['--source',s]),...extra],{stdio:['pipe','pipe','pipe'],shell:false});
   let output='',errors='',timer=setTimeout(()=>{p.kill();reject(Error('Nexus timeout'))},40000);
   p.on('error',e=>{clearTimeout(timer);reject(e)});
   p.stdout.on('data',x=>{output+=x;if(output.length>8000000)p.kill()});
   p.stderr.on('data',x=>{errors=(errors+x).slice(-1000)});
   p.stdin.on('error',()=>{});
   p.on('close',code=>{clearTimeout(timer);if(code!==0)return reject(Error('Nexus rejected request'));try{resolve(JSON.parse(output))}catch(e){reject(e)}});
   p.stdin.end(body===undefined?'':JSON.stringify(body));
  });
 }
 execute(row,{role='chat',backend='local'}={}){return this.call('execute',row,['--role',role,'--backend',backend]);}
 export(){return this.call('export');}
 ingest(bundle,anchor){return this.call('ingest',bundle,['--anchor',anchor]);}
}
