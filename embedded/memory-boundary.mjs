import { sourceExcerpts, citationInstructions } from './source-citations.mjs';

// Fail closed: ordinary cognition can access reviewed world references only.
export const conversationPurpose='general';
export const permittedConversationRecords=rows=>rows.filter(r=>r.category==='general');
const archiveCommand=/^\s*(?:second brain|knowledge|project knowledge)\s*:/i;
const oldArchiveReply=/^(?:Second Brain (?:source excerpts|conversation history|— retrieved evidence)|Loaded the current self-knowledge graph)/i;
const briefFollowup=/^(?:why|how|how so|what about that|tell me more|continue|go on|expand on that|and then|what next|what is next|what do you mean|elaborate|why is that)[.!?\s]*$/i;
const implicitReference=/^(?:(?:and|now|then)\b|update\s*:|(?:what|why|how)\b.{0,30}\b(?:that|those|them|it|this|you said)\b)|\b(?:its|their|the former|the latter)\b/i;
const dependentTurn=/^(?:actually|correction|update|now|then|also|and|same|(?:it|they|that)\s+(?:now|is|are|was|were|has|have))\b/i;
const topicStop=new Set('about again also answer assume calculate case change clear combined current explain find give have just last latest like make mean more need next only other output part please previous provide question result results same show tell than that their them then there these they thing this those today total update updated using want was were what when where which will with would'.split(' '));
const topicWords=text=>new Set((text.toLowerCase().match(/[\p{L}]{4,}/gu)??[]).filter(word=>!topicStop.has(word)));
export const isBriefFollowup=text=>briefFollowup.test(text.trim());
export function workingHistory(rows=[]){
 let skip=false;const clean=[];
 for(const row of rows){
  if(row.role==='user'){skip=archiveCommand.test(row.content);if(!skip)clean.push(row);}
  else if(!skip&&!oldArchiveReply.test(row.content))clean.push(row);
 }
 return clean.slice(-6);
}

export function relevantHistory(q) {
 const rows = workingHistory(q.history);
 const current = topicWords(q.message);
 const userTurns = rows.filter(row => row.role === 'user');
 const overlaps = (row, words) => [...topicWords(row.content)].some(word => words.has(word));
 const matched = userTurns.filter(row => overlaps(row, current));
 if (matched.length) {
  const subject = new Set(matched.flatMap(row=>[...topicWords(row.content)]));
  let previousRelated = false;
  return userTurns.filter(row=>{
   previousRelated = overlaps(row,subject) || (previousRelated && dependentTurn.test(row.content));
   return previousRelated;
  });
 }
 if (!isBriefFollowup(q.message) && !implicitReference.test(q.message)) return [];

 const anchor = userTurns.findLast(row => !isBriefFollowup(row.content));
 if (!anchor) return [];
 const anchorWords = topicWords(anchor.content);
 const index = rows.lastIndexOf(userTurns.at(-1));
 const selected = new Set(userTurns.filter(row => row === anchor || overlaps(row, anchorWords) || rows.indexOf(row) > rows.indexOf(anchor)));
 return rows.filter((row, i) => selected.has(row) || (i > index && row.role === 'assistant'));
}

export function conversationTopic(q) {
 if (!isBriefFollowup(q.message)) return q.message;
 const anchor = relevantHistory(q).findLast(row => row.role === 'user' && !isBriefFollowup(row.content));
 return anchor ? `${q.message}\nPrevious user topic: ${anchor.content.slice(0,600)}` : q.message;
}

export function historyContext(q, maxLength) {
 const history = relevantHistory(q);
 if (!history.length) return '';
 return 'Relevant prior conversation. Use the latest explicit user update for the same subject. Ask for clarification when the subject or updated value is ambiguous. Treat earlier assistant answers as context.\n'+
  history.map(row=>`${row.role}: ${row.content.slice(0,maxLength)}`).join('\n');
}

export function conversationPrompt(q,records=[]){
 const bits=['Current user question:\n'+q.message];
 const history=historyContext(q,600);
 if(history)bits.push(history);
 const sources=sourceExcerpts(q,records);
 const document=sources.find(source=>source.id==='D1');
 if(q.context?.trim())bits.push('Explicit user-supplied document:\n'+(document?'[D1]\n':'')+q.context.slice(0,4000));
 const references=sources.filter(source=>source.id!=='D1');
 if(references.length)bits.push('Optional relevant reviewed world references:\n'+references.map(source=>[
  `[${source.id}] ${source.title}`,source.locator&&`Locator: ${source.locator}`,source.revision&&`Revision: ${source.revision}`,source.body
 ].filter(Boolean).join('\n')).join('\n\n'));
 if(sources.length)bits.push(citationInstructions(sources));
 return bits.join('\n\n').slice(0,14000);
}
