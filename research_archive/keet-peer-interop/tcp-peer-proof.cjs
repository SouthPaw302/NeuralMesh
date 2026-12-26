const fs=require('node:fs/promises'),path=require('node:path'),net=require('node:net'),crypto=require('node:crypto'),assert=require('node:assert/strict'),cp=require('node:child_process')
const Hypercore=require('hypercore'),Identity=require('keet-identity-key'),DHT=require('hyperdht')
const {performance}=require('node:perf_hooks')
const sha=x=>crypto.createHash('sha256').update(x).digest('hex')
const awaitFile=async p=>{for(let i=0;i<200;i++){try{return JSON.parse(await fs.readFile(p,'utf8'))}catch{await new Promise(r=>setTimeout(r,25))}}throw Error('rendezvous timeout')}
async function atomic(p,obj){await fs.writeFile(p+'.tmp',JSON.stringify(obj));await fs.rename(p+'.tmp',p)}
async function peer(role,base){
 const other=role==='A'?'B':'A', writer=new Hypercore(path.join(base,role,'writer'),{valueEncoding:'json'});await writer.ready()
 const seed=crypto.randomBytes(32), identity=await Identity.from({seed}),dev=DHT.keyPair()
 const proof=await identity.bootstrap(dev.publicKey)
 const sign=record=>({record,proof:Identity.attestData(Buffer.from(JSON.stringify(record)),dev,proof).toString('hex')})
 await atomic(path.join(base,role+'.public.json'),{core:writer.key.toString('hex'),identity:identity.identityPublicKey.toString('hex'),pid:process.pid})
 const peer=await awaitFile(path.join(base,other+'.public.json'))
 assert.notEqual(peer.pid,process.pid)
 const reader=new Hypercore(path.join(base,role,'reader'),Buffer.from(peer.core,'hex'),{valueEncoding:'json'});await reader.ready()
 const verify=packet=>{assert(Identity.verify(Buffer.from(packet.proof,'hex'),Buffer.from(JSON.stringify(packet.record)),{expectedIdentity:Buffer.from(peer.identity,'hex')}));return packet.record}
 let server,socket,protocol
 const connect=s=>{socket=s;s.on('error',e=>console.error('socket',e.message));protocol=writer.replicate(role==='B');reader.replicate(protocol);socket.pipe(protocol).pipe(socket)}
 if(role==='A'){
  server=net.createServer(connect);await new Promise((r,j)=>{server.once('error',j);server.listen(0,'127.0.0.1',r)})
  await atomic(path.join(base,'listen.json'),{port:server.address().port})
  const packet=await reader.get(0); const req=verify(packet)
  assert.equal(req.operation,'NEXUS_TEST_ECHO'); assert.equal(req.sender,'B')
  const reply={sender:'A',request_id:req.id,request_sha256:sha(JSON.stringify(req)),answer:'acknowledged'}
  await writer.append(sign(reply))
  await atomic(path.join(base,'A-result.json'),{pid:process.pid,received_verified:true,reply_sha256:sha(JSON.stringify(reply))})
  await awaitFile(path.join(base,'B-result.json'))
 }else{
  const {port}=await awaitFile(path.join(base,'listen.json'));connect(net.connect({host:'127.0.0.1',port}))
  const req={sender:'B',id:crypto.randomUUID(),operation:'NEXUS_TEST_ECHO',value:'peer-to-peer'}
  await writer.append(sign(req));const reply=verify(await reader.get(0));assert.equal(reply.request_id,req.id);assert.equal(reply.request_sha256,sha(JSON.stringify(req)));assert.equal(reply.answer,'acknowledged')
  await atomic(path.join(base,'B-result.json'),{pid:process.pid,received_verified:true,reply_sha256:sha(JSON.stringify(reply)),request_sha256:reply.request_sha256})
 }
 socket?.destroy();protocol?.destroy();if(server)await new Promise(r=>server.close(r));await reader.close();await writer.close();identity.clear();seed.fill(0);dev.secretKey.fill(0)
}
async function parent(base,out){
 await fs.mkdir(base,{recursive:true});const start=performance.now()
 const workers=['A','B'].map(role=>cp.spawn(process.execPath,[__filename,role,base],{stdio:['ignore','pipe','pipe']}))
 const logs=['',''];workers.forEach((w,i)=>{w.stdout.on('data',x=>logs[i]+=x);w.stderr.on('data',x=>logs[i]+=x)})
 const results=await Promise.all(workers.map(w=>new Promise((r,j)=>{const timer=setTimeout(()=>{w.kill();r({timeout:true})},20000);w.on('exit',code=>{clearTimeout(timer);r({code})});w.on('error',j)})))
 const result={scope:'two independent OS processes, direct IPv4 localhost TCP, Hypercore Noise replication; no DHT or Keet room',worker_exit:results,logs}
 if(results.every(x=>x.code===0)){
  const a=await awaitFile(path.join(base,'A-result.json')),b=await awaitFile(path.join(base,'B-result.json'))
  assert.notEqual(a.pid,b.pid);assert(a.received_verified&&b.received_verified);assert.equal(a.reply_sha256,b.reply_sha256)
  Object.assign(result,{pass:true,exchange_ms:Math.round(performance.now()-start),distinct_processes:true,request_verified:true,reply_verified:true,reply_sha256:a.reply_sha256,request_sha256:b.request_sha256})
 }else{result.pass=false;process.exitCode=1}
 await fs.writeFile(out,JSON.stringify(result,null,2));console.log(JSON.stringify(result,null,2))
}
if(['A','B'].includes(process.argv[2])) peer(process.argv[2],process.argv[3]).catch(e=>{console.error(e);process.exit(1)})
else parent(path.resolve(process.argv[2]||'tcp-state'),path.resolve(process.argv[3]||'tcp-proof.json')).catch(e=>{console.error(e);process.exit(1)})
