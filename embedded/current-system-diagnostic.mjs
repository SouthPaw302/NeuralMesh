import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import {spawnSync} from 'node:child_process';
import {seal,open} from '../cloud/lib/protocol.mjs';
const lane=process.argv[2];
const cases={
 reasoning:[
 {id:'arithmetic',mode:'auto',message:'Calculate 19 times 37. Give only the numerical result.',expect:'703'},
 {id:'deduction',mode:'auto',message:'All ravens are birds. Some birds can swim. Does that mean some ravens must be able to swim?',expect:'No'},
 {id:'unknown',mode:'auto',message:'What happened at the Battle of Zorvandel in 1847?',expect:'cannot verify'}],
 language:[
 {id:'explain',mode:'auto',message:'Explain what a neural network is in simple terms. Give one concrete example.'},
 {id:'translate',mode:'auto',message:'Translate into English: El conocimiento sin experiencia es como un mapa sin territorio.'},
 {id:'code',mode:'auto',message:'Write a Python function that returns True if a positive integer is prime and False otherwise.'}],
 memory:[
 {id:'self-knowledge',mode:'knowledge',message:'Second Brain: NeuralMesh distributed reasoning',private:true},
 {id:'restore',mode:'knowledge',message:'Second Brain: durable storage restoration sentinel',private:true},
 {id:'graph',mode:'knowledge',message:'Second Brain: graph',private:true}]
};
for(const c of cases[lane]){
 const id=crypto.randomUUID(),k=crypto.randomBytes(32),q={id,mode:c.mode,message:c.message,context:'',history:[],issued:Date.now()};
 const env={...process.env,NEURALMESH_BRIDGE_KEY:k.toString('hex'),MESH_REQUEST_ID:id,MESH_ENVELOPE:seal(q,k,id,'request'),RUNTIME_FETCH_MODELS:'1'};
 const t=Date.now();const child=spawnSync(process.execPath,['cloud-chat.mjs'],{env,encoding:'utf8',timeout:360000,maxBuffer:4000000});
 if(child.status!==0){console.log(JSON.stringify({case:c.id,workerFailed:true}));continue;}
 const a=open((await fs.readFile(process.env.RUNNER_TEMP+'/response.txt','utf8')).trim(),k,id,'response');await fs.unlink(process.env.RUNNER_TEMP+'/response.txt');
 assert.equal(a.id,id);
 let output=typeof a.output==='string'?a.output:a.output?.[0]?.translation_text??a.output?.[0]?.generated_text??JSON.stringify(a.output);
 const proof={case:c.id,role:a.role,learnedRoute:a.route,modelError:!!a.error,quality:a.quality??[],qualification:a.qualification,operations:a.operations,models:a.trace,wallMs:Date.now()-t,recalled:a.recalled};
 if(c.private){proof.retrieved=c.id==='graph'?!!a.brainGraph?.nodes?.length:!!a.recalled;proof.graph=c.id==='graph'?{nodes:a.brainGraph?.nodes?.length,edges:a.brainGraph?.edges?.length}:undefined;proof.sentinel=c.id==='restore'?output?.includes('restoration sentinel'):undefined;}
 else{proof.output=output?.slice(0,1500);if(c.expect)proof.expectedPresent=output?.toLowerCase().includes(c.expect.toLowerCase());}
 console.log('DIAGNOSTIC '+JSON.stringify(proof));
}
