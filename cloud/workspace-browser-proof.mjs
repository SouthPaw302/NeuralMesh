import {createRequire} from 'node:module'; const {chromium}=createRequire(import.meta.url)('playwright');
import {createServer} from 'node:http';
import {readFile,mkdir} from 'node:fs/promises';
import {resolve,extname} from 'node:path';
import assert from 'node:assert/strict';
const root=resolve('cloud/public'),proof=resolve(process.env.NEXUS_PROOF_DIR||'workspace-proof'),errors=[],checks=[];let posts=0;
const server=createServer(async(req,res)=>{
 let u=new URL(req.url,'http://localhost');
 if(u.pathname==='/api/mesh'){
  if(req.method==='POST'){posts++;res.writeHead(500,{'Content-Type':'application/json'});res.end(JSON.stringify({error:'Fixture prohibits remote POST'}));return}
  res.writeHead(200,{'Content-Type':'application/json'});res.end(JSON.stringify({ok:true}));return
 }
 let file=resolve(root,'.'+(u.pathname==='/'?'/index.html':u.pathname));
 if(!file.startsWith(root+'/')){res.writeHead(403);res.end();return}
 try{let b=await readFile(file);res.writeHead(200,{'Content-Type':{'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.webp':'image/webp'}[extname(file)]||'application/octet-stream'});res.end(b)}catch{res.writeHead(404);res.end()}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
await mkdir(proof,{recursive:true});
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH || undefined,headless:true,args:['--no-sandbox']});
const page=await browser.newPage({viewport:{width:1440,height:900},acceptDownloads:true});page.on('pageerror',e=>errors.push(e.message));
const check=(name,result)=>{assert(result,name);checks.push(name)};
try{
 await page.goto('http://127.0.0.1:'+server.address().port);
 check('locked on load',await page.locator('#login').isVisible()&&!(await page.locator('#chat').isVisible()));
 await page.locator('#token').fill('fixture-not-real');await page.locator('#unlock').click();await page.locator('#view-chat').waitFor();
 check('existing login and chat mounted',await page.locator('#prompt').isVisible());
 await page.screenshot({path:proof+'/chat.png'});
 await page.locator('.nav-item[data-view-target=projects]').click();
 check('eight workspaces',await page.locator('.project-tile').count()===8);
 await page.screenshot({path:proof+'/projects.png'});
 await page.locator('.nav-item[data-view-target=godrender]').click();
 check('native GodRender studio link',await page.getByRole('link',{name:'Open GodRender Studio'}).getAttribute('href')==='http://127.0.0.1:8080/');
 await page.locator('#godrender-task').selectOption('Product');await page.locator('#godrender-brief').fill('Copper fragrance bottle');
 await page.getByRole('button',{name:'Create layout proof'}).click();
 check('real rendered canvas',await page.locator('#godrender-surface canvas').evaluate(c=>!c.hidden&&c.getContext('2d').getImageData(0,0,c.width,c.height).data.some(x=>x!==0)));
 let event=page.waitForEvent('download');await page.getByRole('button',{name:'Download PNG'}).click();let png=await event;await png.saveAs(proof+'/layout.png');check('PNG download',png.suggestedFilename()==='product-layout-proof.png');
 event=page.waitForEvent('download');await page.getByRole('button',{name:'Download brief'}).click();let brief=await event;const path=await brief.path();let j=JSON.parse(await readFile(path,'utf8'));check('draft not submitted',j.task==='Product'&&j.state==='draft'&&j.execution==='not-submitted');
 await page.screenshot({path:proof+'/godrender.png'});
 await page.getByRole('button',{name:'Continue in NeuralMesh'}).click();check('same chat draft receives task', (await page.locator('#prompt').inputValue()).includes('Copper fragrance bottle'));
 await page.locator('#prompt').fill('What is 18 times 24?');await page.locator('#chatExecution').selectOption('local');await page.locator('#mode').selectOption('math');await page.locator('#send').click();await page.locator('#messages').getByText('432',{exact:false}).waitFor();check('actual existing local chat arithmetic',await page.locator('#messages').innerText().then(x=>x.includes('432')));
 await page.locator('.nav-item[data-view-target=libertydj]').click();check('native DJ app destination',await page.getByRole('link',{name:'Open LibertyDJ'}).getAttribute('href')==='https://liberty-dj.vercel.app/');
 event=page.waitForEvent('download');await page.getByRole('button',{name:'Download WAV'}).click();let wav=await event;let bytes=await readFile(await wav.path());check('real PCM wave fixture',bytes.toString('ascii',0,4)==='RIFF'&&bytes.length===64044);
 await page.locator('#dockPrompt').fill('Follow up about the mix');await page.locator('#ecosystemDock button[type=submit]').click();
 check('persistent conversation and dock', (await page.locator('#messages').innerText()).includes('432')&&(await page.locator('#prompt').inputValue()).includes('Follow up'));
 for(const id of ['origo','earth','possibly','alchul','lume','nexus','brain','research','activity','tools']){
   await page.locator('.nav-item[data-view-target='+id+']').click();check('reachable '+id,await page.locator('#view-'+id).isVisible())
 }
 await page.locator('.nav-item[data-view-target=nexus]').click();check('model evidence visible',await page.getByText('11/20',{exact:true}).isVisible());
 await page.setViewportSize({width:390,height:844});await page.locator('#view-nexus').waitFor();
 check('mobile no document overflow',await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));await page.screenshot({path:proof+'/mobile.png',fullPage:true});
 await page.locator('#toggleNav').click();if(!(await page.locator('#lock').isVisible()))await page.locator('#toggleNav').click();await page.locator('#lock').click();
 check('lock clears project and chat drafts',await page.locator('#godrender-brief').inputValue()===''&&await page.locator('#prompt').inputValue()===''&&await page.locator('#login').isVisible());
 check('no remote job dispatch',posts===0);check('no JavaScript page errors',errors.length===0);
 console.log(JSON.stringify({passed:checks.length,checks,errors,posts,scope:'Headless Chromium, genuine UI and local runtime; fixture authenticated health only; no production network calls'},null,2))
}finally{await browser.close();server.close()}
