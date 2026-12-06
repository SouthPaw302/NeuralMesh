import assert from 'node:assert/strict';
import {randomUUID} from 'node:crypto';
import fs from 'node:fs/promises';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import {chromium} from 'playwright';

const root = path.resolve('cloud/public');
const csp = JSON.parse(await fs.readFile('vercel.json','utf8')).headers[0].headers
 .find(header=>header.key==='Content-Security-Policy').value;
const types = {'.html':'text/html','.js':'text/javascript','.mjs':'text/javascript','.css':'text/css','.webp':'image/webp'};
const fixture = {
 nodes: [
  {id:'mini',title:'Browser MiniLM',kind:'model'},{id:'router',title:'Local routing',kind:'architecture'},
  {id:'verify',title:'Verify a source',kind:'procedure'},{id:'cortex',title:'Cortex',kind:'model'},
  {id:'index',title:'Reference index',kind:'architecture'},{id:'delivery',title:'Validate delivery',kind:'procedure'}
 ],
 edges: [
  {a:'mini',b:'router',relation:'supports'},{a:'router',b:'verify',relation:'documents'},
  {a:'mini',b:'index',relation:'indexes'},{a:'router',b:'cortex',relation:'dispatches'},
  {a:'verify',b:'delivery',relation:'precedes'},{a:'cortex',b:'delivery',relation:'requires'}
 ], coverage:'Synthetic graph fixture'
};
const requests = new Map(), submissions = [];
let releaseResumeFixture=false;
const owner = 'synthetic-browser-fixture-token';
const runUrl = 'https://github.com/SouthPaw302/NeuralMesh/actions/runs/101';

function json(res,body,status=200) {
 res.writeHead(status,{'content-type':'application/json'});
 res.end(JSON.stringify(body));
}

function answerFor(request,id) {
 const answer={id,role:request.mode==='knowledge'?'knowledge':'generation',quality:[],runId:'101',inferenceMs:123};
 if (request.message==='Second Brain: graph') return {...answer,output:'Snapshot loaded',brainGraph:fixture};
 if (request.message.startsWith('Second Brain: remember')) return {...answer,output:'Your explicit memory has been committed to the permanent Second Brain.',qualification:'Verified durable Second Brain write'};
 if (request.message.startsWith('Second Brain: correct')) return {...answer,output:'Owner-confirmed lesson saved.',qualification:'Verified durable Second Brain write'};
 if (request.message==='Second Brain: learn') return {...answer,output:'Candidate did not pass the improvement gate.',learning:{candidates:1,promoted:false}};
 if (request.message.startsWith('Second Brain:')) return {...answer,output:'Fixture source\nSource: https://example.invalid/source\nRevision: r2'};
 if (request.message.startsWith('Science:')) return {...answer,role:'public-science',output:'Mars — Orbital period: 687.0 days.\nhttps://nssdc.gsfc.nasa.gov/planetary/factsheet/'};
 return {...answer,output:'Synthetic final chat answer.'};
}

const server = http.createServer(async(req,res)=>{
 try {
  const url=new URL(req.url,'http://localhost');
  if (url.pathname==='/api/mesh') {
   if (req.headers.authorization!=='Bearer '+owner) return json(res,{error:'Access denied'},401);
   if (url.searchParams.has('health')) return json(res,{status:'configured'});
   if (req.method==='POST') {
    let raw='';
    for await (const chunk of req) raw+=chunk;
    const body=JSON.parse(raw),id=body.clientRequestId??randomUUID();
    submissions.push(body);
    requests.set(id,body);
    return json(res,{id,status:'submitted'},202);
   }
   if (['distributed-benchmark','stage24-pilot'].includes(requests.get(url.searchParams.get('research'))?.kind)) {
    return json(res,{status:'completed',conclusion:'success',runId:101,url:runUrl});
   }
   const id=url.searchParams.get('id'),request=requests.get(id);
   if (!request) return json(res,{error:'Unknown fixture request'},404);
   if (request.message==='Synthetic reload test'&&!releaseResumeFixture) return json(res,{status:'in_progress',runId:101,url:runUrl,activity:{running:1,finished:0,retryJobs:0}});
   return json(res,{status:'completed',runId:101,url:runUrl,journalStatus:'disabled',answer:answerFor(request,id)});
  }
  const pathname=url.pathname==='/'?'/index.html':url.pathname,filename=path.resolve(root,'.'+pathname);
  assert(filename.startsWith(root+path.sep));
  res.writeHead(200,{'content-type':types[path.extname(filename)]??'application/octet-stream','content-security-policy':csp});
  res.end(await fs.readFile(filename));
 } catch (error) {
  if (!res.headersSent) json(res,{error:'Fixture file unavailable'},404);
  else res.destroy(error);
 }
});

