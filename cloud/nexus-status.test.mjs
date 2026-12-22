import test from 'node:test';
import assert from 'node:assert/strict';
import {handleNexus,validateResearch} from './api/nexus.mjs';
import rootNexus from '../api/nexus.js';
import {NexusRemoteClient} from '../embedded/nexus-client.mjs';
assert.equal(rootNexus,handleNexus);
const token='fixture-owner-password-123456789';
const env={NEURALMESH_ACCESS_TOKEN:token,NEXUS_REMOTE_ENABLED:'1'};
const body={schema:'NEXUS/RESEARCH-STATUS/1',project:'vault-fixture',jobs:{done:1},model_count:1,models:[{anchor:'a'.repeat(64),source:'runner',backend:'language-adapter',integrity:true,activation:'review-only',private:'omit'}],truncated:false,training_enabled_via_gateway:false,openai_enabled:false};
async function req({method='GET',authorization='Bearer '+token,environment=env,factory=()=>({call:async(...a)=>{assert.deepEqual(a,['research-status',{}]);return body;}})}={}){
 const r={headers:{},setHeader(k,v){this.headers[k]=v;},status(n){this.code=n;return this;},json(x){this.body=x;return this;}};
 await handleNexus({method,headers:{authorization}},r,environment,factory);return r;
}
test('existing owner token required; disabled by default; no POST or arbitrary operations',async()=>{
 assert.equal((await req({authorization:'Bearer wrong'})).code,401);
 assert.equal((await req({environment:{}})).code,503);
 assert.equal((await req({environment:{NEURALMESH_ACCESS_TOKEN:token},factory:()=>{throw Error('called')}})).body.state,'disabled');
 assert.equal((await req({method:'POST'})).code,405);
});
test('read-only response validated and private metadata dropped',async()=>{
 const r=await req();assert.equal(r.code,200);assert.equal(r.body.state,'connected');assert.equal(r.body.research.model_count,1);assert.equal(r.body.research.models[0].private,undefined);assert.equal(r.headers['Cache-Control'],'no-store');
 assert.equal((await req({factory:()=>({call:async()=>({...body,training_enabled_via_gateway:true})})})).code,503);
 assert.equal((await req({factory:()=>({call:async()=>{throw Error('secret details')}})})).body.error,'Nexus host unavailable or research status not authorized');
});
test('actual native gateway through NeuralMesh owner endpoint',{skip:!process.env.NEXUS_PROOF_ENDPOINT},async()=>{
 const client=new NexusRemoteClient({endpoint:process.env.NEXUS_PROOF_ENDPOINT,principal:'chat',key:process.env.NEXUS_PROOF_KEY,repo:'southpaw302/neuralmesh',role:'chat',loopbackTest:true});
 const r=await req({factory:()=>client});assert.equal(r.code,200);assert.equal(r.body.research.project,'nexus-model-vault');assert.equal(r.body.research.model_count,1);assert.equal(r.body.research.models[0].integrity,true);
});
import {readFile} from 'node:fs/promises';
import {runInNewContext} from 'node:vm';
import {webcrypto} from 'node:crypto';
test('operator panel refresh is explicit and lock discards in-flight response',async()=>{
 const code=await readFile(new URL('./public/studio.js',import.meta.url),'utf8');
 const elements=new Map(),requests=[];
 function elem(){return {value:'',textContent:'',children:[],dataset:{},attributes:{},setAttribute(k,v){this.attributes[k]=v},after(){},before(){},append(...v){this.children.push(...v)},replaceChildren(){this.children=[]},classList:{toggle(){}},addEventListener(){}}}
 const get=id=>{if(!elements.has(id))elements.set(id,elem());return elements.get(id)};
 let deferred=null;
 const store={getItem:()=>null,removeItem(){},setItem(){}};
 runInNewContext(code,{document:{getElementById:get,createElement:elem,querySelector:elem,querySelectorAll:()=>[]},window:{},localStorage:store,sessionStorage:store,URL,URLSearchParams,performance,crypto:webcrypto,setTimeout:f=>f(),fetch:async(path,opts)=>{
  if(path==='/api/nexus'){requests.push(opts.headers.Authorization);if(deferred)await deferred;return {ok:true,json:async()=>({state:'connected',research:validateResearch(body)})}}
  return {ok:true,json:async()=>({})}
 }});
 get('token').value=token;await get('unlock').onclick();
 assert.equal(requests.length,0);await get('nexusRefresh').onclick();assert.deepEqual(requests,['Bearer '+token]);assert.match(get('nexusStatus').textContent,/Nexus connected/);assert.equal(get('nexusModelList').children.length,1);
 let done;deferred=new Promise(r=>done=r);const pending=get('nexusRefresh').onclick();get('lock').onclick();done();await pending;assert.equal(get('nexusStatus').textContent,'Not checked');assert.equal(get('nexusModelList').children.length,0);
});
