import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import { performance } from 'node:perf_hooks';
import { pipeline, env, RawImage } from '@huggingface/transformers';

const [role, replica, lockfile, outdir] = process.argv.slice(2);
assert(/^[0-3]$/.test(replica));
const manifest=JSON.parse(await fs.readFile('models.json','utf8'));
const lock=JSON.parse(await fs.readFile(lockfile,'utf8'));
const m=lock[role];
assert(m && manifest.models[role]);
env.allowRemoteModels=false;
env.allowLocalModels=true;
env.localModelPath=path.resolve('models')+'/';
const sha=x=>crypto.createHash('sha256').update(x).digest('hex');
const weight=await fs.readFile(path.join('models',m.repo,m.file));
assert.equal(sha(weight),m.sha256);
const before=performance.now();
const pipe=await pipeline(m.task,m.repo,{device:'cpu',dtype:m.dtype,local_files_only:true});
const load_ms=performance.now()-before;
let input, result, checks;
const start=performance.now();
switch(role){
case 'embedding': {
  const pairs=[
    ['A dog runs in the park.','A puppy is running outdoors.','The stock market closed lower.'],
    ['The child reads a book.','A kid is reading a story.','A rocket launched into orbit.'],
    ['A chef cooks dinner.','A cook prepares a meal.','The river flooded the road.'],
    ['The car stopped at the traffic light.','A vehicle halted at the red light.','A violin plays a melody.']
  ];
  input=pairs[Number(replica)];
  const t=await pipe(input,{pooling:'mean',normalize:true});
  const vectors=t.tolist();
  const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
  const similar=dot(vectors[0],vectors[1]), unrelated=dot(vectors[0],vectors[2]);
  checks={shape:vectors.length===3&&vectors.every(v=>v.length===384&&v.every(Number.isFinite)),
          normalized:vectors.every(v=>Math.abs(dot(v,v)-1)<0.001),
          semantic:similar>unrelated};
  result={vectors,similar,unrelated}; break;
}
case 'sentiment': {
  const pairs=[
    ['I absolutely love this wonderful product.','This was a horrible experience.'],
    ['The service was excellent and I am delighted.','The service was awful and I regret coming.'],
    ['What a fantastic and enjoyable movie!','What a terrible and boring movie!'],
    ['I am very happy with the result.','I am very disappointed with the result.']
  ];
  input=pairs[Number(replica)];
  result=await pipe(input);
  checks={labels:result[0].label==='POSITIVE'&&result[1].label==='NEGATIVE',scores:result.every(x=>Number.isFinite(x.score)&&x.score>=0&&x.score<=1)}; break;
}
case 'entities': {
  const cases=[
    ['Alice lives in London.','Alice','London'],
    ['John visited Paris.','John','Paris'],
    ['Mary works in Berlin.','Mary','Berlin'],
    ['David traveled to Rome.','David','Rome']
  ];
  const [sentence,person,location]=cases[Number(replica)];
  input=sentence;
  result=await pipe(input);
  checks={person:result.some(x=>x.word.toLowerCase()===person.toLowerCase()&&x.entity.includes('PER')),
          location:result.some(x=>x.word.toLowerCase()===location.toLowerCase()&&x.entity.includes('LOC')),
          scores:result.every(x=>Number.isFinite(x.score))}; break;
}
case 'generation': {
  const prompts=['The capital of France is','The opposite of hot is','The sun rises in the','A dog is an animal that'];
  input=prompts[Number(replica)];
  result=await pipe(input,{max_new_tokens:16,do_sample:false,return_full_text:false});
  checks={nonempty:typeof result[0]?.generated_text==='string'&&result[0].generated_text.trim().length>0};
  break;
}
case 'vision': {
  input=['cat.png','astronaut.png'];
  const images=await Promise.all(input.map(f=>RawImage.read(path.resolve(f))));
  result=await Promise.all(images.map(i=>pipe(i,{topk:5})));
  checks={cat:result[0].some(x=>/cat|tabby|egyptian/i.test(x.label)),
          distinct:result[0][0].label!==result[1][0].label,
          scores:result.every(r=>r.length===5&&r.every(x=>Number.isFinite(x.score)))};
  break;
}
default:throw Error('unknown role');
}
const inference_ms=performance.now()-start;
const payload={schema:'neuralmesh-embedded-receipt-v1',node:role+'-'+replica,role,replica:Number(replica),model:m,device:'cpu',load_ms,inference_ms,input,result,checks,accepted:Object.values(checks).every(Boolean),node_version:process.version,run_id:process.env.GITHUB_RUN_ID??null,run_attempt:process.env.GITHUB_RUN_ATTEMPT??null,commit:process.env.GITHUB_SHA??null};
await fs.mkdir(outdir,{recursive:true});
await fs.writeFile(path.join(outdir,payload.node+'.json'),JSON.stringify(payload,null,2)+'\n');
console.log(JSON.stringify({...payload,result:role==='embedding'?{similar:result.similar,unrelated:result.unrelated}:result},null,2));
assert(payload.accepted,'Behavior smoke check failed');
await pipe.dispose();
