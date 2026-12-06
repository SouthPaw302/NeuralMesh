const citation = /\[((?:S|D)\d+)\]/gi;
const explicitCitation = /\b(?:cite (?:the |your |a )?(?:sources?|evidence|passage|document|reference)|(?:include|provide|give|with) (?:the |your )?(?:citations?|source links?))\b/i;
const abstention = /^(?:i (?:could not|cannot|can’t|can't) (?:verify|find|determine)|(?:the )?(?:supplied |available )?(?:sources?|excerpts?|document) (?:do(?:es)? not|don't) (?:contain|establish|state|support))\b/i;
const metadata = (value, limit) => String(value ?? '').replace(/[\r\n]+/g, ' ').trim().slice(0,limit);
const excerptEnd = 650;

function referenceExcerpt(body) {
  if (body.length <= excerptEnd) return body;
  const complete = [...body.slice(0,excerptEnd).matchAll(/[.!?](?=\s)/g)].at(-1);
  return complete ? body.slice(0,complete.index+1) : '';
}

export function sourceExcerpts(q, records = []) {
  const sources = records.filter(record => record.category === 'general' && record.body?.trim()).slice(0,3).map(record => ({
    title: metadata(record.title,160),
    locator: metadata(record.locator,350),
    revision: metadata(record.revision,80),
    body: referenceExcerpt(record.body)
  })).filter(source=>source.body).map((source,index)=>({id:`S${index+1}`,...source}));
  if (explicitCitation.test(q.message) && q.context?.trim()) {
    sources.unshift({id:'D1',title:'User-supplied document',locator:'',revision:'',body:q.context.slice(0,4000)});
  }
  return sources;
}

export function citationInstructions(sources) {
  return `Cite an exact sentence from the supplied evidence with its label before the final punctuation, for example [${sources[0].id}]. Use only the labels shown above. If citations are requested, quote the supporting source sentence directly or state that the supplied excerpts do not establish the answer.`;
}

export function citationPlainText(text) {
  return text.replace(citation,'').replace(/[ \t]+([.!?])/g,'$1').trim();
}

function claims(text) {
  return text.replace(/([.!?])([ \t]+\[(?:S|D)\d+\](?:[ \t]+\[(?:S|D)\d+\])*)(?=\s|$)/gi,'$2$1')
    .split(/(?<=[.!?])[ \t]+|\r?\n/)
    .map(line=>line.trim()).filter(line=>line && !/^#{1,6}\s/.test(line));
}

const normalized = text => citationPlainText(text).replace(/^[-*]\s+/,'').replace(/[.!?]+$/,'')
  .replace(/\*\*/g,'').replace(/\s+/g,' ').trim().toLowerCase();

export function sourceCitations(q, records, text) {
  const byId = new Map(sourceExcerpts(q,records).map(source=>[source.id,source]));
  const required = explicitCitation.test(q.message) && byId.size > 0;
  const statements = claims(text);
  const flags = new Set(), used = new Map();
  for (const statement of statements) {
    const ids = [...statement.matchAll(citation)].map(match=>match[1].toUpperCase());
    if (!ids.length && required && !(statements.length === 1 && abstention.test(statement))) flags.add('missing-source-citation');
    for (const id of ids) {
      const source = byId.get(id);
      if (!source || !claims(source.body).some(line=>normalized(line)===normalized(statement))) flags.add('unsupported-source-citation');
      else used.set(id,source);
    }
  }
  return {flags:[...flags],sources:[...used.values()].map(({body,...source})=>source)};
}

export function attributedAnswer(q, records, text) {
  const {sources} = sourceCitations(q,records,text);
  if (!sources.length) return text;
  return text+'\n\nSources\n'+sources.map(({id,title,revision,locator})=>[
    `[${id}] ${title}`,revision&&`Revision ${revision}`,locator
  ].filter(Boolean).join(' · ')).join('\n');
}

// Answer literal field lookups where the attached text is a list of simple,
// unqualified statements. Context requiring interpretation stays with QA.
export function directDocumentAnswer(q) {
  if (!q.context?.trim() || !['auto','reasoning'].includes(q.mode) || q.feedback?.length) return null;
  const [question, instruction, ...extra] = q.message.trim().split('?');
  if (extra.length || !instruction || !/^(?:cite (?:the )?(?:sources?|evidence|document)|(?:include|provide) citations)\.?$/i.test(instruction.trim())) return null;
  const match = question.match(/^(?:what|which) (?:is the )?([a-z][a-z0-9 -]{0,59}) (?:does the (?:supplied|provided|attached) document (?:specify|state|list)|according to the (?:supplied|provided|attached) document)$/i);
  const source = sourceExcerpts(q).find(item => item.id === 'D1');
  if (!match || !source) return null;

  const field = match[1].toLowerCase().replace(/^the /,'').replace(/ +/g,' ');
  if (/\b(?:and|or)\b/.test(field)) return null;
  const rows = source.body.trim().split(/(?<=\.)[ \t]+|\r?\n+/).map(line => line.trim()).filter(Boolean);
  const values = new Map();
  for (const row of rows) {
    const fact = row.match(/^The ([a-z][a-z0-9 -]{0,59}) is ([a-z0-9]+(?:[- ][a-z0-9]+){0,5})\.$/i);
    if (!fact || /\b(?:and|or|no|not|never|except|unless|until|if|when|but|only|may|might|must|could|should|pending|unknown|unavailable|currently|formerly|instead|draft|previous|superseded|obsolete)\b/i.test(fact[2])) return null;
    const subject = fact[1].toLowerCase().replace(/ +/g,' ');
    if (subject === field) values.set(fact[2].toLowerCase(),row);
    else if (subject.endsWith(' '+field) || field.endsWith(' '+subject)) return null;
  }
  if (values.size !== 1) return null;
  const [statement] = values.values();
  const cited = statement.slice(0,-1)+' [D1].';
  return attributedAnswer(q,[],cited);
}
