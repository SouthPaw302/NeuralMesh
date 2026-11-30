import test from 'node:test';
import assert from 'node:assert/strict';
import handler from './api/mesh.js';
function request(headers={}){const res={code:null,body:null,setHeader(){},status(code){this.code=code;return this;},json(body){this.body=body;return this;}};return handler({method:'GET',headers,query:{health:'1'}},res).then(()=>res);}
test('root Vercel API fails closed without credentials',async()=>{delete process.env.NEURALMESH_ACCESS_TOKEN;const r=await request();assert.equal(r.code,503);assert.match(r.body.error,/not configured/);});
test('root Vercel API rejects unauthenticated calls',async()=>{process.env.NEURALMESH_ACCESS_TOKEN='test-token-not-for-production-123';const r=await request();assert.equal(r.code,401);delete process.env.NEURALMESH_ACCESS_TOKEN;});
