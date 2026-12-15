import fs from 'node:fs/promises';
import path from 'node:path';
import {benchmarkCase,benchmarkScore,scorerVersion} from './stage26-benchmark.mjs';
const ids=['surgeon','bakery','shifts','storage','bat'],root=process.env.RUNNER_TEMP;
const rows=await Promise.all(ids.map(async id=>{try{
 const x=JSON.parse(await fs.readFile(path.join(root,'stage26-results','stage26-benchmark-'+id,'stage26-benchmark.json'),'utf8'));
 if(x.case!==id||x.scorerVersion!==scorerVersion)throw Error('invalid score version');
 const f=benchmarkCase(id);
 const results=Object.fromEntries(['independent','cooperative','final'].map(k=>{
  const e=x.evidence?.[k];
  if(typeof e?.text!=='string'||typeof e.eligible!=='boolean')throw Error('missing public evidence');
  const score=e.eligible&&benchmarkScore(f,e.text);
  if(x[k]!==score)throw Error('score mismatch');
  return [k,score];
 }));
 return {case:id,...results,verifiedFallback:x.verifiedFallback===true,win:results.cooperative&&!results.independent,tie:results.cooperative===results.independent,loss:results.independent&&!results.cooperative,recovered:x.recovered,wallMs:x.wallMs,assigned:x.assigned,accepted:x.accepted};
}catch{return {case:id,missing:true};}}));
const wins=rows.filter(x=>x.win).length,correct=rows.filter(x=>x.final).length,ties=rows.filter(x=>x.tie).length,losses=rows.filter(x=>x.loss).length,recovered=rows.find(x=>x.case==='storage')?.recovered??0;
const pass=process.env.CASE_RESULT==='success'&&rows.every(x=>!x.missing)&&wins>=4&&correct>=4&&recovered>0;
const verifiedFallbacks=rows.filter(x=>x.verifiedFallback).length;
const report={scorerVersion,rows,wins,ties,losses,correct,recovered,verifiedFallbacks,pass,scope:'Five public development prompts; identical bounded scorer for independent and assisted answers. Unseen variations and paired cold/warm latency tests required before promotion.'};
await fs.writeFile(path.join(root,'stage26-qualification.json'),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));if(!pass)process.exitCode=1;
