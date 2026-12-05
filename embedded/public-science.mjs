// Explicit, read-only source lookup; not a free-form model or a web browser.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const raw=readFileSync(new URL('./public-science-snapshot.json',import.meta.url),'utf8');
const snapshot=JSON.parse(raw);
assert.equal(snapshot.schema,'neuralmesh-public-planetary-snapshot-v1');
assert.equal(snapshot.locator,'https://nssdc.gsfc.nasa.gov/planetary/factsheet/');
assert.deepEqual(snapshot.planets,['mercury','venus','earth','mars','jupiter','saturn','uranus','neptune']);
assert.equal(snapshot.fields.length,10);
assert.equal(new Set(snapshot.fields.map(f=>f.key)).size,10);
for(const f of snapshot.fields)assert(f.values.length===8&&f.values.every(v=>typeof v==='string'&&/^-?\d+(?:\.\d+)?$/.test(v)));
const digest=createHash('sha256').update(raw).digest('hex');
const prefix=/^\s*science\s*:/i;
export const scienceRequest=q=>q.mode==='auto'&&prefix.test(q.message);
const alias=new Map(snapshot.fields.flatMap(f=>[[f.key,f],[f.label.toLowerCase(),f]]));
alias.set('length of day',alias.get('day length'));
alias.set('escape speed',alias.get('escape velocity'));
alias.set('average density',alias.get('density'));
const help='Science lookup supports eight planets and these fields: '+snapshot.fields.map(f=>f.key).join(', ')+'. Example: Science: Mars orbital period. Only this dated public NASA snapshot is available; other questions are not answered by this lookup.';
export function publicScience(q){
 if(!scienceRequest(q))return null;
 // Never use private data, conversation history, prompt context, or model output.
 const query=q.message.replace(prefix,'').trim().toLowerCase().replace(/\s+/g,' ').replace(/[?.]$/,'').trim();
 let planet,field;
 for(const name of snapshot.planets){
  if(query.startsWith(name+' ')){planet=name;field=alias.get(query.slice(name.length+1));break;}
 }
 if(!planet||!field)return {status:'unavailable',answer:'No exact supported record in this snapshot. '+help};
 const index=snapshot.planets.indexOf(planet),value=field.values[index],label=planet[0].toUpperCase()+planet.slice(1);
 const record={planet,field:field.key,label:field.label,value,unit:field.unit,source:snapshot.locator,sourceTitle:snapshot.title,publisher:snapshot.publisher,revision:snapshot.revision,checked:snapshot.checked,snapshotSha256:digest};
 const qualification=field.key==='rotation period'&&value.startsWith('-')?'\nNegative rotation periods use the source convention for retrograde rotation.':field.key==='gravity'&&index>=4?'\nThis is the metric table gravity value, not a solid-surface measurement.':field.key==='diameter'&&index>=4?'\nGiant-planet diameters use the source convention; see the fact-sheet notes.':'';
 return {status:'matched',record,answer:label+' — '+field.label+': '+value+' '+field.unit+'.'+qualification+'\n\nSource: '+snapshot.publisher+' — '+snapshot.title+'\n'+snapshot.locator+'\nPublisher revision: '+snapshot.revision+'; snapshot checked: '+snapshot.checked+'.\nDefinitions: '+snapshot.notes+'\nThis is a dated source lookup, not independent scientific inference.'};
}
