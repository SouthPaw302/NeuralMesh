import assert from 'node:assert/strict';
import {execFile} from 'node:child_process';
import {randomBytes,randomUUID} from 'node:crypto';
import {mkdtemp,readFile,rm,writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {delimiter,join} from 'node:path';
import {test} from 'node:test';
import {fileURLToPath} from 'node:url';
import {promisify} from 'node:util';
import {open,seal} from '../cloud/lib/protocol.mjs';
import {reasoningAnswerFlags} from './mesh-chat-cortex.mjs';

const message='Is the reading above the threshold? Reply with exactly ABOVE or NOT ABOVE, without punctuation or any other text.';
test('choice-only reasoning does not require sentence punctuation and fails closed',()=>{
 const q={message,mode:'reasoning',context:'',history:[]};
 assert.deepEqual(reasoningAnswerFlags(q,{text:'NOT ABOVE',finish:'stop'}),[]);
 assert(reasoningAnswerFlags(q,{text:'ABOVE.',finish:'stop'}).includes('explicit-choice-format'));
 assert(reasoningAnswerFlags(q,{text:'ABOVE',finish:'length'}).includes('truncated'));
 assert(reasoningAnswerFlags(q,{text:'ABOVE',error:true}).includes('cortex-inference-failed'));
 assert(reasoningAnswerFlags({...q,message:'Explain the reading.'},{text:'ABOVE'}).includes('empty-or-incomplete'));
});

test('real runner entry point sends standalone scoped reasoning to Cortex and returns provenance',async t=>{
 const dir=await mkdtemp(join(tmpdir(),'mesh-reasoning-'));
 t.after(()=>rm(dir,{recursive:true,force:true}));
 // Stub the model process only; both the request and response use the normal runner entry point.
 await writeFile(join(dir,'python'),`#!${process.execPath}
let input='';process.stdin.on('data',chunk=>input+=chunk);
process.stdin.on('end',()=>{
 const q=JSON.parse(input);
 if(process.argv[2]!=='cortex-executive.py'||q.mode!=='independent'||q.notes!==''||
    !q.question.includes(process.env.TEST_QUESTION)||process.env.NEURALMESH_BRAIN_DB!==undefined)
  process.exit(7);
 console.log(JSON.stringify({text:process.env.TEST_MODEL_REPLY,finish:'stop',model:'test-model',inferenceMs:3,loadMs:1}));
});
`,{mode:0o700});
 const cwd=fileURLToPath(new URL('.',import.meta.url));
 const k=randomBytes(32);
 for(const [reply,accepted] of [['ABOVE',true],['ABOVE.',false]]){
  const id=randomUUID();
  const q={id,message,mode:'reasoning',context:'',history:[],memory:[],feedback:[],recordExperience:false,externalProject:'test-project',issued:Date.now()};
  const env={...process.env,PATH:dir+delimiter+process.env.PATH,RUNNER_TEMP:dir,NEURALMESH_BRIDGE_KEY:k.toString('hex'),
   MESH_REQUEST_ID:id,MESH_ENVELOPE:seal(q,k,id,'request'),NEURALMESH_BRAIN_DB:'/not-used',TEST_MODEL_REPLY:reply,TEST_QUESTION:message};
  const {stdout}=await promisify(execFile)(process.execPath,['cloud-chat.mjs'],{cwd,env,timeout:12000});
  const r=open((await readFile(join(dir,'response.txt'),'utf8')).trim(),k,id,'response');
  assert.equal(r.role,'reasoning');assert.equal(r.experienceJournal,'disabled');assert.equal(r.recalled,0);
  assert.equal(r.trace[0].model,'test-model');assert(!stdout.includes(message));assert(!stdout.includes(reply));
  assert.equal(r.origin,accepted?'independent-cortex':undefined);
  if(accepted){assert.equal(r.output,reply);assert.deepEqual(r.quality,[]);}
  else{assert(r.quality.includes('explicit-choice-format'));assert.notEqual(r.output,reply);}
 }
});
