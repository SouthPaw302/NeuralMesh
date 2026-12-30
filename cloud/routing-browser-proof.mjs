import {createServer} from 'node:http';import {readFile} from 'node:fs/promises';import {resolve,extname} from 'node:path';import {randomBytes} from 'node:crypto';import assert from 'node:assert/strict';import {createRequire} from 'node:module';import evidence from '../api/evidence.js';import mesh from '../api/mesh.js';
const {chromium}=createRequire(import.meta.url)('playwright'),root=resolve('cloud/public'),token=randomBytes(32).toString('hex');process.env.NEURALMESH_ACCESS_TOKEN=token;delete process.env.NEURALMESH_GITHUB_TOKEN;delete process.env.NEURALMESH_BRIDGE_KEY;
let posts=0;const errors=[],checks=[];const check=(n,v)=>{assert(v,n);checks.push(n)};
const server=createServer(async(req,res)=>{
 const u=new URL(req.url,'http://localhost');
 if(u.pathname==='/api/mesh'||u.pathname==='/api/evidence'){
  res.status=n=>{res.statusCode=n;return res};res.json=v=>{res.setHeader('Content-Type','application/json');res.end(JSON.stringify(v));return res};
  if(u.pathname==='/api/mesh'&&req.method==='GET'&&u.searchParams.get('health')==='1'){return res.status(req.headers.authorization==='Bearer '+token?200:401).json(req.headers.authorization==='Bearer '+token?{status:'configured',mode:'research'}:{error:'Access denied'})}
  const chunks=[];for await(const x of req)chunks.push(x);req.body=Buffer.concat(chunks).toString();req.query=Object.fromEntries(u.searchParams);posts++;return (u.pathname==='/api/evidence'?evidence:mesh)(req,res);
 }
 const file=resolve(root,'.'+(u.pathname==='/'?'/index.html':u.pathname));if(!file.startsWith(root+'/')){res.writeHead(403);return res.end()}
 try{const b=await readFile(file);res.writeHead(200,{'Content-Type':{'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.webp':'image/webp','.json':'application/json'}[extname(file)]||'application/octet-stream'});res.end(b)}catch{res.writeHead(404);res.end()}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||'/usr/bin/chromium',headless:true,args:['--no-sandbox']});
const page=await browser.newPage({viewport:{width:1360,height:900}});page.on('pageerror',e=>errors.push(e.message));
const nav=async view=>{const b=page.locator('#navigationContent [data-view-target="'+view+'"]');if(!await b.isVisible()){if(!await page.locator('#navigationContent').isVisible())await page.locator('#toggleNav').click();if(!await b.isVisible())await page.locator('#advancedNav summary').click()}await b.click();await page.locator('#view-'+view).waitFor()};
try{
 await page.goto('http://127.0.0.1:'+server.address().port);check('public trace visible while locked',await page.locator('a[href="/trace.html"]').isVisible());check('owner routing inaccessible while locked',!await page.locator('#routingForm').isVisible());
 await page.locator('#token').fill(token);await page.locator('#unlock').click();await page.locator('#view-chat').waitFor();await nav('research');
 check('router controls visible',await page.locator('#routingForm').isVisible());
 await page.locator('#routingStatusCheck').click();await page.locator('#routingResult').getByText(/research_only_native_unconfigured/).waitFor();check('Google status truthful',(await page.locator('#routingResult').innerText()).includes('gemini-helium'));
 await page.locator('#routingInput').fill(JSON.stringify({kind:'deterministic_task',operation:'sum_product',operands:[7,8,-1]}));await page.locator('#routingSubmit').click();await page.locator('#routingStatus').getByText(/complete/).waitFor();check('actual handler arithmetic result',JSON.parse(await page.locator('#routingResult').innerText()).value===55);
 await page.locator('#routingInput').fill(JSON.stringify({kind:'semantic_agreement',sourceIds:['A'],first:{label:'supported',evidence:['A']},second:{label:'contradicted',evidence:['A']}}));await page.locator('#routingSubmit').click();await page.locator('#routingStatus').getByText(/held/).waitFor();check('actual handler agreement withholds mismatch',JSON.parse(await page.locator('#routingResult').innerText()).status==='held');
 const trace=await page.locator('#trace').textContent();check('owner route trace excludes claim and value',trace.includes('held')&&!trace.includes('supported')&&!trace.includes('sourceIds'));
 await page.locator('#routingInput').fill(JSON.stringify({kind:'deterministic_task',operation:'rate',operands:[1,0,2]}));await page.locator('#routingSubmit').click();await page.locator('#routingStatus').getByText(/rejected/).waitFor();check('invalid typed route rejected',JSON.parse(await page.locator('#routingResult').innerText()).status==='rejected');await nav('accounts');await page.locator('#accountsLock').click();check('locking clears request and result',await page.locator('#routingInput').inputValue()===''&&await page.locator('#routingResult').textContent()==='');check('four typed requests, no unexpected handler requests',posts===4);check('no client errors',errors.length===0);console.log(JSON.stringify({passed:checks.length,checks,errors,posts},null,2));
}finally{await browser.close();server.close()}
