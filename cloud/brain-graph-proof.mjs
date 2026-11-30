import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs/promises';
import {chromium} from 'playwright';
const root=new URL('./public/',import.meta.url),server=http.createServer(async(req,res)=>{
 try{
  const path=new URL(req.url,'http://localhost').pathname;
  if(path==='/api/mesh'){
   res.setHeader('Content-Type','application/json');
   if(req.url.includes('health=1'))return res.end(JSON.stringify({status:'configured'}));
   if(req.method==='POST')return res.end(JSON.stringify({id:'fixture'}));
   return res.end(JSON.stringify({status:'completed',runId:1,answer:{role:'knowledge',output:'Synthetic graph',brainGraph:{nodes:[{id:'a',title:'Fixture architecture',kind:'architecture'},{id:'b',title:'Fixture model',kind:'model'}],edges:[{a:'a',b:'b',relation:'supports'}],coverage:'synthetic fixture'}}}));
  }
  const f=path==='/'?'index.html':path.slice(1);if(!/^[a-z0-9.-]+$/i.test(f))throw Error();
  res.setHeader('Content-Type',f.endsWith('.js')?'text/javascript':f.endsWith('.css')?'text/css':'text/html');
  res.end(await fs.readFile(new URL(f,root)));
 }catch{res.statusCode=404;res.end();}
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));let browser;
try{
 browser=await chromium.launch({headless:true,args:['--no-sandbox']});const page=await browser.newPage({viewport:{width:1280,height:900}});
 await page.addInitScript(()=>{const orig=window.setTimeout;window.setTimeout=(fn,ms,...args)=>orig(fn,ms===8000?10:ms,...args);});
 await page.goto('http://127.0.0.1:'+server.address().port);
 await page.locator('#token').fill('synthetic-token-for-browser-proof');await page.locator('#unlock').click();
 await page.locator('#chat').waitFor({state:'visible'});await page.locator('#brainGraphPanel summary').click();await page.locator('#brainGraphLoad').click();
 await page.waitForFunction(()=>document.getElementById('brainGraphStatus').textContent.includes('2 nodes'));
 const c=page.locator('#brainGraphCanvas');const before=await c.evaluate(x=>x.toDataURL()),b=await c.boundingBox();assert(b&&b.width>0);
 await page.mouse.move(b.x+b.width/2,b.y+b.height/2);await page.mouse.down();await page.mouse.move(b.x+b.width/2+100,b.y+b.height/2+40,{steps:5});await page.mouse.up();
 assert.notEqual(await c.evaluate(x=>x.toDataURL()),before);
 await page.locator('#lock').click();assert.equal(await page.locator('#brainGraphStatus').textContent(),'No graph loaded.');
 console.log('BROWSER_GRAPH_RENDER=true ROTATION=true LOCK_CLEANUP=true (synthetic data, real Chromium)');
}finally{if(browser)await browser.close();server.close();}
