import fs from 'node:fs/promises';
import path from 'node:path';
const ids=['surgeon','bakery','shifts','storage','bat'],root=process.env.RUNNER_TEMP;
const rows=await Promise.all(ids.map(async id=>{try{const x=JSON.parse(await fs.readFile(path.join(root,'stage26-results','stage26-benchmark-'+id,'stage26-benchmark.json'),'utf8'));if(x.case!==id||typeof x.independent!=='boolean'||typeof x.cooperative!=='boolean'||typeof x.final!=='boolean')throw Error('invalid score');return {...x,win:x.cooperative&&!x.independent};}catch{return {case:id,missing:true};}}));
const wins=rows.filter(x=>x.win).length,correct=rows.filter(x=>x.final).length,recovered=rows.find(x=>x.case==='storage')?.recovered??0;
const pass=process.env.CASE_RESULT==='success'&&rows.every(x=>!x.missing)&&wins>=4&&correct>=4&&recovered>0;
const report={rows,wins,correct,recovered,pass,scope:'Five public development prompts; unseen variations and paired cold/warm latency tests required before promotion.'};
await fs.writeFile(path.join(root,'stage26-qualification.json'),JSON.stringify(report,null,2)+'\n');console.log(JSON.stringify(report));if(!pass)process.exitCode=1;
