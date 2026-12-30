// Owner-scoped, explicit typed execution. Input is data, never code. No remote model calls.
import {performance} from 'node:perf_hooks';
const own=(v,k)=>Object.hasOwn(v,k);
const plain=v=>v!==null&&typeof v==='object'&&!Array.isArray(v)&&(Object.getPrototypeOf(v)===Object.prototype||Object.getPrototypeOf(v)===null);
const exact=(v,ks)=>plain(v)&&Object.keys(v).length===ks.length&&ks.every(k=>own(v,k));
const fail=()=>{throw Error('invalid deterministic contract')};
const check=x=>{if(!x)fail()};
const atom=x=>x===null||typeof x==='boolean'||typeof x==='string'&&x.length<=256||Number.isSafeInteger(x)&&Math.abs(x)<=1e9;
const name=x=>typeof x==='string'&&/^[A-Za-z0-9_.:-]{1,64}$/.test(x)&&!['__proto__','prototype','constructor'].includes(x);
const arr=(x,n)=>{check(Array.isArray(x)&&x.length<=128&&(n===undefined||x.length===n));return x};
const obj=x=>{check(plain(x)&&Object.keys(x).length<=128&&Object.keys(x).every(name));return x};
const integer=x=>{check(Number.isSafeInteger(x)&&Math.abs(x)<=1e7);return BigInt(x)};
const nums=(x,n)=>arr(x,n).map(integer);
const safe=x=>{check(x<=BigInt(Number.MAX_SAFE_INTEGER)&&x>=BigInt(Number.MIN_SAFE_INTEGER));return Number(x)};
const strings=x=>{arr(x);check(x.every(name));return x};
const sorted=x=>[...new Set(x)].sort();
const scalarRecord=x=>{obj(x);check(Object.values(x).every(atom));return x};
function rational(n,d){check(d!==0n);if(d<0n){n=-n;d=-d}let a=n<0n?-n:n,b=d;while(b){[a,b]=[b,a%b]}n/=a;d/=a;let t=d;while(t%2n===0n)t/=2n;while(t%5n===0n)t/=5n;if(t!==1n)return n+'/'+d;if(d===1n)return safe(n);const u=n<0n?-n:n;let r=u%d,frac='';while(r){r*=10n;frac+=String(r/d);r%=d}const text=(n<0n?'-':'')+String(u/d)+'.'+frac;const value=Number(text);return Number.isFinite(value)&&String(value)===text?value:n+'/'+d}
function listRows(x,keys){arr(x);check(x.length>0&&x.every(r=>exact(r,keys)));return x}
export const operations=Object.freeze(['sum_product','rate','modular','discount','iterate','pairs','weighted','remainder','difference','ratio','project','argminmax','sort_ascii','interval','setdiff','all_flags','values','chain','filter_sum','frequency']);
export function solve(op,d){
 check(operations.includes(op));
 switch(op){
 case 'sum_product':{const [a,b,c]=nums(d,3);return safe(a*b+c)}
 case 'rate':case 'ratio':{const [a,b,c]=nums(d,3);return rational(a*c,b)}
 case 'modular':{const [k,r,m,s]=nums(d,4);check(k>0n&&m>0n&&k*m<=100000n&&r>=0n&&r<k&&s>=0n&&s<m);for(let n=1n;n<=k*m;n++)if(n%k===r&&n%m===s)return safe(n);return 'no solution'}
 case 'discount':{const [a,b,c]=nums(d,3);check(b>=0n&&b<=100n&&c>=-100n&&c<=10000n);return rational(a*(100n-b)*(100n+c),10000n)}
 case 'iterate':{let [a,b,c,n]=nums(d,4);check(n>=0n&&n<=15n);for(let i=0n;i<n;i++){a=a*b+c;safe(a)}return safe(a)}
 case 'pairs':{const [a,b,m]=nums(d,3);check(a>0n&&b>0n&&m>0n&&a*b<=100000n);let n=0;for(let i=1n;i<=a;i++)for(let j=1n;j<=b;j++)if((i+j)%m===0n)n++;return n}
 case 'weighted':{const [a,b,w,z]=nums(d,4);check(w>=0n&&z>=0n);return rational(a*w+b*z,w+z)}
 case 'remainder':{const [a,b,c]=nums(d,3);check(c>0n);return safe(((a*b)%c+c)%c)}
 case 'difference':{const [a,b,c]=nums(d,3);return safe(a-b-c)}
 case 'project':{const [r,k]=arr(d,2);scalarRecord(r);obj(k);check(Object.values(k).every(x=>name(x)&&own(r,x)));return Object.fromEntries(Object.entries(k).map(([x,y])=>[x,r[y]]))}
 case 'argminmax':{const rows=listRows(d,['id','v']);check(rows.every(x=>name(x.id)&&Number.isSafeInteger(x.v)&&Math.abs(x.v)<=1e9)&&new Set(rows.map(x=>x.id)).size===rows.length);return [rows.reduce((a,b)=>b.v<a.v?b:a).id,rows.reduce((a,b)=>b.v>a.v?b:a).id]}
 case 'sort_ascii':return [...strings(d)].sort()
 case 'interval':{const [at,r]=arr(d,2);integer(at);obj(r);for(const v of Object.values(r)){nums(v,2);check(v[0]<v[1])}return Object.keys(r).filter(k=>r[k][0]<=at&&at<r[k][1]).sort()}
 case 'setdiff':{const [a,b,c]=arr(d,3).map(strings);return sorted([...a,...b].filter(x=>!c.includes(x)))}
 case 'all_flags':{obj(d);check(Object.values(d).every(v=>Array.isArray(v)&&v.length>0&&v.length<=128&&v.every(x=>typeof x==='boolean')));return Object.keys(d).filter(k=>d[k].every(x=>x===true)).sort()}
 case 'values':{const [r,k]=arr(d,2);scalarRecord(r);strings(k);check(k.every(x=>own(r,x)));return k.map(x=>r[x])}
 case 'chain':{const rows=listRows(d,['seq','prev','digest']);check(rows.every(x=>Number.isSafeInteger(x.seq)&&name(x.prev)&&name(x.digest)));let prev='zero';for(const [i,x] of rows.entries()){if(x.seq!==i+1||x.prev!==prev)return i+1;prev=x.digest}return null}
 case 'filter_sum':{const [min,records]=arr(d,2);integer(min);const rows=listRows(records,['v']);rows.forEach(x=>integer(x.v));return safe(rows.filter(x=>x.v>=min).reduce((n,x)=>n+BigInt(x.v),0n))}
 case 'frequency':{strings(d);return Object.fromEntries(sorted(d).map(x=>[x,d.filter(y=>y===x).length]))}
 default:fail();
 }
}
export function validCandidate(c,v){
 if(!exact(v,['label','evidence'])||typeof v.label!=='string'||!['supported','contradicted','insufficient'].includes(v.label)||!Array.isArray(v.evidence)||v.evidence.length<1||v.evidence.length>c.length)return false;
 if(!v.evidence.every(x=>name(x)&&c.includes(x)))return false;
 return new Set(v.evidence).size===v.evidence.length;
}
export function agreement(ids,a,b){
 if(!validCandidate(ids,a)||!validCandidate(ids,b)||a.label!==b.label)return null;
 const evidence=a.evidence.filter(x=>b.evidence.includes(x)).sort();
 return evidence.length?{label:a.label,evidence}:null;
}
export function routingRequest(q){
 const start=performance.now();
 const finish=(http,body)=>({http,body:{schema:'NM/ROUTING/1',...body,modelCalls:0,runnerDispatches:0,elapsedMs:Math.round((performance.now()-start)*1000)/1000}});
 try{
  check(plain(q)&&Buffer.byteLength(JSON.stringify(q))<=24000);
  if(q.kind==='routing_capabilities'){
   check(exact(q,['kind']));return finish(200,{route:'local',authority:'capability_status',status:'qualified',operations,providers:[{id:'cortex',status:'existing_local_or_runner_path'},{id:'gemini-3.5-flash-lite',status:'research_only_native_unconfigured'},{id:'gemini-helium',status:'research_only_native_unconfigured'}]});
  }
  if(q.kind==='deterministic_task'){
   check(exact(q,['kind','operation','operands']));const value=solve(q.operation,q.operands);
   return finish(200,{route:'deterministic',authority:'exact_typed_computation',status:'complete',value});
  }
  if(q.kind==='semantic_agreement'){
   check(exact(q,['kind','sourceIds','first','second']));strings(q.sourceIds);check(q.sourceIds.length>=1&&q.sourceIds.length<=32&&new Set(q.sourceIds).size===q.sourceIds.length);
   const value=agreement(q.sourceIds,q.first,q.second);
   return finish(200,{route:'agreement',authority:'provisional_only',status:value?'agreed':'held',value});
  }
  fail();
 }catch{return finish(422,{route:'local',authority:'none',status:'rejected',error:'Invalid or unsupported typed routing request'});}
}
export const isRoutingRequest=q=>plain(q)&&(['deterministic_task','semantic_agreement','routing_capabilities'].includes(q.kind)||own(q,'operation')||own(q,'operands')||own(q,'sourceIds'));
