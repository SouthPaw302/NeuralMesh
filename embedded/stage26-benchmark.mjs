import fs from 'node:fs';
import assert from 'node:assert/strict';
import {formalProblem,verifyFormalAnswer} from './mesh-chat-formal.mjs';
const suite=JSON.parse(fs.readFileSync(new URL('../research_archive/stage26/benchmark-suite.json',import.meta.url),'utf8'));
export const scorerVersion='stage26-bounded-semantic-v3';
export function benchmarkCase(id){const f=suite.cases.find(x=>x.id===id);assert(f,'unknown public benchmark case');return f;}
// Domain-specific complete-answer grammars, not substring matching or an LLM judge.
// Unknown formulations fail closed. Same scorer for independent and assisted output.
// Expected strings remain reference examples, not generation inputs.
function normalize(text){
 let s=String(text??'').normalize('NFKC').replace(/[‘’]/g,"'").trim().toLowerCase();
 // Permit only whole-answer bold wrapping, not arbitrary markup or hidden text.
 if(s.startsWith('**')&&s.endsWith('**'))s=s.slice(2,-2).trim();
 if(s.length>240||/[\r\n*`<>!?;]/.test(s))return null;
 s=s.replace(/\s+/g,' ').replace(/\.$/,'').trim();
 return s||null;
}
function exactDecimal(value,expectedNumerator,expectedScale){
 if(!/^(?:\d{1,4}(?:\.\d{1,8})?|\.\d{1,8})$/.test(value))return false;
 const [whole,frac='']=value.split('.');
 return BigInt((whole||'0')+frac)*BigInt(expectedScale)===BigInt(expectedNumerator)*10n**BigInt(frac.length);
}
export function benchmarkScore(f,text){
 const formal=typeof f.prompt==='string'?formalProblem(f.prompt):null;
 if(formal)return verifyFormalAnswer(formal,text);
 const s=normalize(text);
 if(!s)return false;
 switch(f.id){
  case 'surgeon':{
   const relation="(?:(?:the (?:injured )?boy's|his) (?:other )?(?:legal )?(?:father|dad)|(?:a|the) (?:legal )?father (?:of the (?:injured )?boy|of him)|one of (?:the (?:injured )?boy's|his) (?:two )?(?:legal )?fathers|(?:the (?:injured )?boy's|his) legal parent)";
   return new RegExp("^(?:the surgeon (?:is|is also) "+relation+"|"+relation+" is the surgeon)$").test(s);
  }
  case 'bakery':{
   const count="(?:10|ten) loaves?(?: of bread)?";
   return new RegExp("^(?:(?:there (?:are|remain) )?"+count+"(?: (?:remain(?:ing)?|are left|left|are remaining))?|(?:the baker|the bakery|he|she) has "+count+"(?: (?:left|remaining))?|"+count+" (?:are|remain) in (?:the )?(?:bakery|inventory))$").test(s);
  }
  case 'shifts':{
   const lead="(?:(?:the (?:shift |work |correct )?(?:order|sequence|schedule) (?:is|would be)|the shifts are|the workers (?:work|are scheduled) in (?:the )?(?:order|sequence))\\s*:?\\s*|(?:shift order|order|schedule|sequence):\\s*)?";
   const sep="(?:\\s*,\\s*(?:and\\s+)?|\\s*(?:→|->|>)\\s*|\\s+then\\s+|\\s+and\\s+)";
   return new RegExp("^"+lead+"a"+sep+"b"+sep+"d"+sep+"c(?: in that order)?$").test(s)||/^a (?:works |is )?first, b (?:works |is )?second, d (?:works |is )?third, (?:and )?c (?:works |is )?fourth$/.test(s);
  }
  case 'storage':
   return /^(?:tier c|(?:the (?:encrypted(?: and urgent)? |urgent(?: and encrypted)? )?file|it) (?:goes|should go|must go|belongs|is assigned|is sent|is routed|should be sent|should be assigned|must be routed) to tier c|(?:the (?:encrypted(?: and urgent)? |urgent(?: and encrypted)? )?file|it) (?:is|should be|must be|will be) stored in tier c|tier c (?:receives|should receive|will receive|must receive) (?:the (?:encrypted(?: and urgent)? |urgent(?: and encrypted)? )?file|it)|the (?:correct |destination |storage )?tier is (?:tier )?c)$/.test(s);
  case 'bat':{
   const lead="(?:(?:the ball(?:'s (?:price|cost))?|the (?:price|cost) of the ball)(?: (?:including|with|after) (?:sales )?tax)? (?:is|costs|equals|would be|comes to)\\s+)?";
   const end="(?: (?:including|with|after) (?:sales )?tax)?";
   const m=s.match(new RegExp("^"+lead+"(?:\\$\\s*([0-9.]+)|([0-9.]+)\\s+(dollars?|cents?)|([0-9.]+)\\s*¢)"+end+"$"));
   if(!m)return false;
   const value=m[1]??m[2]??m[4];
   const cents=m[4]!==undefined||m[3]?.startsWith('cent');
   return exactDecimal(value,cents?55:55,cents?10:1000);
  }
  default:return false;
 }
}
