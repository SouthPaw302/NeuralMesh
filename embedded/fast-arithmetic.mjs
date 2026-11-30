// Strict, single-operation integer grammar; never eval or execute user code.
export function arithmetic(message){
 const s=message.trim().replace(/^(?:please\s+)?(?:calculate|compute|what is|evaluate|solve)\s+/i,'').replace(/[?!.]+$/,'').replace(/\.\s*(?:give|return|provide|answer with)\s+(?:only\s+)?(?:the\s+)?(?:numerical\s+)?(?:result|answer|number)(?:\s+only)?[.!]?$/i,'').trim();
 const percent=s.match(/^([+-]?\d{1,12})\s*%\s+of\s+([+-]?\d{1,12})$/i);
 const m=s.match(/^([+-]?\d{1,12})\s*(times|multiplied by|divided by|plus|minus|[+*×/÷−-])\s*([+-]?\d{1,12})$/i);
 if(!m&&!percent)return null;
 let n,d=1n;
 if(percent){n=BigInt(percent[1])*BigInt(percent[2]);d=100n;}
 else {const a=BigInt(m[1]),b=BigInt(m[3]),op=m[2].toLowerCase();
  if(['+','plus'].includes(op))n=a+b;
  else if(['-','−','minus'].includes(op))n=a-b;
  else if(['*','×','times','multiplied by'].includes(op))n=a*b;
  else {if(b===0n)return {answer:'Undefined: division by zero.',operation:'division-by-zero'};n=a;d=b;}
 }
 if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){const t=a%b;a=b;b=t;}n/=a;d/=a;
 const whole=n/d,rem=n%d;
 if(!rem)return {answer:String(whole),operation:'exact-integer'};
 let rest=d;while(rest%2n===0n)rest/=2n;while(rest%5n===0n)rest/=5n;
 if(rest!==1n)return {answer:String(n)+'/'+String(d),operation:'exact-fraction'};
 const sign=n<0n?'-':'',u=n<0n?-n:n;let frac='',v=u%d;
 while(v){v*=10n;frac+=String(v/d);v%=d;}
 return {answer:sign+String(u/d)+'.'+frac,operation:'exact-decimal'};
}
