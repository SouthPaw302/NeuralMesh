import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {seal,open} from '../cloud/lib/protocol.mjs';
const cases={
 cooperative:[['collective','Can a system composed of individually unintelligent components exhibit intelligence collectively? Explain with an example.'],['fresh-explain','Why does a metal spoon feel colder than a wooden spoon at the same temperature? Give an example.'],['explain','Explain what a neural network is in simple terms. Give one concrete example.']],
 definition:[['fresh-concept','What is the difference between a map and a satellite photograph? Explain briefly.'],['definition-fresh','What is an ecosystem?']],
 conversation:[
 ['explain','Explain what a neural network is in simple terms. Give one concrete example.'],
 ['collective','Can a system composed of individually unintelligent components exhibit intelligence collectively? Explain with an example.'],
 ['fresh-explain','Why does a metal spoon feel colder than a wooden spoon at the same temperature? Give an example.'],
 ['fresh-chat','Hello. Can you help me plan my day?'],
 ['fresh-concept','What is the difference between a map and a satellite photograph? Explain briefly.']],
 specialists:[
 ['arithmetic','Calculate 19 times 37. Give only the numerical result.'],
 ['logic','All ravens are birds. Some birds can swim. Does that mean some ravens must be able to swim?'],
 ['unknown','What happened at the Battle of Zorvandel in 1847?'],
 ['translate','Translate into English: El conocimiento sin experiencia es como un mapa sin territorio.'],
 ['code','Write a Python function that returns True if a positive integer is prime and False otherwise.'],
 ['word-math','A machine produces 7 components every 3 minutes. How many components will 4 machines produce in 2 hours?'],
 ['fresh-arithmetic','Calculate 87 plus 46.'],
 ['fresh-code','Write a Python function that returns the largest number in a nonempty list.']],
 memory:[
 ['memory-acquire','Remember this: Project Aster has three moons named Vela, Nox and Elara. Elara is the largest.'],
 ['memory-recall','What do you remember about Project Aster?'],
 ['brain-graph','Second Brain: graph'],
 ['brain-recall','Second Brain: durable storage restoration sentinel']]
};
const lane=process.argv[2],variant=process.argv[3],memory=[];
let errors=0;
for(const [name,message] of cases[lane]){
 const id=crypto.randomUUID(),k=crypto.randomBytes(32),q={id,mode:'auto',message,context:'',history:[],memory,issued:Date.now()};
 const env={...process.env,NEURALMESH_BRIDGE_KEY:k.toString('hex'),MESH_REQUEST_ID:id,MESH_ENVELOPE:seal(q,k,id,'request'),RUNTIME_FETCH_MODELS:'1'};
 const t=Date.now(),child=spawnSync(process.execPath,['cloud-chat.mjs'],{env,encoding:'utf8',timeout:360000,maxBuffer:4000000});
 if(child.status!==0){errors++;console.log('PROBE '+JSON.stringify({variant,case:name,workerFailed:true}));continue;}
 const a=open((await fs.readFile(process.env.RUNNER_TEMP+'/response.txt','utf8')).trim(),k,id,'response');await fs.unlink(process.env.RUNNER_TEMP+'/response.txt');
 if(a.id!==id||a.error)errors++;
 if(a.memoryWrite)memory.push(a.memoryWrite);
 const output=typeof a.output==='string'?a.output:a.output?.[0]?.translation_text??a.output?.[0]?.generated_text??JSON.stringify(a.output);
 if(lane==='cooperative'&&(!a.cognition?.accepted||a.cognition.parts?.length!==2||!a.cognition.parts.every(x=>x.accepted)||a.quality?.length||!a.operations?.some(x=>x.purpose==='cooperative-core')||!a.operations?.some(x=>x.purpose==='cooperative-example')))errors++;
 // These assertions evaluate factual coverage of synthetic cases, not mere completion.
 let factualGate=null;
 if(lane==='cooperative'){
  const s=output??'';
  if(name==='collective')factualGate=/\b(?:yes|can|emerg\w+)\b/i.test(s)&&/\b(?:ant[s]?|bee[s]?|neuron[s]?|flock|swarm|termite[s]?|colony|bird[s]?|school of fish)\b/i.test(s)&&! /\b(?:cannot conclude|no explicit information|let me know)\b/i.test(s);
  if(name==='fresh-explain')factualGate=/\b(?:conduct\w+|transfer\w+)\b/i.test(s)&&/\bheat\b/i.test(s)&&/\b(?:hand|skin|body|finger|touch)\b/i.test(s)&&! /\b(?:melting point|electrical resistance|friction)\b/i.test(s);
  if(name==='explain')factualGate=/\b(?:learn\w+|train\w+)\b/i.test(s)&&/\b(?:pattern[s]?|weight[s]?|data)\b/i.test(s)&&/\b(?:recogniz\w+|classif\w+|predict\w+|detect\w+)\b/i.test(s)&&/\b(?:digit[s]?|handwrit\w+|cat[s]?|dog[s]?|spam|email[s]?|photograph[s]?|image[s]?|voice|speech|weather|price[s]?|face[s]?)\b/i.test(s.split(/\n\n/).at(-1));
  if(factualGate!==true)errors++;
 }
 const p={variant,case:name,factualGate,cognition:a.cognition,role:a.role,route:a.route,plan:a.plan,quality:a.quality,qualification:a.qualification,models:a.trace,operations:a.operations,wallMs:Date.now()-t,modelError:!!a.error};
 if(name==='brain-graph')p.graph={nodes:a.brainGraph?.nodes?.length,edges:a.brainGraph?.edges?.length};
 else if(name==='brain-recall')p.sentinel=output?.includes('restoration sentinel');
 else p.output=output?.slice(0,1800);
 console.log('PROBE '+JSON.stringify(p));
}
if(errors)process.exitCode=1;
