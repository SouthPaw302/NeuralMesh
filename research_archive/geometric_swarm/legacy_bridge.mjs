// Execute the actual, unchanged NeuralMesh main allocator and executive routing.
import {readFileSync} from 'node:fs';
import {scheduleMeasured} from '../../embedded/resource-allocation.mjs';
import {arithmetic} from '../../embedded/fast-arithmetic.mjs';
import {choose} from '../../embedded/cloud-executive.mjs';
const x=JSON.parse(readFileSync(0,'utf8'));
const routing=choose({mode:'auto',message:x.prompt,context:''},'generation');
const plan=scheduleMeasured(x.tasks,{workers:2,totalBytes:1600000000,jobBytes:800000000,workUnits:1024,batch:2});
console.log(JSON.stringify({routing,plan,exact: routing.role==='arithmetic'?arithmetic(x.prompt):null}));
