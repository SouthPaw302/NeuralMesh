export const isBrainRequest=q=>q.mode==='knowledge'||(q.mode==='auto'&&/^\s*(?:second brain|knowledge|project knowledge)\s*:/i.test(q.message));
export const brainQuery=q=>q.message.replace(/^\s*(?:second brain|knowledge|project knowledge)\s*:\s*/i,'').trim();
export function brainSearch(q){
 const text=brainQuery(q),scope=text.match(/^(history|general)\s*:\s*(.*)$/is);
 if(scope)return {query:scope[2].trim(),purpose:scope[1].toLowerCase()};
 const project=text.match(/^project\s+([^:\r\n]{1,120}):\s*(.*)$/is);
 return project?{query:project[2].trim(),projectName:project[1].trim()}:{query:text};
}
export function brainCommand(q){if(!isBrainRequest(q))return 'none';const s=brainQuery(q);if(/^remember(?:\s+(?:semantic|episodic|procedural))?\s*:/i.test(s))return 'remember';if(/^learn$/i.test(s))return 'learn';if(/^graph$/i.test(s))return 'graph';return 'search';}
export const isBrainWrite=q=>['remember','learn'].includes(brainCommand(q));
