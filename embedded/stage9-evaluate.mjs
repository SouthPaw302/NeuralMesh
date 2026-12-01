import fs from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
const fixture=JSON.parse(await fs.readFile(new URL('./stage9-cases.json',import.meta.url))),root=process.argv[2],rows=[];
for(const dir of await fs.readdir(root)){try{rows.push(JSON.parse(await fs.readFile(path.join(root,dir,'comparison.json'),'utf8')));}catch{}}
const ids=[...fixture.direct.map(x=>x.id),fixture.mesh.id],details=[];
for(const id of ids){
 const a=rows.find(x=>x.version==='stable'&&x.case===id),b=rows.find(x=>x.version==='candidate'&&x.case===id);
 details.push({case:id,stable:a??null,candidate:b??null});
}
const fresh=details.filter(x=>x.case!==fixture.mesh.id),swarm=details.at(-1);
const stable=fresh.filter(x=>x.stable?.passed).length,candidate=fresh.filter(x=>x.candidate?.passed).length;
const gate={complete:rows.length===ids.length*2&&details.every(x=>x.stable&&x.candidate),directImprovement:candidate>stable,directRetention:fresh.every(x=>!x.stable?.passed||x.candidate?.passed),candidateMesh:swarm.candidate?.passed===true,exact:details.find(x=>x.case==='exact').candidate?.passed===true,nonMath:!(swarm.candidate?.cognition?.workerModels??[]).includes('math')};
const metrics={stableDirect:stable,candidateDirect:candidate,directTotal:fresh.length,gate,eligible:Object.values(gate).every(Boolean),qualification:'Fresh lexical/exact smoke tests, not statistical superiority. Inspect actual answers before promotion.',details};
console.log(JSON.stringify(metrics));await fs.writeFile(process.env.RUNNER_TEMP+'/stage9-report.json',JSON.stringify(metrics,null,2));
if(!metrics.eligible)process.exitCode=1;
