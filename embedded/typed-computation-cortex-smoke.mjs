// Public development smoke: actual pinned Cortex, no private data or gold
// passed to the model, no synthetic inference or production writes.
import assert from 'node:assert/strict';
import {createState} from './typed-computation-state.mjs';
import {runCortexGraph} from './typed-computation-cortex.mjs';
import {runTypedGraph} from './typed-computation-graph.mjs';
import {verifiedReceipt} from './typed-computation-verify.mjs';
import fs from 'node:fs/promises';
const lock=JSON.parse(await fs.readFile(new URL('./cortex-executive-lock.json',import.meta.url),'utf8'));
const f=field=>({entity:'tank',field,revision:'r7'});
const v=value=>({kind:'integer',value,unit:'liter'});
const rows=[{type:'observation',target:f('initial'),value:v(28)},{type:'rule',target:f('remaining'),operator:'subtract',operands:[f('initial'),f('used')]},{type:'observation',target:f('used'),value:v(9)}];
const initial=createState({request:'typed-cortex-dev-smoke',sources:[{name:'tank-records',revision:'r7',text:rows.map(JSON.stringify).join('\n')}],requested:[f('remaining')]});
const control=verifiedReceipt(initial,await runTypedGraph(initial));
assert(control.result.complete&&control.result.fields[0].value.value===19);
const x=await runCortexGraph(initial);
const summary={schema:'neuralmesh-typed-cortex-development-smoke-v1',run:process.env.GITHUB_RUN_ID??'local',commit:process.env.GITHUB_SHA??'local',control:control.answer,modelAnswer:x.answer,complete:x.result.complete,calls:x.calls,elapsedMs:x.elapsedMs,stop:x.graph.stop};
console.log(JSON.stringify(summary));
await fs.mkdir('typed-cortex-out',{recursive:true});
await fs.writeFile('typed-cortex-out/report.json',JSON.stringify({...summary,initial,graph:x.graph,verification:x.result},null,2)+'\n');
assert(x.calls.length>=2&&x.calls.length<=3);
assert(x.calls.every(c=>c.model===lock.repo+'@'+lock.revision),'actual pinned Cortex completion not verified');
assert(x.result.complete&&x.result.fields[0].value.value===19,'model-assisted smoke did not produce verified answer');
