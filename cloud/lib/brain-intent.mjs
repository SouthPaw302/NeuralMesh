export const isBrainRequest=q=>q.mode==='knowledge'||(q.mode==='auto'&&/^\s*(?:second brain|knowledge|project knowledge)\s*:/i.test(q.message));
export const brainQuery=q=>q.message.replace(/^\s*(?:second brain|knowledge|project knowledge)\s*:\s*/i,'').trim();
export function brainSearch(q){
 const text=brainQuery(q),scope=text.match(/^(history|general|memory|development|wiki-history|wiki-ask|wiki)\s*:\s*(.*)$/is);
 if(scope)return {query:scope[2].trim(),purpose:scope[1].toLowerCase()==='wiki-ask'?'wiki':scope[1].toLowerCase(),...(scope[1].toLowerCase()==='wiki-ask'?{answer:true}:{})};
 const project=text.match(/^project\s+([^:\r\n]{1,120}):\s*(.*)$/is);
 return project?{query:project[2].trim(),projectName:project[1].trim(),purpose:'development'}:{query:text,purpose:/^\s*project knowledge\s*:/i.test(q.message)?'development':'reference'};
}
export function brainCorrection(q){
 const match=brainQuery(q).match(/^correct\s+([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\s*:\s*(.{1,1000})$/is);
 return match&&match[2].trim()?{episode:match[1].toLowerCase(),text:match[2].trim()}:null;
}
export function brainCommand(q){if(!isBrainRequest(q))return 'none';const s=brainQuery(q);if(/^remember(?:\s+(?:semantic|episodic|procedural))?\s*:/i.test(s))return 'remember';if(/^correct\b/i.test(s))return 'correct';if(/^learn$/i.test(s))return 'learn';if(/^graph$/i.test(s))return 'graph';return 'search';}
export const isBrainWrite=q=>['remember','learn','correct'].includes(brainCommand(q));
