import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {assignProfiles,profileFor,generationOptions,parseAudit,adjudicate,waveTelemetry,summary,explicitFormatFlags} from './mesh-chat-stage26.mjs';
import {benchmarkCase,benchmarkScore} from './stage26-benchmark.mjs';
import {meshTier,meshPolicy} from './mesh-chat-contract.mjs';
test('20-slot overlay preserves group and exact 10/6/4 profile distribution',()=>{
 const tasks=Array.from({length:20},(_,i)=>({id:String(i).padStart(2,'0'),group:Math.floor(i/4)})),out=assignProfiles(tasks);
 assert.deepEqual(out.map(({decoding,...t})=>t),tasks);
 for(const [name,n] of [['solver',10],['decomposer',6],['falsifier',4]])assert.equal(out.filter(x=>x.decoding.name===name).length,n);
 assert.deepEqual(generationOptions(profileFor('00')),{do_sample:false});
 assert.equal(generationOptions(profileFor('03')).do_sample,true);
});
test('unsupported or single correlated objections cannot veto a candidate',()=>{
 const q='Rule 3 overrides Rule 2.',rows=[{slot:'01'}];
 const audit=parseAudit(JSON.stringify([{slot:'01',premise:{pass:false,quote:'Rule 3 overrides Rule 2',reason:'Ignored the override'}}]),['01'],q);
 assert.equal(audit[0].checks.premise.state,'fail');
 assert.equal(adjudicate(rows,[{role:'coding',slot:'0',audit}],q).rows.length,1);
 assert.equal(adjudicate(rows,[{role:'coding',slot:'0',audit},{role:'coding',slot:'1',audit}],q).rows.length,1);
 assert.equal(adjudicate(rows,[{role:'coding',slot:'0',audit},{role:'generation',slot:'2',audit}],q).rows.length,0);
 assert.deepEqual(parseAudit('not JSON',['01'],q),[]);
 assert.equal(parseAudit('[{"slot":"01","premise":{"pass":false,"quote":"fabricated premise","reason":"A claim"}}]',['01'],q)[0].checks.premise.state,'unknown');
});
test('telemetry distinguishes absent jobs and absent slot files',async()=>{
 const root=await fs.mkdtemp(path.join(os.tmpdir(),'nm26-test-'));
 try{await fs.mkdir(path.join(root,'prefix-a'));await fs.writeFile(path.join(root,'prefix-a','01.txt'),'encrypted');await fs.writeFile(path.join(root,'prefix-a','metrics.json'),JSON.stringify({job:'a',started:1,finished:3,peakRssKiB:12,tokens:9}));
 const w=await waveTelemetry(root,[{job:'a',slot:'01'},{job:'a',slot:'02'},{job:'b',slot:'03'}],'prefix-');
 assert.equal(w.artifactDropRate,.5);assert.equal(w.missingPacketFiles,2);assert.equal(w.completionTokens,null);
 }finally{await fs.rm(root,{recursive:true,force:true});}
});
test('public fixtures route to analytical mesh and strict score rejects extras',()=>{
 for(const id of ['surgeon','bakery','shifts','storage','bat']){
  const f=benchmarkCase(id),q={mode:'auto',message:f.prompt,context:'',history:[]};
  assert.equal(meshTier(q),20);assert.equal(meshPolicy(q).mode,'analytical');
  assert(benchmarkScore(f,f.expected[0]));assert(!benchmarkScore(f,f.expected[0]+' Extra answer.'));
 }
});
test('explicit single sentence contract is checked without treating decimals as sentence breaks',()=>{
 const q='What is the price? Reply with one sentence only.';
 assert.deepEqual(explicitFormatFlags(q,'The price is $0.055.'),[]);
 assert.deepEqual(explicitFormatFlags(q,'The price is $0.055. It is cheap.'),['explicit-sentence-format']);
 assert.deepEqual(explicitFormatFlags('Explain the price.','The price is $0.055. It is cheap.'),[]);
});

