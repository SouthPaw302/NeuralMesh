import { arithmetic } from './fast-arithmetic.mjs';

const mathRequest = '(?:calculate|compute|solve|evaluate|derive|determine|estimate|find|simplify|integrate|differentiate|what|how)\\b';
const partBoundary = new RegExp(`(?<=\\?)\\s+(?=(?:now\\b|then\\b|next\\b|also\\b|if\\b|${mathRequest}))|(?<=[.;])\\s+(?=(?:(?:then|next|also)\\s+)?${mathRequest})|\\s+(?:and\\s+)?then\\s+(?=${mathRequest})|\\s+and\\s+(?=${mathRequest})`, 'i');
const startsRequest = new RegExp(`(?:^|[.!?]\\s+)\\s*(?:please\\s+)?${mathRequest}`, 'i');
const numberLabel = /(?:^|\n)\s*(?:\([a-z0-9]\)|[a-z0-9][.)])\s+/gi;

export function mathParts(text) {
  const numbered = text.match(numberLabel);
  if (numbered?.length > 1) {
    return text.trim().split(numberLabel).slice(1).map(part => part.trim());
  }
  return text.trim().split(partBoundary).reduce((parts, part) => {
    const previous = parts.at(-1);
    const current = part.replace(/^(?:then|next|also)\s+/i, '').trim();
    if (previous && !previous.includes('?') && !startsRequest.test(previous)) {
      parts[parts.length - 1] = previous + ' ' + current;
    } else {
      parts.push(current);
    }
    return parts;
  }, []);
}

export function exactMathParts(text) {
  const parts = mathParts(text);
  const firstLabel = text.search(numberLabel);
  const hasSharedPreamble = parts.length > 1 && firstLabel > 0;
  return parts.map(part => ({ question: part, exact: hasSharedPreamble ? null : arithmetic(part)?.answer ?? null }));
}

// The normal pipeline exposes decoded text only. Keep generated token IDs in
// chat math so a token limit cannot look like a completed answer.
export async function inferChatMath(text, parts, pipe) {
  const instruction = parts.length
    ? 'Answer each requested math part concisely with the calculation and result. Use one JSON object per line, for example {"part":1,"answer":"2 + 3 = 5."}. Use the supplied part numbers and plain-text math. Use UNRESOLVED when you cannot solve a part. End after the last requested part.'
    : 'Solve the arithmetic problem. Give the final numerical answer clearly.';
  const requested = parts.length ? '\n\nParts to answer:\n'+parts.map(({part,question})=>`${part}. ${question}`).join('\n') : '';
  const prompt = pipe.tokenizer.apply_chat_template([
    {role:'system',content:instruction}, {role:'user',content:text+requested}
  ], {tokenize:false,add_generation_prompt:true});
  const inputs = pipe.tokenizer([prompt], {add_special_tokens:false,padding:true,truncation:true});
  const maxNewTokens = 512;
  const sequences = await pipe.model.generate({...inputs,max_new_tokens:maxNewTokens,do_sample:false});
  const tokens = Array.from(sequences.data.slice(inputs.input_ids.dims.at(-1)),Number);
  const eos = pipe.model.generation_config?.eos_token_id ?? pipe.model.config?.eos_token_id;
  const stopped = [eos].flat().includes(tokens.at(-1)) || tokens.length < maxNewTokens;
  return {text:pipe.tokenizer.decode(tokens,{skip_special_tokens:true}),finish:stopped?'stop':'length',tokens:tokens.length};
}

function modelAnswers(text, requested) {
  const answers = new Map(), seen = new Set();
  for (const line of text.split(/\r?\n/)) {
    let value;
    try {
      value = JSON.parse(line);
    } catch {
      continue;
    }
    if (!value || Object.keys(value).length !== 2 || !requested.has(value.part)) continue;
    const { part, answer } = value;
    if (seen.has(part)) answers.delete(part);
    else if (typeof answer === 'string' && answer.trim() && answer.trim() !== 'UNRESOLVED') answers.set(part, answer.trim());
    seen.add(part);
  }
  return answers;
}

export async function completeMathRequest(text, infer) {
  const planned = exactMathParts(text);
  const missing = planned.flatMap(({ question, exact }, index) => exact === null ? [{ part: index + 1, question }] : []);
  const multipart = planned.length > 1;
  let model = null;
  if (missing.length) {
    try {
      model = await infer(text,multipart ? missing : []);
    } catch {
      model = {text:'',finish:'error',tokens:0};
    }
  }
  const answers = multipart && model ? modelAnswers(model.text, new Set(missing.map(({ part }) => part))) : new Map();
  if (!multipart && model?.finish === 'stop' && model.text.trim()) answers.set(1, model.text.trim());

  const parts = planned.map(({ exact }, index) => {
    const part = index + 1;
    const answer = exact ?? answers.get(part) ?? null;
    return { part, answer, status: exact !== null ? 'verified' : answer === null ? 'unresolved' : 'answered' };
  });
  const answered = parts.filter(part => part.answer !== null).length;
  const status = answered === parts.length ? 'complete' : answered ? 'partial' : 'rejected';
  const output = multipart
    ? parts.map(({ part, answer }) => `Part ${part}: ${answer ?? 'Unresolved.'}`).join('\n\n')
    : parts[0].answer ?? 'I could not complete the math answer.';
  const failure = {length:'math-output-truncated',error:'math-inference-failed'};
  const flags = status === 'complete' ? [] : [failure[model?.finish] ?? 'math-part-unresolved'];
  return { status, parts, output, flags, finish: model?.finish ?? 'exact', tokens: model?.tokens ?? 0 };
}
