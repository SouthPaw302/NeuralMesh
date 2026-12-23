import fs from 'node:fs';
import {createHash} from 'node:crypto';
import {performance} from 'node:perf_hooks';
import {parseVadWeights,SileroVad} from './upstream/src/asr/vad.ts';
const buf=fs.readFileSync(new URL('./upstream/public/vad/silero-vad-v5.bin',import.meta.url));
const arr=buf.buffer.slice(buf.byteOffset,buf.byteOffset+buf.byteLength);
const model=parseVadWeights(arr);
function read(f){const b=fs.readFileSync(new URL('./fixtures/'+f+'.f32',import.meta.url));return new Float32Array(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength));}
const sig1=read('speech'),sig2=read('speech2');
let x=135;const rng=()=>{x=(Math.imul(x,1664525)+1013904223)>>>0;return x/4294967296;};
const shape=(n,fn)=>Float32Array.from({length:n},(_,i)=>fn(i));
const cases=[
 ['silence',shape(16000*3,()=>0),'non-speech'],
 ['pinkish_noise',shape(16000*3,()=>.018*(rng()*2-1)),'non-speech'],
 ['sine_440',shape(16000*3,i=>.06*Math.sin(i*2*Math.PI*440/16000)),'non-speech'],
 ['speech_slt',sig1,'speech'],
 ['speech_rms',sig2,'speech'],
 ['speech_quiet',shape(sig1.length,i=>sig1[i]*.25),'speech'],
 ['speech_plus_noise',shape(sig2.length,i=>sig2[i]+.015*(rng()*2-1)),'speech']
];
const q=(a,p)=>{const b=[...a].sort((x,y)=>x-y);return b[Math.min(b.length-1,Math.floor(b.length*p))];};
const results=[],allTimes=[];
for(const [name,a,label] of cases){const vad=new SileroVad(model);const probs=[],lat=[];for(let i=0;i+512<=a.length;i+=512){const t=performance.now();const p=vad.process(a.subarray(i,i+512));lat.push(performance.now()-t);probs.push(p);}const voiced=probs.filter(p=>p>=.5).length;const peak=Math.max(...probs),ratio=voiced/probs.length;const detected=voiced>=3;const pass=label==='speech'?detected:!detected;allTimes.push(...lat);results.push({name,label,frames:probs.length,voiced,ratio,peak,detected,pass,p50ms:q(lat,.5),p95ms:q(lat,.95)});}
const summary={source:'upstream pinned Jax Silero VAD',weights_sha256:createHash('sha256').update(buf).digest('hex'),threshold:.5,min_voiced_frames:3,synthetic_speech:true,results,p50ms:q(allTimes,.5),p95ms:q(allTimes,.95),passed:results.filter(r=>r.pass).length,total:results.length,limits:'Fixture classification only; not a full conversation or independent ASR quality test.'};
console.log(JSON.stringify(summary,null,2));