test('bounded semantic scoring accepts correct paraphrases and rejects contradictions, extra content and wrong units',()=>{
 const examples={
  "surgeon": {
    "yes": [
      "The surgeon is the boy's other legal father.",
      "The surgeon is one of his two fathers.",
      "His other father is the surgeon.",
      "The surgeon is the boy’s father."
    ],
    "no": [
      "The surgeon is not the boy's father.",
      "The surgeon is the boy's mother.",
      "The surgeon is the boy's father or his mother.",
      "The surgeon is the boy's father. Extra answer.",
      "The surgeon is his father's brother."
    ]
  },
  "bakery": {
    "yes": [
      "The baker has ten loaves of bread remaining.",
      "There are 10 loaves left.",
      "10 loaves remain."
    ],
    "no": [
      "19 loaves remain.",
      "10 loaves remain and 9 flowers remain.",
      "There are not 10 loaves.",
      "The baker has 10 or 11 loaves."
    ]
  },
  "shifts": {
    "yes": [
      "The order is A, B, D, C.",
      "A → B → D → C.",
      "A works first, B second, D third, and C fourth."
    ],
    "no": [
      "A, B, C, D.",
      "A, B, D, C, E.",
      "A, B, D, C or A, D, C, B."
    ]
  },
  "storage": {
    "yes": [
      "The file should be stored in Tier C.",
      "Tier C receives the encrypted and urgent file.",
      "Tier C."
    ],
    "no": [
      "Tier B.",
      "The file does not go to Tier C.",
      "Tier C or Tier B.",
      "The file goes to Tier C and Tier B."
    ]
  },
  "bat": {
    "yes": [
      "The ball costs $0.055 including tax.",
      "The ball's price including tax is $0.0550.",
      "The ball costs 5.50 cents.",
      "5.5¢."
    ],
    "no": [
      "The ball costs $0.05.",
      "The ball costs $0.06.",
      "The ball costs $0.55.",
      "The ball costs 0.055 cents.",
      "The ball costs $0.055 or $0.06.",
      "The ball costs $0.055. The bat costs $1.155."
    ]
  }
};
 for(const [id,sets] of Object.entries(examples)){
  const fixture=benchmarkCase(id);
  for(const value of [...fixture.expected,...sets.yes])assert.equal(benchmarkScore(fixture,value),true,id+': '+value);
  for(const value of sets.no)assert.equal(benchmarkScore(fixture,value),false,id+': '+value);
 }
});

test('slot timing telemetry preserves measured numbers without copying private text',async()=>{
 const root=await fs.mkdtemp(path.join(os.tmpdir(),'nm26-slot-'));
 try{
  await fs.mkdir(path.join(root,'prefix-a'));
  await fs.writeFile(path.join(root,'prefix-a','01.txt'),'encrypted');
  await fs.writeFile(path.join(root,'prefix-a','metrics.json'),JSON.stringify({job:'a',started:1,finished:3,peakRssKiB:12,tokens:9,slotMetrics:[{slot:'01',role:'coding',delivery:1,model_load_ms:7,prompt_tokens:40,completion_tokens:9,generation_ms:2,embedding_ms:1,elapsed_ms:10,accepted:true,failed:false,token_count_method:'retokenized-rendered-prompt-and-raw-completion',prompt:'private'},{slot:'99',prompt_tokens:99}]}));
  const w=await waveTelemetry(root,[{job:'a',slot:'01'}],'prefix-');
  assert.equal(w.slotMetrics.length,1);
  assert.equal(w.slotMetrics[0].model_load_ms,7);
  assert.equal(w.slotMetrics[0].prompt_tokens,40);
  assert.equal(w.slotMetrics[0].completion_tokens,9);
  assert(!Object.hasOwn(w.slotMetrics[0],'prompt'));
 }finally{await fs.rm(root,{recursive:true,force:true});}
});
