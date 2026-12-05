import fs from 'node:fs/promises';import crypto from 'node:crypto';import {spawnSync} from 'node:child_process';import assert from 'node:assert/strict';
import {seal,open} from '../cloud/lib/protocol.mjs';
const cases=[
 {id:'reported-failure',message:'Imagine a system composed of 100 individually unintelligent components. How could their interactions produce intelligent behavior? Explain the mechanism, provide an example, and identify the limitations.'},
 {id:'grounded-transfer',message:'How does a greenhouse cooling system work? Explain the mechanism, give an example, and identify a limitation.',context:'A greenhouse controller combines readings from temperature sensors. When the mean temperature exceeds 30 degrees Celsius, the controller opens vents and starts a fan. For example, readings of 31, 32 and 33 degrees have a mean of 32, so the fan starts. The system cannot cool below the outside air temperature using ventilation alone.'},
 {id:'fresh-concept',message:'Explain how a water filter works, give a concrete example, and identify one limitation.'},
 {id:'arithmetic',message:'Calculate 19 times 37. Give only the numerical result.'},
 {id:'translation',message:'Translate into English: La montaña está lejos.'}
];
for(const v of cases){const id=crypto.randomUUID(),k=crypto.randomBytes(32),q={id,mode:'auto',message:v.message,context:v.context??'',history:[],issued:Date.now()};const start=Date.now();
 const child=spawnSync(process.execPath,['cloud-chat.mjs'],{env:{...process.env,NEURALMESH_BRIDGE_KEY:k.toString('hex'),MESH_REQUEST_ID:id,MESH_ENVELOPE:seal(q,k,id,'request'),RUNTIME_FETCH_MODELS:'1'},encoding:'utf8',timeout:360000,maxBuffer:4000000});
 assert.equal(child.status,0);const a=open((await fs.readFile(process.env.RUNNER_TEMP+'/response.txt','utf8')).trim(),k,id,'response');await fs.unlink(process.env.RUNNER_TEMP+'/response.txt');
 assert.equal(a.id,id);assert(!a.error);const out=typeof a.output==='string'?a.output:a.output?.[0]?.translation_text??JSON.stringify(a.output);
 // Only public synthetic prompts and public-self source excerpts. No private memory text is retrieved.
 console.log('COMPOSITION_PROOF '+JSON.stringify({case:v.id,role:a.role,route:a.route,composition:a.composition,recalled:a.recalled,quality:a.quality,models:a.trace,operations:a.operations,ms:Date.now()-start,output:out}));
 if(v.id==='arithmetic')assert.equal(out,'703');
 if(v.id==='grounded-transfer'){assert.equal(a.composition?.sections.length,3);assert.equal(a.composition.failures.length,0);assert(a.composition.sections.every(x=>x.evidence&&!x.generated));assert.equal(a.trace.length,0);assert.match(out,/mean temperature exceeds 30 degrees Celsius/);assert.match(out,/opens vents and starts a fan/);assert.match(out,/31, 32 and 33 degrees/);assert.match(out,/cannot cool below the outside air temperature/);assert(!/heat pump|refrigerant/i.test(out));}
 if(v.id==='reported-failure'||v.id==='fresh-concept'){assert.equal(a.composition?.sources,0);assert.equal(a.operations.filter(x=>x.purpose==='facet-all').length,1);assert(!out.includes('Sources:'));}
 if(v.id==='translation')assert.match(out,/mountain is far away/i);
 if(v.id==='reported-failure'){assert.match(out,/\b(?:cooperat\w*|interact\w*|communicat\w*|feedback|local rules|information sharing|connections?|signals?)\b/i);assert.match(out,/\b(?:ant|ants|colony|neurons?|flock|swarm|network|robots?|agents?|bees)\b/i);assert.match(out,/\b(?:limit\w*|fail\w*|noise|errors?|coordination|complexity|not guarantee|cannot|cost|scal\w*)\b/i);}
 if(v.id==='fresh-concept'){assert.match(out,/\b(?:filter\w*|membrane|pores?)\b/i);assert.match(out,/\b(?:particles?|contaminants?|sediment|impurities|dirt|bacteria)\b/i);assert(!/chloroplast|chlorophyllase/i.test(out));}
}
