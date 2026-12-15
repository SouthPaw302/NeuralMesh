// Strict whole-request formalizer; unknown constraints abstain. No fixture IDs, model code or reference answers.
function cleanPrompt(s){
 if(typeof s!=='string'||s.length>1600||/[\r\n`<>]/.test(s))return null;
 return s.normalize('NFKC').replace(/[‘’]/g,"'").replace(/\s+/g,' ').trim()
  .replace(/^(?:please )?(?:determine the (?:schedule|order) under these constraints|solve under these rules|analyze these rules in order|solve (?:this )?[a-z -]{1,80} under these rules):\s*/i,'')
  .replace(/\s+(?:reply|answer|respond) (?:with|in) one (?:complete )?sentence only\.$/i,'');
}

function normalizeAnswer(t){
 if(typeof t!=='string'||t.length>350||/[\r\n`<!?;]/.test(t))return null;
 let s=t.normalize('NFKC').replace(/[‘’]/g,"'").trim().toLowerCase();
 if(s.startsWith('**')&&s.endsWith('**'))s=s.slice(2,-2).trim();
 if(s.includes('*'))return null;
 return s.replace(/\s+/g,' ').replace(/\.$/,'').trim();
}

function parseSchedule(s){
 const m=s.match(/^([A-Za-z][A-Za-z0-9]*(?:,\s*[A-Za-z][A-Za-z0-9]*)*(?:,?\s+and\s+[A-Za-z][A-Za-z0-9]*)) each (?:work|occupy|take) exactly one of (two|three|four|five|six|seven|eight|[2-8]) consecutive (?:shifts|slots|positions)\.\s+(.+?)\.\s+(?:give|state|provide|determine|what is) the (?:correct |shift )?(?:order|schedule|sequence)(?: in one (?:complete )?sentence only)?[.?]$/i);
 if(!m)return null;
 const names=m[1].split(/,\s*(?:and\s+)?|\s+and\s+/i).map(v=>v.trim());
 const n=({two:2,three:3,four:4,five:5,six:6,seven:7,eight:8})[m[2].toLowerCase()]??Number(m[2]);
 const ids=names.map(v=>v.toLowerCase()),constraints=[];
 if(names.length!==n||new Set(ids).size!==n)return null;
 for(const clause of m[3].split(/\.\s+/)){
  const c=clause.match(/^([A-Za-z][A-Za-z0-9]*) (?:works|is|comes|occurs|takes place) (?:(first|second|third|fourth|fifth|sixth|seventh|eighth|last)|(?:(immediately)\s+)?(before|after) ([A-Za-z][A-Za-z0-9]*))$/i);
  if(!c)return null;
  const a=ids.indexOf(c[1].toLowerCase());if(a<0)return null;
  if(c[2]){
   const pos=c[2].toLowerCase()==='last'?n-1:['first','second','third','fourth','fifth','sixth','seventh','eighth'].indexOf(c[2].toLowerCase());
   if(pos>=n)return null;constraints.push({a,op:'position',pos});
  }else{
   const b=ids.indexOf(c[5].toLowerCase());if(b<0)return null;
   constraints.push({a,b,op:c[4].toLowerCase(),adjacent:!!c[3]});
  }
 }
 const solutions=[];
 function visit(order){
  if(solutions.length>=2)return;
  if(order.length===n){
   const pos=Array(n);order.forEach((v,i)=>pos[v]=i);
   if(constraints.every(c=>c.op==='position'?pos[c.a]===c.pos:c.op==='before'?(c.adjacent?pos[c.b]-pos[c.a]===1:pos[c.a]<pos[c.b]):(c.adjacent?pos[c.a]-pos[c.b]===1:pos[c.a]>pos[c.b])))solutions.push(order);
   return;
  }
  for(let i=0;i<n;i++)if(!order.includes(i))visit([...order,i]);
 }
 visit([]);
 const status=solutions.length===1?'unique':solutions.length===0?'inconsistent':'ambiguous';
 const value=solutions.length===1?solutions[0].map(i=>names[i]):null;
 return {domain:'schedule',status,value,names,constraints,answer:value?'The order is '+value.join(', ')+'.':status==='inconsistent'?'No ordering satisfies all the constraints.':'More than one ordering satisfies the constraints.'};
}

