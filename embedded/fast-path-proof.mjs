import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs/promises';
import {spawnSync} from 'node:child_process';
import {seal,open} from '../cloud/lib/protocol.mjs';
const tmp=process.env.RUNNER_TEMP;
for(const [message,expected] of [['Calculate 19 times 37. Give only the numerical result.','703'],['All ravens are birds. Some birds can swim. Does that mean some ravens must be able to swim?','No.']]){
 const id=crypto.randomUUID(),k=crypto.randomBytes(32),q={id,mode:'auto',message,context:'',history:[],issued:Date.now()};
 const file=tmp+'/fast-gate-output.txt';await fs.rm(file,{force:true});
 const env={...process.env,NEURALMESH_BRIDGE_KEY:k.toString('hex'),MESH_REQUEST_ID:id,MESH_ENVELOPE:seal(q,k,id,'request'),BRAIN_WRITE:'false',GITHUB_OUTPUT:file};
 const gate=spawnSync(process.execPath,['brain-restore-gate.mjs'],{env,encoding:'utf8'});
 assert.equal(gate.status,0);const flags=await fs.readFile(file,'utf8');assert(flags.includes('models=false')&&flags.includes('requested=false'));
 const child=spawnSync(process.execPath,['cloud-chat.mjs'],{env,encoding:'utf8'});
 assert.equal(child.status,0);const a=open((await fs.readFile(tmp+'/response.txt','utf8')).trim(),k,id,'response');
 assert(a.output.startsWith(expected));assert.equal(a.trace.length,0);assert.equal(a.operations.length,0);
 await fs.rm(tmp+'/response.txt',{force:true});await fs.rm(file,{force:true});
}
console.log('NO_MODEL_INSTALL_FAST_PATH=true');