await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const base='http://127.0.0.1:'+server.address().port;
const browser=await chromium.launch({headless:true});
const out=process.env.NEURALMESH_UI_PROOF_DIR||process.env.RUNNER_TEMP||os.tmpdir();
await fs.mkdir(out,{recursive:true});
const errors=[];
async function newCabin(viewport) {
 const page=await browser.newPage({viewport});
 page.on('pageerror',error=>errors.push(error.message));
 await page.addInitScript(()=>{
  const later=window.setTimeout.bind(window);
  window.setTimeout=(callback,ms,...args)=>later(callback,ms===8000||ms===10000?20:ms,...args);
 });
 await page.route('https://api.github.com/repos/SouthPaw302/*/events?*',async route=>{
  assert.equal(route.request().headers().authorization,undefined);
  await route.fulfill({json:[{type:'PushEvent',created_at:'2026-12-05T13:12:00Z',payload:{}}]});
 });
 await page.goto(base);
 await page.locator('#token').fill(owner);
 await page.locator('#unlock').click();
 await page.locator('#chat').waitFor({state:'visible'});
 return page;
}
const view=(page,name)=>page.locator('.nav-item[data-view-target="'+name+'"]').click();
const graphView=(page,name)=>page.locator('[data-graph-view="'+name+'"]').click();

// Poll DOM values from Node rather than invoking Playwright's in-page
// waitForFunction evaluator, which conflicts with the production CSP.
async function waitForDOM(description,read,accept,timeout=30000) {
 const deadline=Date.now()+timeout;
 let value;
 do {
  value=await read();
  if (accept(value)) return value;
  await new Promise(resolve=>setTimeout(resolve,100));
 } while (Date.now()<deadline);
 assert.fail(description+' did not settle; last value: '+String(value).slice(0,400));
}

