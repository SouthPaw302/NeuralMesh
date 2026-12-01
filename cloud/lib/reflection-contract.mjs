// Reflection metadata contains no prompt, answer, source value or model-generated label.
export const edgePattern=/^(?:comparison|diagnosis|planning|creative|evidence|explanation):(?:generation|coding|reasoning|math):(?:0[0-9]|1[0-9])<-(?:generation|coding|reasoning|math):(?:0[0-9]|1[0-9])$/;
export function validateReflection(x){
 const fields=Object.keys(x??{}).sort().join(',');
 const legacy=x?.version===1&&fields==='assisted,groups,independent,quality,version';
 const current=x?.version===2&&fields==='assisted,groups,independent,quality,verifiedOutcome,version'&&[true,false,null].includes(x.verifiedOutcome);
 if(!(legacy||current)||!['pass','fail','unavailable'].includes(x.independent)||!['pass','fail','unavailable'].includes(x.assisted)||!['accepted','rejected'].includes(x.quality)||!Array.isArray(x.groups)||x.groups.length>20)throw Error('Invalid reflection');
 if(current&&((x.verifiedOutcome===true&&x.quality!=='accepted')||(x.verifiedOutcome!==true&&x.groups.length)))throw Error('Unverified reflection labels');
 const seen=new Set();
 for(const g of x.groups){
  if(!Array.isArray(g)||g.length<2||g.length>4)throw Error('Invalid candidate group');
  const keys=new Set();
  for(const c of g){
   if(!c||Object.keys(c).sort().join(',')!=='edge,hit,strength'||!edgePattern.test(c.edge)||typeof c.hit!=='boolean'||!Number.isFinite(c.strength)||c.strength<0||c.strength>1||keys.has(c.edge)||seen.has(c.edge))throw Error('Invalid labeled candidate');
   keys.add(c.edge);seen.add(c.edge);
  }
  if(!g.some(c=>c.hit)||!g.some(c=>!c.hit))throw Error('No discriminating labels');
 }
 return x;
}
