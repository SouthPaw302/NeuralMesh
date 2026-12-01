import {arithmetic} from './local-arithmetic.mjs';
export function localAnswer(q){
 if(!q||!['auto','math'].includes(q.mode)||q.context?.trim()||q.memory?.length||q.feedback?.length)return null;
 // Strict existing arithmetic grammar only; no generative guesses.
 const exact=arithmetic(q.message);
 if(exact)return {output:exact.answer,role:'arithmetic',qualification:'Exact local arithmetic; no runner'};
 if(q.mode!=='auto'||q.history?.length)return null;
 const s=q.message.trim();
 if(/^(?:hi|hello|hey)[!.?\s]*$/i.test(s))return {output:'Hello. What would you like to explore?',role:'local-greeting',qualification:'Bounded local greeting; no model inference'};
 return null;
}
export function rankLocal(vector,centroids){
 if(!Array.isArray(vector)||vector.length!==384||!vector.every(Number.isFinite)||Math.abs(vector.reduce((a,x)=>a+x*x,0)-1)>.005)throw Error('Invalid semantic vector');
 return Object.entries(centroids).map(([role,c])=>({role,score:c.reduce((s,x,i)=>s+x*vector[i],0)})).sort((a,b)=>b.score-a.score||a.role.localeCompare(b.role));
}
