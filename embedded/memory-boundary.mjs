// Fail closed: ordinary cognition can access reviewed world references only.
export const conversationPurpose='general';
export const permittedConversationRecords=rows=>rows.filter(r=>r.category==='general');
const archiveCommand=/^\s*(?:second brain|knowledge|project knowledge)\s*:/i;
const oldArchiveReply=/^(?:Second Brain (?:source excerpts|conversation history|— retrieved evidence)|Loaded the current self-knowledge graph)/i;
export function workingHistory(rows=[]){
 let skip=false;const clean=[];
 for(const row of rows){
  if(row.role==='user'){skip=archiveCommand.test(row.content);if(!skip)clean.push(row);}
  else if(!skip&&!oldArchiveReply.test(row.content))clean.push(row);
 }
 return clean.slice(-6);
}
export function conversationPrompt(q,records=[]){
 const bits=['Current user question:\n'+q.message];
 const history=workingHistory(q.history);
 if(history.length)bits.push('Working conversation history (use to resolve references and evaluate prior answers):\n'+history.map(x=>x.role+': '+x.content.slice(0,600)).join('\n'));
 if(q.context?.trim())bits.push('Explicit user-supplied document:\n'+q.context.slice(0,4000));
 const allowed=permittedConversationRecords(records);
 if(allowed.length)bits.push('Optional relevant reviewed world references; not an exclusive source of knowledge:\n'+allowed.map(x=>x.title+': '+x.body.slice(0,650)+' ['+x.confidence+']').join('\n'));
 return bits.join('\n\n').slice(0,14000);
}
