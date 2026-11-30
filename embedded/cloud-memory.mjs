import {rank} from './experiential-memory.mjs';
import {encode} from './cognitive-router.mjs';
const words=s=>new Set(s.toLowerCase().match(/[\p{L}\p{N}]{3,}/gu)??[]);
const stop=new Set(['what','about','remember','recall','tell','have','told','you','the','was','were','are','did','this','that','from','can','could']);
export async function retrieve(memory,query,pipe){if(!memory?.length)return [];const terms=[...words(query)].filter(w=>!stop.has(w));const records=[];for(const m of memory){records.push({content:{id:m.id,text:m.text,vector:await encode(pipe,m.text)}});}const v=await encode(pipe,query),scores=rank({records},v);return scores.map(x=>({...x,text:memory.find(m=>m.id===x.id).text})).filter(x=>{const w=words(x.text);return terms.some(t=>w.has(t))||x.score>=.52;}).slice(0,3);}
