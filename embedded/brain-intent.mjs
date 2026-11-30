export const isBrainRequest=q=>q.mode==='knowledge'||(q.mode==='auto'&&/^\s*(?:second brain|knowledge|project knowledge)\s*:/i.test(q.message));
export const brainQuery=q=>q.message.replace(/^\s*(?:second brain|knowledge|project knowledge)\s*:\s*/i,'').trim();
