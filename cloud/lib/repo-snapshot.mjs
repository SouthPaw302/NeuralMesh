// Verify a single Git tree without checking out, logging or executing target repository content.
import {createCipheriv,createDecipheriv,createHmac,createHash,randomBytes} from 'node:crypto';
import {deflateRawSync,inflateRawSync} from 'node:zlib';

const oid = /^[a-f0-9]{40}$/;
function check(ok) { if(!ok) throw Error('snapshot rejected'); }
function key(secret) {
  check(typeof secret==='string' && /^[a-fA-F0-9]{64}$/.test(secret));
  return createHmac('sha256',Buffer.from(secret,'hex')).update('mesh.repo-snapshot.v1').digest();
}
export function label(secret,full,base) {
  return createHmac('sha256',key(secret)).update(full+':'+base).digest('hex').slice(0,32);
}
export function prepare(secret,full,base,tree) {
  check(tree.truncated===false && oid.test(tree.sha) && Array.isArray(tree.tree));
  const id=label(secret,full,base);
  const plain=Buffer.from(JSON.stringify({hash:tree.sha,rows:tree.tree.map(x=>[x.mode,x.path,x.sha])}));
  check(plain.length<=1048576);
  const iv=randomBytes(12);
  const enc=createCipheriv('aes-256-gcm',key(secret),iv);
  enc.setAAD(Buffer.from(id));
  const data=Buffer.concat([enc.update(deflateRawSync(plain)),enc.final()]);
  const capsule=Buffer.concat([iv,enc.getAuthTag(),data]).toString('base64url');
  check(capsule.length<=60000);
  return {id,capsule};
}
export function verify(secret,id,capsule) {
  check(/^[a-f0-9]{32}$/.test(id) && typeof capsule==='string' && capsule.length<=60000);
  const bytes=Buffer.from(capsule,'base64url');
  const dec=createDecipheriv('aes-256-gcm',key(secret),bytes.subarray(0,12));
  dec.setAAD(Buffer.from(id));
  dec.setAuthTag(bytes.subarray(12,28));
  const {hash,rows}=JSON.parse(inflateRawSync(Buffer.concat([dec.update(bytes.subarray(28)),dec.final()]),
    {maxOutputLength:1048576}).toString('utf8'));
  const seen=new Set(), parts=[];
  for(const [mode,path,sha] of rows){
    check(['040000','100644','100755','120000','160000'].includes(mode) && oid.test(sha));
    check(typeof path==='string' && path.length && !/[\/\0]/.test(path) && path!=='.' &&
      path!=='..' && !seen.has(path));
    seen.add(path);
    parts.push(Buffer.from(mode.replace(/^0/,'')+' '+path+'\0'),Buffer.from(sha,'hex'));
  }
  const buf=Buffer.concat(parts);
  check(createHash('sha1').update('tree '+buf.length+'\0').update(buf).digest('hex')===hash);
}
