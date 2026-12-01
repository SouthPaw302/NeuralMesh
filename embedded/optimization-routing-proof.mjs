import fs from 'node:fs/promises';import assert from 'node:assert/strict';
import {loadModel,encode} from './cognitive-router.mjs';
import {classify,verify,update} from './continuous-learning.mjs';
import {choose} from './cloud-executive.mjs';
import {unwrap} from './experiential-memory.mjs';
import {slotsFor,reviewersFor,synthesisRoles} from './mesh-chat-contract.mjs';
const base=JSON.parse(await fs.readFile('evidence/stage16/generation-2.json','utf8'));verify(base);
const train=[
 ['Explain the role of arithmetic in computer science.','generation'],
 ['Evaluate our agent orchestration design.','generation'],
 ['Discuss the architecture of a 20 node neural network.','generation'],
 ['What makes a mathematical reasoning agent useful?','generation'],
 ['How can models share their knowledge?','generation'],
 ['Compare software implementations and discuss tradeoffs.','generation'],
 ['What are the advantages of decentralized computation?','generation'],
 ['Tell me about how systems learn from experience.','generation'],
 ['Solve a simultaneous pair of linear equations.','math'],
 ['Determine the roots of a cubic polynomial.','math'],
 ['Find the integral of cosine.','math'],
 ['Calculate the odds of drawing an ace from a deck.','math'],
 ['Compute variance of a sample of numerical measurements.','math'],
 ['Evaluate the limit as x tends to zero.','math'],
 ['Calculate compound growth given a principal and interest rate.','math'],
 ['Prove a trigonometric identity.','math']
];
const holdout=[
 ['Evaluate the architecture of a neural mesh.','generation'],
 ['Why are mathematics models slower than conversational models?','generation'],
 ['Explain the history of numerical computing.','generation'],
 ['What causes ocean tides?','generation'],
 ['Compare two methods for learning language.','generation'],
 ['Discuss how a swarm of AI agents can coordinate.','generation'],
 ['How does a processor execute instructions?','generation'],
 ['Explain why a system might have 20 compute nodes.','generation'],
 ['Solve the equation 3x + 8 = 20.','math'],
 ['Find the derivative of x cubed.','math'],
 ['Calculate the probability of rolling a six twice.','math'],
 ['Compute the median of 4, 8, 10 and 12.','math'],
 ['Calculate the ratio of 24 to 36.','math'],
 ['Simplify the fraction 18/42.','math'],
 ['Evaluate the integral of 2x.','math'],
 ['Estimate compound interest on $800 at 4% over five years.','math']
];
const pipe=await loadModel('embedding');let next=base;
try{
 for(const [i,[text,role]] of train.entries())next=update(next,{id:'opt2-'+i,text,role,generation:3,vector:await encode(pipe,text)});
 verify(next);
 const metrics=JSON.parse(await fs.readFile('evidence/stage16/metrics.json','utf8')),truth=new Map(metrics.details.map(x=>[x.id,x.target])),protectedRows=[];
 for(const name of (await fs.readdir('evidence/stage16/receipts')).filter(x=>x.endsWith('.json'))){
  const receipt=unwrap(JSON.parse(await fs.readFile('evidence/stage16/receipts/'+name,'utf8')));
  for(const x of receipt.results)protectedRows.push({id:x.id,role:truth.get(x.id),vector:x.vector});
 }
 assert.equal(protectedRows.length,50);
 const details=[];
 for(const [text,expected] of holdout){
  const vector=await encode(pipe,text),before=classify(base,vector),after=classify(next,vector),q={mode:'auto',message:text,context:'',history:[]},effective=choose(q,after).role;
  const mathLoads=[...slotsFor(q).map(x=>x.role),...reviewersFor(q).map(x=>x.role),...synthesisRoles(q)].filter(x=>x==='math').length;
  details.push({text,expected,before,after,effective,mathLoads});
 }
 const hits=(cp)=>protectedRows.filter(x=>classify(cp,x.vector)===x.role).length;
 const before=details.filter(x=>x.before===x.expected).length,after=details.filter(x=>x.after===x.expected).length,retentionBefore=hits(base),retentionAfter=hits(next);
 const regressed=protectedRows.filter(x=>classify(base,x.vector)===x.role&&classify(next,x.vector)!==x.role).map(x=>x.id);
 const accepted=after>before&&regressed.length===0;
 const report={schema:'mesh-optimization-2',train:train.length,holdout:holdout.length,before,after,retentionBefore,retentionAfter,regressed,accepted,effective:details.filter(x=>x.effective===x.expected||x.expected==='math'&&x.effective==='arithmetic').length,unnecessaryMath:details.filter(x=>x.expected==='generation'&&(x.effective==='math'||x.mathLoads>0)).length,details};
 console.log(JSON.stringify(report));
 await fs.writeFile(process.env.RUNNER_TEMP+'/routing-proof.json',JSON.stringify(report,null,2));
 if(accepted)await fs.writeFile(process.env.RUNNER_TEMP+'/router-candidate.json',JSON.stringify(next));
 assert.equal(report.unnecessaryMath,0);
 assert.equal(report.effective,holdout.length);
}finally{await pipe.dispose();}
