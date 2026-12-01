// Bounded, historical experiences; never automatic factual or training labels.
import {validateReflection} from './reflection-contract.mjs';
export const journalName='neuralmesh-experience-v1';
export const uuid=s=>typeof s==='string'&&/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(s);
const roles='arithmetic local-greeting generation translation sentiment entities math coding reasoning embedding knowledge identity memory-write memory-read unverified-event logic auto'.split(' ');
const secret=/(?:-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:gh[pousr]_[A-Za-z0-9_]{16,}|github_pat_[A-Za-z0-9_]{16,}|sk-(?:proj-)?[A-Za-z0-9_-]{16,}|AIza[A-Za-z0-9_-]{30,}|AKIA[A-Z0-9]{16}|xox[baprs]-[A-Za-z0-9-]{12,})\b|(?:authorization\s*:\s*bearer|bearer\s+[A-Za-z0-9._~+/-]{16,}|(?:password|passwd|secret|api[_ -]?key|access[_ -]?token|private[_ -]?key|client[_ -]?secret|session[_ -]?cookie)\s*(?:=|:)\s*\S+)|\b(?:[a-f0-9]{48,}|[A-Za-z0-9_-]{80,})\b)/i;
const mask='[Credential-like material omitted]';
export function validateExperience(x){
 if(!x||!['answer,id,occurredAt,origin,question,role,schema,status','answer,id,occurredAt,origin,question,reflection,role,schema,status'].includes(Object.keys(x).sort().join(','))||x.schema!=='neuralmesh-experience-v1'||!uuid(x.id)||!Number.isSafeInteger(x.occurredAt)||x.occurredAt<946684800000||x.occurredAt>Date.now()+86400000||!['browser','runner','mesh'].includes(x.origin)||!roles.includes(x.role)||!['completed','rejected','error','redacted'].includes(x.status)||typeof x.question!=='string'||!x.question.trim()||x.question.length>2000||typeof x.answer!=='string'||x.answer.length>5000||secret.test(x.question)||secret.test(x.answer)||(x.status==='redacted'&&(x.question!==mask||x.answer!==mask)))throw Error('Invalid experience');
 if(x.reflection!==undefined){if(x.origin!=='mesh')throw Error('Invalid reflection origin');validateReflection(x.reflection);}
 return x;
}
export function makeExperience(q,result,origin){
 if(q.recordExperience===false)return null;
 const question=String(q.message??'').trim(),o=result.output;
 const fromSources=(result.role!=='arithmetic'&&Boolean(q.context?.trim()))||result.recalled>0;
 const answer=result.role==='embedding'?'[Semantic embedding produced; raw vector omitted.]':result.brainGraph?'[Private knowledge graph rendered; graph content omitted.]':result.error?'[Execution reported an error.]':fromSources?'[Answer based on supplied or retrieved sources; text omitted.]':typeof o==='string'?o:Array.isArray(o)&&typeof(o[0]?.generated_text??o[0]?.translation_text)==='string'?(o[0].generated_text??o[0].translation_text):typeof o?.answer==='string'?o.answer:JSON.stringify(o??null);
 const redacted=secret.test(question)||secret.test(answer);
 return validateExperience({schema:'neuralmesh-experience-v1',id:q.id,occurredAt:q.issued,origin,role:roles.includes(result.role)?result.role:'auto',status:redacted?'redacted':result.error?'error':result.quality?.length?'rejected':'completed',question:redacted?mask:question.slice(0,2000),answer:redacted?mask:answer.slice(0,5000),...(!redacted&&origin==='mesh'&&result.reflection?{reflection:result.reflection}:{})});
}
