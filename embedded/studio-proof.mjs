import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import crypto from 'node:crypto';
import {spawn} from 'node:child_process';
import {setTimeout as delay} from 'node:timers/promises';
import {chromium} from 'playwright';
import {Store} from './operational-runtime.mjs';
const token=crypto.randomBytes(24).toString('hex'),port=18769,url='http://127.0.0.1:'+port,db='studio-test.db';
const original=JSON.parse(await fs.readFile('memory/expanded-state-v2.json','utf8')),checks={};
await fs.mkdir('studio-proof',{recursive:true});
let child,browser;
const api=async(route,data,auth=true)=>fetch(url+'/api/'+route,{method:data===undefined?'GET':'POST',headers:{...(auth?{authorization:'Bearer '+token}:{}),'content-type':'application/json'},...(data===undefined?{}:{body:JSON.stringify(data)})});
async function json(route,data){const r=await api(route,data);assert(r.ok,route+' HTTP '+r.status+' '+await r.clone().text());return r.json();}
async function start(enabled){child=spawn(process.execPath,['studio-server.mjs',db,String(port)],{env:{...process.env,NEURALMESH_TOKEN:token,NEURALMESH_ENABLE_TOOLS:enabled?'1':'0',RUNTIME_FETCH_MODELS:'1'},stdio:['ignore','inherit','inherit']});for(let i=0;i<150;i++){if(child.exitCode!==null)throw Error('server exited');try{if((await api('status')).ok)return;}catch{}await delay(100);}throw Error('server startup failed');}
async function waitText(page,selector,expected,timeout=180000){const start=Date.now();while(Date.now()-start<timeout){if((await page.locator(selector).textContent()).includes(expected))return;await delay(200);}throw Error('Timed out waiting for '+selector+': '+await page.locator(selector).textContent());}
async function stop(){if(!child||child.exitCode!==null)return;const done=new Promise(resolve=>child.once('exit',resolve));child.kill('SIGTERM');await done;}
try{
 await start(false);assert.equal((await api('status',undefined,false)).status,401);assert.equal((await api('tools')).status,404);checks.defaultDisabled=true;await stop();
 await start(true);browser=await chromium.launch({headless:true,args:['--no-sandbox']});const page=await browser.newPage({viewport:{width:1440,height:1000}}),errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto(url);await page.locator('#token').fill(token);await page.locator('#connect').click();await waitText(page,'#connection','Connected');assert.equal(await page.locator('#model-count').textContent(),'10');
 await page.locator('[data-tab="tasks"]').click();await page.locator('#submit').click();await waitText(page,'#task-output','"pending"');
 await page.locator('#run').click();await waitText(page,'#task-output','"POSITIVE"',240000);const result=JSON.parse(await page.locator('#task-output').textContent());assert.equal(result.status,'completed');assert.equal(result.result[0].role,'sentiment');checks.browserInference=true;
 await page.screenshot({path:'studio-proof/task-execution.png',fullPage:true});
 await page.locator('[data-tab="overview"]').click();await waitText(page,'#record-count','113');assert.equal(await page.locator('#network circle').count(),21);await page.screenshot({path:'studio-proof/cognitive-network.png',fullPage:true});checks.rendered=true;
 const t=await json('tasks',{id:'studio-translation',clauses:[{instruction:'Translate Spanish to English.',text:'El perro corre en el parque.'}]});assert.equal(t.status,'pending');const translated=await json('run',{});assert.equal(translated.result[0].role,'translation');assert.match(translated.result[0].native[0].translation_text,/dog/i);checks.expandedRouting=true;
 await page.locator('[data-tab="memory"]').click();await page.locator('#search').click();await waitText(page,'#memory-output','stage13:mesh-04');checks.catalog=true;await page.screenshot({path:'studio-proof/memory-explorer.png',fullPage:true});
 const recall=await json('tasks',{id:'studio-live-recall',clauses:[{recall:'translation',query:'El perro corre en el parque.'}]});assert.equal(recall.status,'pending');const recalled=await json('run',{});assert.equal(recalled.result[0].role,'recall');assert.equal(recalled.result[0].record_id,'runtime:studio-translation:0');checks.liveRecall=true;
 const s=await json('status'),f=await json('feedback',{id:'studio-feedback',text:'Label the emotional polarity of this review.',role:'sentiment'});assert.equal(f.events,71);assert.equal(f.acceptedSha,s.learning.acceptedSha);assert.notEqual(f.candidateSha,f.acceptedSha);checks.candidate=true;
 const batch={tasks:[{id:'studio-batch-a',instruction:'Determine whether feedback is positive or negative.',text:'I love this product.',priority:'normal'},{id:'studio-batch-b',instruction:'Classify review sentiment as positive or negative.',text:'This was a terrible experience.',priority:'normal'}]};
 const plan=await json('plan',batch);assert.equal(plan.allocation.jobs.length,1);const grouped=await json('batch',batch);assert.equal(grouped.receipts.length,1);assert.equal(grouped.receipts[0].model_loads,1);assert.deepEqual(grouped.receipts[0].outputs.map(o=>o.native[0].label),['POSITIVE','NEGATIVE']);checks.grouped=true;
 const qa=await json('qa',{language:'en',context:'The main door is blue. The roof is red.',question:'What color is the main door?'});assert.equal(qa.policy,'focus');assert.equal(qa.native.answer.toLowerCase(),'blue');checks.policy=true;
 const g=await json('graph',{id:'studio-graph',source:'El almacén recibió 18 cajas. Cada caja contiene 4 botellas. Se enviaron 12 botellas al hospital.',boxesQuestion:'How many boxes did the warehouse receive?',question:'How many bottles does each box contain?',query:'How many bottles were sent to the hospital?',operation:'Multiply the number of boxes by the bottles per box, then subtract the bottles shipped.'});assert.equal(g.accepted,true);assert.equal(g.answer,60);checks.graph=true;
 const tools=await json('tools');assert.equal(tools.tools.length,5);const tool=await json('tools',{id:'studio-tool',tool:'mcp.add',args:{a:17,b:25}});assert.equal(tool.payload.result.sum,42);assert.equal((await api('tools',{id:'studio-denied',tool:'shell.execute',args:{command:'echo no'}})).status,403);checks.tools=true;
 const media=[];
 if(process.env.STUDIO_MEDIA_PROOF==='1'){
  await page.locator('[data-tab="tasks"]').click();
  await page.locator('#specialist').selectOption('');
  for(const [file,role,instruction] of [['cat.png','vision','Classify the image'],['speech.pcm','audio','Transcribe the supplied speech']]){
   const fixture=await fs.readFile('studio-proof/'+file);
   await page.locator('#instruction').fill(instruction);
   await page.locator('#media').setInputFiles('studio-proof/'+file);
   await page.locator('#submit').click();await waitText(page,'#task-output','"pending"');
   await page.locator('#run').click();await waitText(page,'#task-output','"completed"',480000);
   const task=JSON.parse(await page.locator('#task-output').textContent());
   assert.equal(task.result[0].role,role);
   assert.match(JSON.stringify(task.result[0].native),role==='vision'?/cat|tabby/i:/blue.*sky/i);
   media.push({id:task.id,role,fixtureSha256:crypto.createHash('sha256').update(fixture).digest('hex'),output:task.result[0].native});
  }
  checks.imageAndAudio=true;
 }
 const recordCount=115+media.length;
 assert.deepEqual(errors,[]);await browser.close();browser=null;await stop();await start(true);const restored=await json('status');assert.equal(restored.records,recordCount);assert.equal(restored.learning.candidateEvents,71);assert.equal(restored.lastBatch.tasks,2);assert.equal((await json('tasks/studio-translation')).status,'completed');for(const item of media)assert.equal((await json('tasks/'+item.id)).status,'completed');checks.restart=true;await stop();
 const store=new Store(db);try{const state=store.read();assert.deepEqual(state.memory.records.slice(0,112),original.memory.records);assert.equal(state.memory.records.length,recordCount);}finally{store.close();}checks.originalPreserved=true;
 const metrics={schema:'neuralmesh-studio-proof-v1',accepted:Object.values(checks).every(Boolean),checks,media,records:recordCount,catalogEntries:214,learningEvents:71,models:10,run:process.env.GITHUB_RUN_ID,commit:process.env.GITHUB_SHA};await fs.writeFile('studio-proof/metrics.json',JSON.stringify(metrics,null,2));console.log(JSON.stringify(metrics));
}finally{if(browser)await browser.close();await stop();}