function parseInventory(s){
 const m=s.match(/^(?:a|an|the) ([a-z]+) (baked|made|produced|bought|received|had|started with) (\d{1,6}) ([a-z]+), (.+?)\.\s+(.+)$/i);
 if(!m)return null;
 const actor=m[1].toLowerCase(),unit=m[4].toLowerCase(),start=Number(m[3]),ops=[];
 for(let step of m[5].split(/,\s*|\s+and\s+/i).filter(Boolean)){
  step=step.replace(/^and\s+/i,'');
  const t=step.match(/^(sold|gave away|used|removed|lost|baked|made|produced|bought|received|added) (\d{1,6})(?: (more|[a-z]+))?(?: more)?$/i);
  if(!t||t[3]&&!['more',unit].includes(t[3].toLowerCase()))return null;
  ops.push({verb:t[1].toLowerCase(),amount:Number(t[2]),sign:/^(sold|gave away|used|removed|lost)$/i.test(t[1])?-1:1});
 }
 if(!ops.length||ops.length>8)return null;
 let q=m[6].match(/^How many ([a-z]+) (?:remain|are left|are remaining)\?$/i);
 if(!q){
  const d=m[6].match(/^A ([a-z]+) holding (\d{1,6}) ([a-z]+) broke\. ([a-z]+) and ([a-z]+) do not affect ([a-z]+) inventory\. (How many ([a-z]+) (?:remain|are left|are remaining)\?)$/i);
  if(!d)return null;
  const plural=x=>x.endsWith('s')?x:x+'s';
  if(d[3].toLowerCase()===unit||d[1].toLowerCase()===unit||plural(d[1].toLowerCase())!==d[5].toLowerCase()||d[3].toLowerCase()!==d[4].toLowerCase())return null;
  if(![unit,unit.replace(/s$/,''),...(unit==='loaves'?['bread']:[])].includes(d[6].toLowerCase()))return null;
  q=[d[7],d[8]];
 }
 if(q[1].toLowerCase()!==unit)return null;
 let total=start;const ledger=[start];
 for(const op of ops){total+=op.sign*op.amount;if(total<0)return null;ledger.push(total);}
 return {domain:'inventory',status:'unique',actor,unit,start,ops,ledger,value:total,answer:'The '+actor+' has '+total+' '+unit+' remaining.'};
}

function centsOf(s){const m=s.match(/^(\d{1,6})(?:\.(\d{1,2}))?$/);return m?BigInt(m[1])*100n+BigInt((m[2]??'').padEnd(2,'0')||'0'):null;}

function decimalOf(n,d){
 if(n<0n||d<=0n)return null;let rem=n%d,result=String(n/d);if(!rem)return result;result+='.';
 for(let i=0;i<12&&rem;i++){rem*=10n;result+=String(rem/d);rem%=d;}return rem?null:result;
}

