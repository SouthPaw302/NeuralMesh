import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync,rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { randomBytes } from 'node:crypto';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import { InMemoryTransport } from '@modelcontextprotocol/sdk/inMemory.js';
import { Mailbox } from './mailbox.mjs';
import { startBridge,makeMcp } from './server.mjs';
const root=mkdtempSync(join(tmpdir(),'nexus-bridge-'));
const db=join(root,'mail.sqlite');
const tokens=Object.fromEntries(['atlas','gemi','nexus'].map(a=>[a,randomBytes(32).toString('hex')]));
let box=new Mailbox(db),server;
let clients=[],mcpServers=[],mode;
async function connect(actor) {
  const c=new Client({name:'synthetic-'+actor,version:'1.0.0'});
  if(mode==='http')await c.connect(new StreamableHTTPClientTransport(new URL('http://127.0.0.1:'+server.address().port+'/mcp'),{requestInit:{headers:{Authorization:'Bearer '+tokens[actor]}}}));
  else {const [ct,st]=InMemoryTransport.createLinkedPair();const m=makeMcp(box,actor);await m.connect(st);await c.connect(ct);mcpServers.push(m);}
  clients.push(c);return c;
}
async function call(c,name,args={}){const r=await c.callTool({name,arguments:args});if(r.isError)throw Error(r.content[0].text);return r.structuredContent;}
async function stop(){await Promise.all(clients.map(c=>c.close()));await Promise.all(mcpServers.map(c=>c.close()));clients=[];mcpServers=[];if(server){server.closeAllConnections();await new Promise(r=>server.close(r));server=null;}box.close();}
test('independent agent MCP sessions, persistence and authorization',async t=>{
 try {server=await startBridge({box,tokens});mode='http';}catch(e){if(!['EPERM','EACCES'].includes(e.code))throw e;mode='sdk-inmemory';}
 t.diagnostic('transport: '+mode);
 try {
  const a=await connect('atlas'),g=await connect('gemi'),n=await connect('nexus');
  await t.test('discovery and authenticated heartbeat',async()=>{assert.equal((await a.listTools()).tools.length,5);assert.equal((await call(g,'heartbeat')).actor,'gemi');});
  if(mode==='http')await t.test('unauthenticated and invalid credentials rejected',async()=>{let u='http://127.0.0.1:'+server.address().port+'/mcp';assert.equal((await fetch(u,{method:'POST'})).status,401);assert.equal((await fetch(u,{method:'POST',headers:{Authorization:'Bearer wrong'}})).status,401);});
  const msg={recipient:'gemi',nonce:'synthetic-001',body:'Synthetic message from Atlas'};
  let first;
  await t.test('send and receipt only stored',async()=>{first=await call(a,'send_message',msg);assert.equal(first.state,'stored');assert.equal(first.sender,'atlas');});
  await t.test('deduplicate retry and reject altered payload',async()=>{assert.equal((await call(a,'send_message',msg)).id,first.id);await assert.rejects(call(a,'send_message',{...msg,body:'different'}),/conflict/);});
  await t.test('recipient-only inbox and receipt',async()=>{assert.equal((await call(g,'read_inbox')).messages[0].body,msg.body);assert.equal((await call(n,'read_inbox')).messages.length,0);await assert.rejects(call(n,'message_receipt',{id:first.id}),/not found/);await assert.rejects(call(n,'acknowledge',{id:first.id}),/not found/);});
  await t.test('acknowledge and verify sender sees it',async()=>{let x=await call(g,'acknowledge',{id:first.id});assert.equal(x.state,'acknowledged');assert.equal((await call(a,'message_receipt',{id:first.id})).acknowledged_at,x.acknowledged_at);assert.equal((await call(g,'acknowledge',{id:first.id})).acknowledged_at,x.acknowledged_at);});
  let reply;
  await t.test('reverse reply with lineage',async()=>{reply=await call(g,'send_message',{recipient:'atlas',nonce:'synthetic-reply',body:'Synthetic reply from Gemi',reply_to:first.id});assert.equal((await call(a,'read_inbox')).messages[0].reply_to,first.id);await assert.rejects(call(n,'send_message',{recipient:'atlas',nonce:'wrong-lineage',body:'no',reply_to:first.id}),/lineage/);});
  await t.test('cursor and schema validation',async()=>{let r=await call(a,'read_inbox');assert.equal((await call(a,'read_inbox',{after:r.next_cursor})).messages.length,0);await assert.rejects(call(a,'send_message',{...msg,sender:'gemi'}));await assert.rejects(call(a,'send_message',{...msg,recipient:'outsider'}));});
  await t.test('restart retains exact receipt and content',async()=>{await stop();box=new Mailbox(db);if(mode==='http')server=await startBridge({box,tokens});let a2=await connect('atlas');assert.equal((await call(a2,'message_receipt',{id:first.id})).state,'acknowledged');assert.equal((await call(a2,'read_inbox')).messages[0].id,reply.id);});
 }finally{await stop();rmSync(root,{recursive:true,force:true});}
});
