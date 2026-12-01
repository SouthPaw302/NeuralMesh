import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
// The build copies the original arithmetic engine byte-for-byte.
await fs.copyFile(new URL('../embedded/fast-arithmetic.mjs',import.meta.url),new URL('./public/local-arithmetic.mjs',import.meta.url));
const {localAnswer,rankLocal}=await import('./public/browser-policy.mjs');
const q=(message,over={})=>({message,mode:'auto',context:'',memory:[],feedback:[],history:[],...over});
test('local exact operations reuse original deterministic engine',()=>{
 assert.equal(localAnswer(q('What is 18 times 24?')).output,'432');
 assert.equal(localAnswer(q('What is 1 divided by 3?')).output,'1/3');
 assert.equal(localAnswer(q('hello')).role,'local-greeting');
});
test('substantive, context, memory and explicit specialist tasks preserve remote execution',()=>{
 for(const x of [q('Explain neural networks'),q('hello',{history:[{role:'user',content:'prior'}]}),q('What is 2+3?',{memory:[{}]}),q('What is 2+3?',{context:'source'}),q('What is 2+3?',{feedback:[{}]}),q('What is 2+3?',{mode:'coding'}),q('Second Brain: search')])assert.equal(localAnswer(x),null);
});
test('local learned ranking requires normalized 384-dimensional vector',()=>{
 const v=Array.from({length:384},(_,i)=>i===0?1:0),w=Array.from({length:384},(_,i)=>i===1?1:0);
 assert.equal(rankLocal(v,{coding:w,generation:v})[0].role,'generation');
 assert.throws(()=>rankLocal([1],{generation:v}));
});