function parseDifference(s){
 const m=s.match(/^Before tax, (?:a|an) ([a-z]+) and (?:(?:a|an) )?([a-z]+) together cost \$([0-9.]+)\. The ([a-z]+) costs \$([0-9.]+) more than the ([a-z]+)\. Sales tax is (\d{1,3})% on each item\. Do not round to whole cents\. What is the ([a-z]+)'s price including tax\?$/i);
 if(!m)return null;
 const [a,b,more,less,wanted]=[m[1],m[2],m[4],m[6],m[8]].map(x=>x.toLowerCase());
 if(a===b||more===less||![a,b].includes(more)||![a,b].includes(less)||![a,b].includes(wanted))return null;
 const total=centsOf(m[3]),delta=centsOf(m[5]),rate=Number(m[7]);if(total===null||delta===null||delta>total||rate>100)return null;
 const value=decimalOf((wanted===more?total+delta:total-delta)*BigInt(100+rate),20000n);if(value===null)return null;
 return {domain:'difference-tax',status:'unique',wanted,more,less,totalCents:Number(total),deltaCents:Number(delta),rate,value,answer:'The '+wanted+' costs $'+value+' including tax.'};
}

function parseRules(s){
 const m=s.match(/^((?:Rule \d+: .+?\.\s+){2,8})The file is ([a-z]+(?: and [a-z]+){0,5})\. Which tier (?:receives the file|receives it|should receive it)\?$/i);
 if(!m)return null;
 const facts=m[2].toLowerCase().split(' and '),rules=[];
 if(new Set(facts).size!==facts.length)return null;
 for(const line of m[1].trim().split(/\.\s+/)){
  const r=line.match(/^Rule (\d{1,2}): ([a-z]+(?: and [a-z]+){0,4}) files(?: marked ([a-z]+))? go to Tier ([A-Za-z0-9]+)(?:, overriding Rule (\d{1,2}))?\.?$/i);
  if(!r)return null;
  const id=Number(r[1]),terms=r[2].toLowerCase().split(' and '),tier=r[4],overrides=r[5]===undefined?null:Number(r[5]);
  if(r[3])terms.push(r[3].toLowerCase());
  if(rules.some(x=>x.id===id)||overrides!==null&&!rules.some(x=>x.id===overrides))return null;
  rules.push({id,terms,tier,overrides});
 }
 const active=rules.filter(r=>r.terms.every(t=>facts.includes(t)));
 const suppressed=new Set(),effective=[];
 for(const r of [...active].reverse())if(!suppressed.has(r.id)){effective.push(r);if(r.overrides!==null)suppressed.add(r.overrides);}
 if(new Set(effective.map(r=>r.tier.toLowerCase())).size!==1)return null;
 const value=effective[0].tier;
 return {domain:'rule-precedence',status:'unique',facts,rules,effective:effective.map(r=>r.id),value,answer:'The file goes to Tier '+value+'.'};
}

export function formalProblem(message){const s=cleanPrompt(message);return s?(parseSchedule(s)??parseInventory(s)??parseDifference(s)??parseRules(s)):null;}

export function verifyFormalAnswer(p,text){
 if(!p)return null;
 const s=normalizeAnswer(text);if(!s)return false;if(s===normalizeAnswer(p.answer))return true;if(p.status!=='unique')return false;
 if(p.domain==='schedule'){
  const head=s.replace(/^(?:(?:the (?:shift |work |correct )?(?:order|sequence|schedule) (?:is|would be)|the shifts are|the workers (?:work|are scheduled) in (?:the )?(?:order|sequence))\s*:?\s*|(?:shift order|order|schedule|sequence):\s*)/,'').replace(/ in that order$/,'');
  let order=head.split(/\s*,\s*(?:and\s+)?|\s*(?:→|->|>)\s*|\s+then\s+|\s+and\s+/).map(v=>v.trim());
  const ord=['first','second','third','fourth','fifth','sixth','seventh','eighth'];
  if(order.length===p.value.length&&order.every((v,i)=>new RegExp('^[a-z][a-z0-9]* (?:works |is )?'+ord[i]+'$').test(v)))order=order.map(v=>v.split(' ')[0]);
  return order.length===p.value.length&&order.every((v,i)=>v===p.value[i].toLowerCase());
 }
 if(p.domain==='inventory'){
  const {unit,actor,value,start,ops,ledger}=p,words=['zero','one','two','three','four','five','six','seven','eight','nine','ten','eleven','twelve'];
  const count=value<words.length?'(?:'+value+'|'+words[value]+')':String(value),qty=count+' '+unit+(unit==='loaves'?'(?: of bread)?':'');
  if(new RegExp('^(?:(?:there (?:are|remain) )?'+qty+'(?: (?:remain(?:ing)?|are left|left|are remaining))?|(?:the '+actor+'|the bakery|he|she) has '+qty+'(?: (?:left|remaining))?|'+qty+' (?:are|remain) in (?:the )?inventory)$').test(s))return true;
  if(ops.length===2&&ops[0].sign===-1&&ops[1].sign===1){
   const lead='the '+actor+' (?:initially had|started with|had|baked|made|produced|bought|received) '+start+' '+unit;
   const proof=lead+', '+ops[0].verb+' '+ops[0].amount+'(?: '+unit+')? to (?:leave|have) '+ledger[1]+'(?: '+unit+')?(?: left)?, (?:and )?then '+ops[1].verb+' '+ops[1].amount+'(?: more| '+unit+')?(?: more)? to (?:reach a total of|have|leave|reach) '+value+' '+unit+', so '+value+' '+unit+' remain';
   if(new RegExp('^'+proof+'$').test(s))return true;
  }
  const expr=String(start)+ops.map(op=>(op.sign===1?'\\s*\\+\\s*':'\\s*[-−]\\s*')+op.amount).join('')+'\\s*=\\s*'+value;
  return new RegExp('^(?:'+expr+'(?: '+unit+'(?: remain)?)?|'+qty+' remain \\('+expr+'\\))$').test(s);
 }
 if(p.domain==='rule-precedence'){
  const tier=p.value.toLowerCase(),subject='(?:the (?:'+p.facts.join(' and ')+' )?file|it)';
  return new RegExp('^(?:tier '+tier+'|'+subject+' (?:goes|should go|must go|belongs|is assigned|is sent|is routed|should be sent|should be assigned|must be routed) to tier '+tier+'|'+subject+' (?:is|should be|must be|will be) stored in tier '+tier+'|tier '+tier+' (?:receives|should receive|will receive|must receive) '+subject+'|the (?:correct |destination |storage )?tier is (?:tier )?'+tier+')$').test(s);
 }
 if(p.domain==='difference-tax'){
  const lead='(?:(?:the '+p.wanted+"(?:'s (?:price|cost))?|the (?:price|cost) of the "+p.wanted+')(?: (?:including|with|after) (?:sales )?tax)? (?:is|costs|equals|would be|comes to)\\s+)?',end='(?: (?:including|with|after) (?:sales )?tax)?';
  const m=s.match(new RegExp('^'+lead+'(?:\\$\\s*([0-9.]+)|([0-9.]+)\\s+(dollars?|cents?)|([0-9.]+)\\s*¢)'+end+'$'));if(!m)return false;
  const value=m[1]??m[2]??m[4],cents=m[4]!==undefined||m[3]?.startsWith('cent');
  const rational=x=>{if(!/^(?:\d{1,8}(?:\.\d{1,12})?|\.\d{1,12})$/.test(x))return null;const [a,b='']=x.split('.');return [BigInt((a||'0')+b),10n**BigInt(b.length)];};
  const a=rational(value),b=rational(p.value);return !!a&&!!b&&a[0]*b[1]===b[0]*a[1]*(cents?100n:1n);
 }
 return false;
}

export function formalNote(p){
 if(!p)return '';
 const d=p.domain==='schedule'?{entities:p.names,constraints:p.constraints}:p.domain==='inventory'?{unit:p.unit,start:p.start,operations:p.ops,balances:p.ledger}:p.domain==='difference-tax'?{totalCents:p.totalCents,deltaCents:p.deltaCents,taxPercent:p.rate,requested:p.wanted}:{facts:p.facts,rules:p.rules,effective:p.effective};
 return 'Local deterministic verification of explicit user premises (not a peer vote): '+JSON.stringify(d)+'; status: '+p.status+'; checked result: '+p.answer+' Follow the requested format and do not contradict the checked result.';
}

export function formalForRequest(q){return q.mode==='auto'&&!q.context?.trim()&&!q.history?.length?formalProblem(q.message):null;}
export function checkedCandidate(problem,candidate){
 if(!problem||!candidate)return candidate;
 return verifyFormalAnswer(problem,candidate.text)?candidate:{...candidate,flags:[...new Set([...candidate.flags,'formal-constraint-violation'])]};
}
