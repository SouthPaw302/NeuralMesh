import test from 'node:test';
import assert from 'node:assert/strict';
import handler from './api/mesh.js';
import {open} from './cloud/lib/protocol.mjs';
test('same id with distinct bodies must conflict; equal retry remains idempotent',async t=>{
 const config={NEURALMESH_ACCESS_TOKEN:'offline-test-owner-token-no-real-secret',NEURALMESH_BRIDGE_KEY:'b'.repeat(64),NEURALMESH_GITHUB_TOKEN:'mock-only'};const old=Object.fromEntries(Object.keys(config).map(k=>[k,process.env[k]]));Object.assign(process.env,config);t.after(()=>{for(const[k,v] of Object.entries(old))v===undefined?delete process.env[k]:process.env[k]=v;});let envelopes=[];
 t.mock.method(globalThis,'fetch',async (url,options)=>{if(new URL(url).pathname.endsWith('/dispatches')){const v=JSON.parse(options.body);envelopes.push(open(v.inputs.envelope,Buffer.from(config.NEURALMESH_BRIDGE_KEY,'hex'),v.inputs.request_id,'request'));return new Response(null,{status:204});}return Response.json({workflow_runs:[]});});
 const clientRequestId='ab339c87-7254-4e24-b3e9-576a5360f380';const submit=async message=>{const res={setHeader(){},status(c){this.code=c;return this;},json(body){this.body=body;return this;}};await handler({method:'POST',headers:{authorization:'Bearer '+config.NEURALMESH_ACCESS_TOKEN},body:{mode:'auto',message,context:'',history:[],clientRequestId}},res);return res;};
 const a=await submit('Synthetic distinct request A');const b=await submit('Synthetic distinct request B');assert.equal(a.code,202);assert.equal(b.code,409);assert.equal((await submit('Synthetic distinct request A')).code,202);assert.equal(envelopes.length,1);assert.equal(envelopes[0].message,'Synthetic distinct request A');assert.match(b.body.error,/different input/);console.log(JSON.stringify({finding:'same request ID, different input, second request refused',observed:true,dispatches:envelopes.length,first_status:a.code,second_status:b.code,scope:'mock GitHub API, no real dispatch'}));
});
