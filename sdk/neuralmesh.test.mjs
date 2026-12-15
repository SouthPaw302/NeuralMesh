import {test} from 'node:test';
import assert from 'node:assert/strict';
import {NeuralMeshClient} from './neuralmesh.mjs';
test('versioned submit and poll contract, no redirect',async t=>{
 const client=new NeuralMeshClient({project:'alpha',token:'example-token'});
 t.mock.method(globalThis,'fetch',async(url,options)=>{
  assert.equal(options.redirect,'error');assert.equal(options.headers['X-NeuralMesh-Project'],'alpha');
  if(options.body)assert.equal(JSON.parse(options.body).version,1);else assert.equal(url.searchParams.get('version'),'1');
  return Response.json({version:1});
 });
 await client.submit('hello');await client.poll('example',{activity:true});
 assert.throws(()=>new NeuralMeshClient({project:'alpha',token:'token',endpoint:'http://example.com'}));
});
