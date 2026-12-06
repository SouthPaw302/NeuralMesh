import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {dirname,isAbsolute,relative,resolve,sep} from 'node:path';
import {pathToFileURL} from 'node:url';

const baseline='3729a411c212fcdb41f152e5548edb976976b5db';
const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
const fileSha=async path=>sha(await readFile(path));
const permitted=new Set(['pass','fail','partial','blocked','experimental']);

function relativeAsset(report,asset){
 const name=relative(dirname(resolve(report)),resolve(asset));
 assert(name&&!isAbsolute(name)&&name!=='..'&&!name.startsWith('..'+sep),'Evidence asset must be beside or below its report');
 return name.split(sep).join('/');
}

export async function writeEvidence(report,status,assets,details={}){
 assert(permitted.has(status));
 assert(assets.length>0);
 const files=await Promise.all(assets.map(async asset=>({path:relativeAsset(report,asset),sha256:await fileSha(asset)})));
 const evidence={schema:'neuralmesh-stage25-evidence-v1',baseline,commit:process.env.GITHUB_SHA??null,run:process.env.GITHUB_RUN_ID??null,attempt:process.env.GITHUB_RUN_ATTEMPT??null,status,files,details};
 const content=JSON.stringify(evidence,null,2)+'\n';
 await mkdir(dirname(report),{recursive:true});
 await writeFile(report,content);
 await writeFile(report+'.sha256',sha(content)+'\n');
 return evidence;
}

export async function verifyEvidence(report){
 const content=await readFile(report);
 assert.equal(sha(content),(await readFile(report+'.sha256','utf8')).trim(),'Evidence manifest checksum mismatch');
 const evidence=JSON.parse(content);
 assert.equal(evidence.schema,'neuralmesh-stage25-evidence-v1');
 assert.equal(evidence.baseline,baseline);
 assert(permitted.has(evidence.status)&&evidence.files.length);
 for(const file of evidence.files){
  const asset=resolve(dirname(report),file.path);
  assert.equal(relativeAsset(report,asset),file.path);
  assert.equal(await fileSha(asset),file.sha256,'Evidence asset checksum mismatch: '+file.path);
 }
 return evidence;
}

const stepReports=['01-recovery.json','02-routing.json','03-allocation.json','04-partition.json','05-synthesis.json','06-cabin-journal.json'];
export async function verifyCandidate(dir,commit){
 assert.match(commit,/^[0-9a-f]{40}$/);
 for(const name of stepReports){
  const evidence=await verifyEvidence(resolve(dir,name));
  assert.equal(evidence.commit,commit,`Unexpected candidate revision in ${name}`);
  assert(evidence.run&&evidence.attempt,`Missing GitHub run provenance in ${name}`);
  assert(evidence.status==='pass'||(name==='04-partition.json'&&evidence.status==='experimental'),`Evidence incomplete for ${name}: ${evidence.status}`);
 }
}

if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){
 const [mode,path,status,...assets]=process.argv.slice(2);
 if(mode==='write')await writeEvidence(path,status,assets);
 else if(mode==='verify')await verifyEvidence(path);
 else if(mode==='verify-candidate')await verifyCandidate(path,status);
 else throw Error('Use write, verify, or verify-candidate');
}
