import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import {execFileSync} from 'node:child_process';
import assert from 'node:assert/strict';
const root='cloud/public';
const manifest=JSON.parse(await fs.readFile('wiki/manifest.json','utf8'));
assert.equal(manifest.schema,'neuralmesh-public-wiki-v1');
let commit=process.env.VERCEL_GIT_COMMIT_SHA||process.env.GITHUB_SHA;
if(!commit)commit=execFileSync('git',['rev-parse','HEAD'],{encoding:'utf8'}).trim();
assert(/^[a-f0-9]{40}$/.test(commit),'Pinned wiki build requires commit SHA');
const pages=[];
for(const r of manifest.pages){
 assert(/^[a-z][a-z0-9-]{0,39}$/.test(r.slug)&&/^v[1-9][0-9]{0,3}$/.test(r.revision));
 assert.equal(r.path,'wiki/pages/'+r.slug+'-'+r.revision+'.md');
 const body=(await fs.readFile(r.path,'utf8')).replaceAll('\r\n','\n');
 assert(body.startsWith('# '+r.title+'\n')&&body.length<=2300);
 if(!r.current)continue;
 pages.push({slug:r.slug,title:r.title,revision:r.revision+'-'+crypto.createHash('sha256').update(body).digest('hex'),reviewed:r.reviewed,links:r.links,body:body.split('\n\nSource:')[0].split('\n\n').slice(1).join('\n\n'),locator:'https://github.com/SouthPaw302/NeuralMesh/blob/'+commit+'/'+r.path});
}
assert(pages.length>=10&&pages.length<=60&&new Set(pages.map(x=>x.slug)).size===pages.length);
await fs.writeFile(root+'/wiki-snapshot.json',JSON.stringify({schema:'neuralmesh-public-wiki-v1',commit,pages}));
console.log('Public wiki snapshot: '+pages.length+' current pages; no private database reads.');
