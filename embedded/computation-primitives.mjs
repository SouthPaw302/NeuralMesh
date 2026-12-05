// Recovered Stage 9 receipt integrity and Stage 13 integer grammar.
// Preserve legacy JSON serialization and digests exactly. A digest binds bytes,
// not factual truth or authenticity; authenticated transport is separate.
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
export const hash=x=>crypto.createHash('sha256').update(typeof x==='string'?x:JSON.stringify(x)).digest('hex');
export const wrap=p=>({payload:p,sha256:hash(p)});
export function unwrap(w){assert.equal(w.sha256,hash(w.payload));return w.payload;}

// Evaluate a tiny, integer-only arithmetic grammar. Never evaluate Python or JS.
export function arithmetic(s){
 s=s.trim().replace(/^```(?:python)?\s*([\s\S]*?)\s*```$/i,'$1').trim();
 assert(s.length<=120&&/^[0-9\s()+*\-]+$/.test(s),'expression outside arithmetic grammar');
 const tokens=s.match(/\d+|[()+*\-]/g)??[];assert(tokens.length<=40);
 let i=0;
 function atom(){const t=tokens[i++];if(t==='('){const v=expr();assert.equal(tokens[i++],')');return v;}assert(/^\d+$/.test(t??''));const n=Number(t);assert(Number.isSafeInteger(n)&&n<=1000000000);return n;}
 function product(){let n=atom();while(tokens[i]==='*'){i++;n*=atom();assert(Number.isSafeInteger(n));}return n;}
 function expr(){let n=product();while(tokens[i]==='+'||tokens[i]==='-'){const op=tokens[i++],r=product();n=op==='+'?n+r:n-r;assert(Number.isSafeInteger(n));}return n;}
 const n=expr();assert.equal(i,tokens.length);return n;
}
