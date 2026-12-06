import {chromium} from 'playwright';
import http from 'node:http';
import fs from 'node:fs/promises';
import path from 'node:path';
import assert from 'node:assert/strict';
const root=path.resolve('cloud/public'),csp=JSON.parse(await fs.readFile('vercel.json','utf8')).headers[0].headers.find(x=>x.key==='Content-Security-Policy').value;
const types={'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.json':'application/json','.wasm':'application/wasm','.css':'text/css'};
let dispatches=0,journals=[],weights=0,wikiSnapshots=0;
const server=http.createServer(async(req,res)=>{
 try{
  if(req.url.startsWith('/api/mesh')){res.setHeader('Content-Type','application/json');if(req.method==='POST'){let raw='';for await(const b of req)raw+=b;const p=JSON.parse(raw);if(p.kind==='experience'){journals.push(p);res.end(JSON.stringify({id:p.id,status:'queued'}));}else{dispatches++;res.end(JSON.stringify({id:'test',status:'submitted'}));}}else res.end(JSON.stringify({status:'configured'}));return;}
  const pathname=new URL(req.url,'http://localhost').pathname,filename=path.resolve(root,'.'+(pathname==='/'?'/index.html':pathname));assert(filename.startsWith(root+path.sep));
  if(pathname.endsWith('.onnx'))weights++;
  if(pathname==='/wiki-snapshot.json')wikiSnapshots++;
  const data=await fs.readFile(filename);res.setHeader('Content-Type',types[path.extname(filename)]??'application/octet-stream');res.setHeader('Content-Security-Policy',csp);res.end(data);
 }catch{res.statusCode=404;res.end('not found');}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const browser=await chromium.launch({headless:true});const page=await browser.newPage(),url='http://127.0.0.1:'+server.address().port;let external=0;
await page.route('**/*',r=>{if(!r.request().url().startsWith(url)){external++;return r.abort();}return r.continue();});
async function waitText(selector,predicate,timeout=30000){
 const deadline=Date.now()+timeout;
 while(Date.now()<deadline){const text=await page.locator(selector).textContent();if(predicate(text??''))return;await new Promise(r=>setTimeout(r,200));}
 throw Error('DOM text did not satisfy expected condition: '+selector+' / '+(await page.locator(selector).textContent())?.slice(0,300));
}
try{
 await page.goto(url);await page.locator('#token').fill('synthetic-browser-proof-token');await page.locator('#unlock').click();await page.locator('#chat').waitFor({state:'visible'});
 await page.locator('.nav-item[data-view-target="tools"]').click();
 assert.equal(await page.locator('#recordExperience').isChecked(),false);
 await waitText('#experienceStatus',s=>s==='Automatic journaling off');
 await page.locator('#localEnabled').check();
 await page.locator('.nav-item[data-view-target="chat"]').click();
 await page.locator('#prompt').fill('What is 11 times 12?');await page.locator('#send').click();
 await waitText('#messages',s=>s.includes('132'));
 assert.equal(dispatches,0);assert.equal(journals.length,0);
 await page.locator('.nav-item[data-view-target="tools"]').click();
 await page.locator('#recordExperience').check();
 await page.locator('.nav-item[data-view-target="chat"]').click();
 await page.locator('#prompt').fill('What is 18 times 24?');await page.locator('#send').click();
 await waitText('#messages',s=>s.includes('432'));assert.equal(dispatches,0);
 await page.locator('.nav-item[data-view-target="tools"]').click();
 await page.locator('#localLoad').click();
 await waitText('#localStatus',s=>/MiniLM ready|Local model unavailable/.test(s),120000);
 assert.match(await page.locator('#localStatus').textContent(),/MiniLM ready/);
 const initialWeights=weights,coldStatus=await page.locator('#localStatus').textContent();
 assert(initialWeights>0);
 await page.locator('#localLoad').click();
 await waitText('#localStatus',s=>s.includes('already in memory'));
 assert.equal(weights,initialWeights);
 await page.locator('.nav-item[data-view-target="chat"]').click();
 await page.locator('#mode').selectOption('embedding');await page.locator('#prompt').fill('A distributed neural network.');await page.locator('#send').click();
 await waitText('#lastRole',s=>s==='embedding',45000);
 const trace=JSON.parse(await page.locator('#trace').textContent()),v=JSON.parse(trace.output);
 assert.equal(v.length,384);assert(Math.abs(v.reduce((s,x)=>s+x*x,0)-1)<.005);assert.equal(dispatches,0);assert.equal(external,0);
 await waitText('#experienceStatus',s=>s.includes('Queued for Drive'));assert.equal(journals.length,2);assert(journals.every(entry=>entry.recordExperience===true));assert.equal(journals[0].answer,'432');assert.match(journals[1].answer,/raw vector omitted/);
 await page.locator('.nav-item[data-view-target="brain"]').click();
 await page.locator('#brainScope').selectOption('wiki');
 await page.locator('#brainQuery').fill('browser');
 await page.locator('#brainSearchForm button').click();
 await waitText('#brainResults',s=>s.includes('Browser-local computation'),90000);
 const wiki=JSON.parse(await page.locator('#trace').textContent());
 assert.equal(wiki.execution,'browser');assert.equal(wiki.results[0].slug,'browser');
 assert.equal(dispatches,0);assert.equal(external,0);
 console.log(JSON.stringify({wikiLocal:wiki.results[0].slug,wikiMs:wiki.ms,keyword:wiki.keyword}));
 const corpus=JSON.parse(await fs.readFile(path.join(root,'wiki-snapshot.json'),'utf8'));
 const questions=[
  ['Where are approved facts and private database snapshots persisted?','memory'],
  ['Which mechanism chooses a specialist from normalized semantic vectors?','routing'],
  ['How do we track the origin and revision of evidence?','provenance'],
  ['How is a semantic model executed directly on this device?','browser'],
  ['How are urgent jobs and weight budgets managed?','scheduler'],
  ['Which model generates the conversational response?','cortex'],
  ['Where can I display a two-dimensional knowledge map?','cabin'],
  ['Which models identify people and geographic locations in text?','models']
 ];
 const comparisons=[];
 for(const [question,expected] of questions){
  const result=await page.evaluate(q=>window.meshLocal.wiki(q),question);
  for(const row of result.rows){
   const record=corpus.pages.find(p=>p.slug===row.slug);
   assert(record&&record.locator===row.locator&&record.revision===row.revision);
   assert(result.output.includes(record.body)&&result.output.includes(record.locator)&&result.output.includes(record.revision));
  }
  comparisons.push({expected,hybrid:result.rows.some(r=>r.slug===expected),keyword:result.keyword.includes(expected),ms:result.ms});
 }
 const hybridHits=comparisons.filter(r=>r.hybrid).length,keywordHits=comparisons.filter(r=>r.keyword).length;
 console.log(JSON.stringify({wikiRanking:{questions:questions.length,hybridHits,keywordHits,comparisons,sourceChecks:true,modelLoad:await page.locator('#localStatus').textContent()}}));
 assert(hybridHits>=6,'At least six of eight public target pages should rank in the top three');
 assert.equal(dispatches,0);assert.equal(external,0);
 assert.equal(wikiSnapshots,1);
 assert.equal(weights,initialWeights);

 const proofDir=process.env.RUNNER_TEMP;
 await fs.writeFile(path.join(proofDir,'minilm-cache.json'),JSON.stringify({coldStatus,coldWeightRequests:initialWeights,warmWeightRequests:weights-initialWeights,wikiSnapshots,hybridHits,keywordHits,comparisons,model:trace.model,checkpoint:trace.checkpoint,embeddingMs:trace.inferenceMs},null,2));

 await page.screenshot({path:process.env.RUNNER_TEMP+'/browser-local.png',fullPage:true});
 await page.locator('.nav-item[data-view-target="chat"]').click();
 await page.locator('#mode').selectOption('auto');await page.locator('#prompt').fill('Explain collective intelligence with an example.');await page.locator('#send').click();
 await waitText('#trace',s=>s.includes('Request test'));assert.equal(dispatches,1);
 console.log(JSON.stringify({browser:'chromium',exact:'432',dimensions:v.length,norm:Math.sqrt(v.reduce((s,x)=>s+x*x,0)),inferenceMs:trace.inferenceMs,model:trace.model,checkpoint:trace.checkpoint,localDispatches:0,localJournals:journals.length,remoteDispatches:dispatches,externalRequests:external}));
}finally{await browser.close();server.close();}
