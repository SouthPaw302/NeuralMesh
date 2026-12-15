import fs from 'node:fs';
import assert from 'node:assert/strict';
const suite=JSON.parse(fs.readFileSync(new URL('../research_archive/stage26/benchmark-suite.json',import.meta.url),'utf8'));
export function benchmarkCase(id){const f=suite.cases.find(x=>x.id===id);assert(f,'unknown public benchmark case');return f;}
const normalize=s=>String(s??'').normalize('NFKC').replace(/[‘’]/g,"'").replace(/\*\*/g,'').replace(/\s+/g,' ').trim().toLowerCase();
export function benchmarkScore(f,text){return f.expected.some(x=>normalize(x)===normalize(text));}
