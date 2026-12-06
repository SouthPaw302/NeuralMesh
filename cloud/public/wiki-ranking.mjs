const stop=new Set('a an the what which who is are was were did do does we our i you me my about in on for to of and or with from please tell explain search wiki'.split(' '));
const words=s=>[...new Set((s.toLowerCase().match(/[a-z0-9-]{2,}/g)||[]).filter(w=>!stop.has(w)))];
export function keywordScore(query,page){
 const q=words(query),title=new Set(words(page.title+' '+page.slug)),body=new Set(words(page.body));
 return q.reduce((s,w)=>s+(title.has(w)?3:body.has(w)?1:0),0);
}
export function rankWiki(query,pages,vector=null,vectors=null){
 const exact=pages.find(p=>p.slug===query.trim().toLowerCase());
 if(exact)return [{...exact,score:1}];
 const rows=pages.map((p,i)=>{
  const lexical=keywordScore(query,p);
  const semantic=vector&&vectors?vector.reduce((s,x,j)=>s+x*vectors[i][j],0):0;
  return {...p,lexical,semantic,score:(vector?semantic:0)+Math.min(.35,lexical*.06)};
 }).filter(r=>r.lexical>0||r.semantic>=.55);
 return rows.sort((a,b)=>b.score-a.score||a.slug.localeCompare(b.slug)).slice(0,3);
}
export function validateWiki(snapshot){
 if(snapshot?.schema!=='neuralmesh-public-wiki-v1'||!/^[a-f0-9]{40}$/.test(snapshot.commit)||!Array.isArray(snapshot.pages)||snapshot.pages.length<10||snapshot.pages.length>60)throw Error('Invalid public wiki snapshot');
 for(const p of snapshot.pages){
  if(!/^[a-z][a-z0-9-]{0,39}$/.test(p.slug)||!/^v[1-9][0-9]{0,3}-[a-f0-9]{64}$/.test(p.revision)||typeof p.title!=='string'||typeof p.body!=='string'||p.body.length>1900||p.locator!=='https://github.com/SouthPaw302/NeuralMesh/blob/'+snapshot.commit+'/wiki/pages/'+p.slug+'-'+p.revision.split('-')[0]+'.md')throw Error('Invalid public wiki page');
 }
 if(new Set(snapshot.pages.map(p=>p.slug)).size!==snapshot.pages.length)throw Error('Duplicate wiki page');
 return snapshot.pages;
}
export function formatWiki(rows){
 return 'Second Brain public wiki excerpts (browser-local)\n\n'+rows.map((r,i)=>'['+(i+1)+'] '+r.title+'\n'+r.body+'\nSource: '+r.locator+'\nRevision: '+r.revision+'\nReviewed: '+r.reviewed).join('\n\n');
}