try {
 const page=await newCabin({width:1440,height:1000});
 await page.locator('#toggleNav').click();
 assert.equal(await page.locator('#navigationContent').isVisible(),false);
 await page.locator('#toggleNav').click();
 assert.equal(await page.locator('#navigationContent').isVisible(),true);
 await page.locator('#toggleMonitor').click();
 assert.equal(await page.locator('#monitorContent').isVisible(),false);
 await page.locator('#toggleMonitor').click();

 await page.locator('#pauseFeed').click();
 await view(page,'brain');
 await page.locator('#brainGraphLoad').click();
 await waitForDOM('Graph snapshot',()=>page.locator('#brainGraphStatus').textContent(),value=>value?.includes('6 of 6 records'));
 assert.equal(await page.locator('#monitor .feed-list').textContent(),'Workspace connected'+await page.locator('#monitor .feed-list time').textContent());
 await page.locator('#pauseFeed').click();
 assert.match(await page.locator('#monitor .feed-list').textContent(),/Second Brain snapshot loaded/);

 const canvas=page.locator('#brainGraphCanvas');
 const before=await canvas.evaluate(element=>element.toDataURL()),box=await canvas.boundingBox();
 assert(box&&box.width>200&&box.height>250);
 await page.mouse.move(box.x+box.width/2,box.y+box.height/2);
 await page.mouse.down();await page.mouse.move(box.x+box.width/2+70,box.y+box.height/2+32,{steps:4});await page.mouse.up();
 assert.notEqual(await canvas.evaluate(element=>element.toDataURL()),before);
 await graphView(page,'2d');
 await page.locator('#graphZoomIn').click();
 await page.locator('#graphZoomOut').click();
 await page.locator('#brainGraphReset').click();
 await page.locator('#graphPan').click();
 assert.equal(await page.locator('#graphPan').getAttribute('aria-pressed'),'true');
 await page.locator('#graphPan').click();
 await page.locator('#graphExpand').click();
 assert.equal(await page.locator('#graphExpand').getAttribute('aria-pressed'),'true');
 await page.keyboard.press('Escape');
 assert.equal(await page.locator('#graphExpand').getAttribute('aria-pressed'),'false');

 await graphView(page,'library');
 await page.locator('#brainFilter').fill('MiniLM');
 assert.equal(await page.locator('#graphLibrary button').count(),1);
 await page.locator('#graphLibrary button').click();
 assert.equal(await page.locator('#graphRecordTitle').textContent(),'Browser MiniLM');
 assert.match(await page.locator('#graphConnections').textContent(),/Local routing.*supports/s);
 await page.locator('#brainFilter').fill('');
 await page.locator('#brainKind').selectOption('procedure');
 assert.equal(await page.locator('#graphLibrary button').count(),2);
 await page.locator('#brainKind').selectOption('');
 await graphView(page,'timeline');
 assert.match(await page.locator('#graphTimeline').textContent(),/First loaded snapshot/);
 await page.locator('#brainGraphLoad').click();
 await waitForDOM('Second snapshot timeline',()=>page.locator('#graphTimeline li').count(),count=>count===2);
 assert.match(await page.locator('#graphTimeline').textContent(),/0 added, 0 changed, 0 removed/);
 await graphView(page,'3d');
 await page.locator('#graphFocus').click();
 assert.equal(await page.locator('#graphFocus').getAttribute('aria-pressed'),'true');
 await page.locator('#graphFocus').click();
 await page.screenshot({path:path.join(out,'neuralmesh-cabin.png'),fullPage:true});

 await page.locator('#graphSources').click();
 await page.locator('#brainResults a').waitFor();
 assert.equal(await page.locator('#brainResults a').getAttribute('href'),'https://example.invalid/source');
 assert.equal(submissions.at(-1).message,'Second Brain: development: Browser MiniLM');
 assert.deepEqual(submissions.at(-1).history,[]);
 await page.locator('#brainScope').selectOption('project');
 await page.locator('#brainProject').fill('Lume');
 await page.locator('#brainQuery').fill('Kiwix');
 await page.locator('#brainSearchForm button').click();
 await page.locator('#brainResults a').waitFor();
 assert.equal(submissions.at(-1).message,'Second Brain: project Lume: Kiwix');
 await page.locator('#graphAsk').click();
 assert.equal(await page.locator('#prompt').inputValue(),'Second Brain: development: Browser MiniLM');
 assert.equal(await page.locator('#mode').inputValue(),'knowledge');
 await page.locator('#new').click();
 await page.locator('#mode').selectOption('auto');
 await page.locator('#prompt').fill('Explain a neural network.');
 await page.locator('#send').click();
 await page.getByText('Synthetic final chat answer.',{exact:true}).waitFor();
 const download=page.waitForEvent('download');
 await page.locator('#export').click();
 assert.equal((await download).suggestedFilename(),'neuralmesh-conversation.json');

 await view(page,'tools');
 await page.locator('#brainRememberForm').evaluate(form=>form.closest('details').open=true);
 await page.locator('#brainMemoryText').fill('A synthetic fixture fact');
 await page.locator('#brainRememberForm button').click();
 await page.getByText(/explicit memory has been committed/).waitFor();
 assert.equal(submissions.at(-1).message,'Second Brain: remember semantic: A synthetic fixture fact');
 await page.locator('#brainCorrectionForm').evaluate(form=>form.closest('details').open=true);
 const episode=randomUUID();
 await page.locator('#correctionId').fill(episode);
 await page.locator('#correctionText').fill('Synthetic correction');
 await page.locator('#brainCorrectionForm button').click();
 await page.getByText('Owner-confirmed lesson saved.',{exact:true}).waitFor();
 assert.equal(submissions.at(-1).message,'Second Brain: correct '+episode+': Synthetic correction');
 await page.locator('#learn').evaluate(button=>button.closest('details').open=true);
 await page.locator('#learn').click();
 await page.locator('#evaluateFeedback').click();
 await page.getByText('Candidate did not pass the improvement gate.',{exact:true}).waitFor();
 assert.equal(submissions.at(-1).message,'Second Brain: learn');
 assert.equal(submissions.at(-1).feedback[0].text,'Explain a neural network.');

 await view(page,'research');
 await page.locator('#scienceForm button').click();
 await page.locator('#scienceResult a').waitFor();
 assert.equal(submissions.at(-1).message,'Science: Mars orbital period');
 await page.locator('#researchRun').click();
 await page.locator('#researchLink').waitFor();
 assert.equal(submissions.at(-1).kind,'distributed-benchmark');
 await page.locator('#meshPilotRun').click();
 await page.locator('#researchLink').waitFor();
 assert.equal(submissions.at(-1).kind,'stage24-pilot');
 await page.locator('#openContext').click();
 assert.equal(await page.locator('#context').isVisible(),true);

 await view(page,'activity');
 await page.locator('#recheckConnection').click();
 await page.getByText('GitHub workflow is reachable',{exact:true}).first().waitFor();
 await page.locator('#refreshProjects').click();
 await page.locator('#projectEvents a').first().waitFor();
 assert.equal(await page.locator('#projectEvents a').count(),3);
 assert.equal(await page.locator('a[href="https://github.com/SouthPaw302/Lume"]').getAttribute('target'),'_blank');
 assert.equal(await page.locator('#webSearch').getAttribute('target'),'_blank');
 assert.equal(await page.locator('a[href="http://127.0.0.1:8765/"]').count(),1);
 await page.locator('#lock').click();
 assert.equal(await page.locator('#brainGraphStatus').textContent(),'No graph loaded.');
 assert.equal(await page.locator('#graphRecordTitle').textContent(),'No record selected');
 assert.equal(await page.locator('#brainResults').textContent(),'');
 assert.equal(await page.locator('#projectEvents li').count(),0);

 const mobile=await newCabin({width:390,height:844});
 await mobile.locator('.systems [data-view-target="brain"]').click();
 await mobile.locator('#brainGraphLoad').click();
 await mobile.locator('#graphLibrary button').first().waitFor();
 assert(await mobile.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
 await mobile.locator('#graphLibrary button').first().click();
 assert.equal(await mobile.locator('#monitorContent').isVisible(),false);
 await mobile.locator('#openInspector').click();
 assert.equal(await mobile.locator('#monitorContent').isVisible(),true);
 assert.notEqual(await mobile.locator('#monitor').evaluate(element=>getComputedStyle(element).position),'fixed');
 await mobile.screenshot({path:path.join(out,'neuralmesh-cabin-mobile.png')});
 await mobile.keyboard.press('Escape');
 assert.equal(await mobile.locator('#monitorContent').isVisible(),false);
 assert.equal(await mobile.locator('#openInspector').evaluate(element=>element===document.activeElement),true);
 const recovery=await newCabin({width:1280,height:800});
 await recovery.locator('#prompt').fill('Synthetic reload test');
 await recovery.locator('#send').click();
 await waitForDOM('in-flight job',()=>recovery.locator('#progress').textContent(),text=>text.includes('1 running'));
 const saved=await recovery.evaluate(()=>JSON.parse(sessionStorage.getItem('neuralmesh-pending-chat')));
 assert.deepEqual(Object.keys(saved).sort(),['id','runId','started']);
 await recovery.reload();
 releaseResumeFixture=true;
 await recovery.locator('#token').fill(owner);
 await recovery.locator('#unlock').click();
 await recovery.getByText('Synthetic final chat answer.').waitFor();
 assert.equal(submissions.filter(body=>body.message==='Synthetic reload test').length,1);
 assert.equal(await recovery.evaluate(()=>sessionStorage.getItem('neuralmesh-pending-chat')),null);
 assert.equal(await page.locator('.research-results li').count(),6);
 await fs.writeFile(path.join(out,'cabin-browser.json'),JSON.stringify({jobReload:true,duplicateDispatch:false,mobileInspectorInFlow:true,focusRestored:true,researchEntries:6},null,2));
 assert.deepEqual(errors,[]);
 console.log('Cabin desktop and mobile: chat, graph views and gestures, project feeds, knowledge tools, research, and session cleanup passed.');
} finally {
 await browser.close();
 await new Promise(resolve=>server.close(resolve));
}
