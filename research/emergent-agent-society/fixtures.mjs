import assert from 'node:assert/strict';
export function fixtures(seed=1,count=20){
 assert(Number.isInteger(seed)&&seed>=0&&seed<=0xffffffff);
 assert(Number.isInteger(count)&&count>=1&&count<=100);
 let state=seed>>>0;
 const next=()=>{state=(Math.imul(state,1664525)+1013904223)>>>0;return state;};
 return Array.from({length:count},(_,i)=>Object.freeze({id:'p'+i,a:1+next()%99,b:1+next()%99,c:next()%99}));
}
export function prompt(p){return 'Calculate '+p.a+' times '+p.b+' minus '+p.c+'. Return only an integer.';}
export function verify(p,response){
 for(const k of ['a','b','c'])assert(Number.isSafeInteger(p[k])&&p[k]>=0&&p[k]<=99);
 if(typeof response!=='string'||response.length>32||! /^-?\d+$/.test(response.trim()))return false;
 return Number(response.trim())===p.a*p.b-p.c;
}
