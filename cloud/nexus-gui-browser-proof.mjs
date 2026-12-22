import {createServer} from 'node:http';
import {readFile,mkdir} from 'node:fs/promises';
import {resolve,extname} from 'node:path';
import assert from 'node:assert/strict';
import {randomBytes} from 'node:crypto';
import {createRequire} from 'node:module';
import {handleNexus} from './api/nexus.mjs';
import {NexusRemoteClient} from './lib/nexus-client.mjs';
const {chromium}=createRequire(import.meta.url)('playwright');
const root=resolve('cloud/public'),proof=resolve(process.env.NEXUS_GUI_PROOF_DIR||'outputs/gui-proof');
const auth=randomBytes(32).toString('hex'),headers={'Content-Type':'application/json'};
const errors=[],checks=[];let posts=0,nexusEnabled=true;
const fixture=(res,status,value)=>{res.writeHead(status,headers);res.end(JSON.stringify(value))};
const nativeFactory=()=>new NexusRemoteClient({endpoint:process.env.NEXUS_PROOF_ENDPOINT,principal:'chat',key:process.env.NEXUS_PROOF_KEY,repo:'southpaw302/neuralmesh',role:'chat',loopbackTest:true});
assert(process.env.NEXUS_PROOF_ENDPOINT?.startsWith('http://127.0.0.1:')&&/^[a-f0-9]{64}$/.test(process.env.NEXUS_PROOF_KEY),'Native loopback gateway required');
const server=createServer(async(req,res)=>{
 const u=new URL(req.url,'http://localhost');
 if(u.pathname==='/api/nexus'){
  res.status=n=>{res.statusCode=n;return res};res.json=v=>{res.setHeader('Content-Type','application/json');res.end(JSON.stringify(v))};
  return handleNexus(req,res,{NEURALMESH_ACCESS_TOKEN:auth,NEXUS_REMOTE_ENABLED:nexusEnabled?'1':'0'},nativeFactory);
 }
 if(u.pathname==='/api/mesh'){
  if(req.headers.authorization!=='Bearer '+auth)return fixture(res,401,{error:'Access denied'});
  if(req.method!=='GET'){posts++;return fixture(res,503,{error:'Remote work disabled in local qualification'});}
  return fixture(res,200,{status:'configured',mode:'research'});
 }
 const file=resolve(root,'.'+(u.pathname==='/'?'/index.html':u.pathname));
 if(!file.startsWith(root+'/'))return fixture(res,403,{});
 try{let b=await readFile(file);res.writeHead(200,{'Content-Type':{'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.webp':'image/webp','.wasm':'application/wasm','.json':'application/json'}[extname(file)]||'application/octet-stream'});res.end(b)}catch{res.writeHead(404);res.end()}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));await mkdir(proof,{recursive:true});
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
const page=await browser.newPage({viewport:{width:1440,height:900},acceptDownloads:true});page.on('pageerror',e=>errors.push(e.message));
const check=(name,result)=>{assert(result,name);checks.push(name)};
const nav=async view=>{const button=page.locator('#navigationContent [data-view-target="'+view+'"]');if(!await button.isVisible()){if(!await page.locator('#navigationContent').isVisible())await page.locator('#toggleNav').click();if(!await button.isVisible())await page.locator('#advancedNav summary').click()}await button.click();await page.locator('#view-'+view).waitFor();};
const login=async()=>{await page.locator('#token').fill(auth);await page.locator('#unlock').click();await page.locator('#view-chat').waitFor()};
try {
 await page.goto('http://127.0.0.1:'+server.address().port);
 check('locked on load',await page.locator('#login').isVisible()&&!(await page.locator('#chat').isVisible()));
 await page.locator('#token').fill('invalid');await page.locator('#unlock').click();await page.getByText('Access denied',{exact:true}).waitFor();check('wrong owner token denied',await page.locator('#login').isVisible());
 await login();
 check('four everyday destinations',await page.locator('.primary-nav button').count()===4);
 check('advanced folded',!(await page.locator('#advancedNav').evaluate(e=>e.open)));
 check('console hidden on chat',!(await page.locator('#monitor').isVisible()));
 await page.screenshot({path:proof+'/chat.png'});
 await page.locator('#remember').check();
 await page.locator('#prompt').fill('What is 18 times 24?');await page.locator('#chatExecution').selectOption('local');await page.locator('#mode').selectOption('math');await page.locator('#send').click();
 await page.locator('#messages').getByText('432',{exact:false}).waitFor();
 check('actual local arithmetic', (await page.locator('#messages').innerText()).includes('432'));
 await nav('projects');check('seven project workspaces',await page.locator('.project-tile').count()===7);
 await page.screenshot({path:proof+'/projects.png'});
 await page.locator('.project-tile').filter({hasText:'GodRender'}).click();
 check('GodRender local Studio destination',await page.getByRole('link',{name:'Open GodRender Studio'}).getAttribute('href')==='http://127.0.0.1:8080/');
 await page.locator('#godrender-task').selectOption('Product');await page.locator('#godrender-brief').fill('Copper fragrance bottle');
 let download=page.waitForEvent('download');await page.getByRole('button',{name:'Download brief'}).click();
 const file=await download; const draft=JSON.parse(await readFile(await file.path(),'utf8'));
 check('downloaded explicit unsubmitted draft',draft.task==='Product'&&draft.execution==='not-submitted');
 await page.getByRole('button',{name:'Continue in NeuralMesh'}).click();
 check('same chat history and task draft retained',(await page.locator('#messages').innerText()).includes('432')&&(await page.locator('#prompt').inputValue()).includes('Copper fragrance bottle'));
 await nav('brain');check('search visible first and graph optional',await page.locator('#brainQuery').isVisible()&&!(await page.locator('#brainGraphDisclosure').evaluate(e=>e.open)));
 await page.locator('#brainGraphDisclosure summary').click();check('library default and graph withheld',await page.locator('#graphLibrary').isVisible()&&!(await page.locator('#graphViewport').isVisible()));
 await page.locator('[data-graph-view="2d"]').click();check('map toggle real',await page.locator('#graphViewport').isVisible());
 await page.locator('[data-graph-view="library"]').click();
 await page.screenshot({path:proof+'/knowledge.png'});
 await nav('accounts');check('verified owner session status',await page.locator('#ownerAccountState').innerText().then(x=>x.includes('connected')));
 check('OpenAI requirements truthful',await page.getByText('Not connected.',{exact:true}).isVisible());
 await page.screenshot({path:proof+'/accounts.png'});
 await nav('research');await page.locator('#nexusRefresh').click();await page.locator('#nexusStatus').getByText(/Nexus connected/).waitFor({timeout:8000});
 check('actual authenticated native vault via API and browser',(await page.locator('#nexusModelList').innerText()).includes('integrity verified'));
 nexusEnabled=false;await page.locator('#nexusRefresh').click();await page.locator('#nexusStatus').getByText(/remote Nexus is disabled/).waitFor();check('disabled gateway does not show stale model evidence',await page.locator('#nexusModelList li').count()===0);
 await nav('help'); await page.screenshot({path:proof+'/help.png'});await page.locator('[data-help-prompt]').click();check('help opens real chat and keeps draft',(await page.locator('#prompt').inputValue()).includes('18 times 24'));
 await nav('activity');check('existing diagnostics reachable',await page.locator('#jobTitle').isVisible());await nav('tools');check('existing controls retained',await page.locator('#localEnabled').isVisible());
 await page.reload();await login();check('opt-in browser history restored after reload',(await page.locator('#messages').innerText()).includes('432'));
 await page.setViewportSize({width:390,height:844});await nav('projects');check('mobile no horizontal overflow',await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));await page.screenshot({path:proof+'/mobile.png',fullPage:true});
 await nav('accounts');await page.locator('#accountsLock').click();check('lock clears in-memory chat and project draft',await page.locator('#login').isVisible()&&await page.locator('#prompt').inputValue()===''&&await page.locator('#godrender-brief').inputValue()==='');
 check('no remote job dispatch',posts===0);check('no browser JavaScript errors',errors.length===0);
 console.log(JSON.stringify({passed:checks.length,checks,errors,posts,scope:'Linux Chromium actual UI and local arithmetic; actual signed local Nexus model vault/real GET handler. Mesh health fixture only, no production network calls or OpenAI sign-in.'},null,2));
}finally{await browser.close();server.close()}
