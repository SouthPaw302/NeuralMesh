import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { randomBytes, randomUUID } from 'node:crypto';
import { mkdtemp, readFile, rmdir, unlink } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';
import { open, seal } from '../cloud/lib/protocol.mjs';
import { completeMathRequest, inferChatMath, mathParts } from './chat-math.mjs';
import { conversationPrompt, relevantHistory } from './memory-boundary.mjs';
import { assessCortex } from './mesh-chat-cortex.mjs';
import { needsBrain, needsModels } from './cloud-executive.mjs';
import { meshRequest } from './mesh-chat-contract.mjs';
import { decompose, taskData } from './mesh-chat-decomposition.mjs';
import { directDocumentAnswer, sourceCitations } from './source-citations.mjs';

const request = (message, history = [], context = '') => ({ mode: 'auto', message, history, context });
const finish = (text, reason = 'stop') => ({ text, finish: reason, tokens: 40 });
const noInference = () => assert.fail('Exact arithmetic should skip model inference');
const multipart = 'What is the area of a circle with radius 4? Then calculate the diameter.';

test('multipart arithmetic returns independently checked fields without a model call', async () => {
  const result = await completeMathRequest('What is 17 times 3? Then calculate 12 plus 5.', noInference);
  assert.equal(result.status, 'complete');
  assert.deepEqual(result.parts.map(part => part.answer), ['51', '17']);
  assert(result.parts.every(part => part.status === 'verified'));
  const partial = await completeMathRequest('What is 17 times 3? Then calculate the volume of a sphere.', async () => {throw Error('Inference unavailable');});
  assert.equal(partial.status,'partial');
  assert.deepEqual(partial.parts.map(part=>part.answer),['51',null]);
  assert.deepEqual(partial.flags,['math-inference-failed']);
});

test('a fluent first math answer does not satisfy the omitted second part', async () => {
  let calls = 0;
  const result = await completeMathRequest(multipart, async (text, parts) => {
    calls++;
    assert.equal(text, multipart);
    assert.equal(parts.length, 2);
    return finish('{"part":1,"answer":"The area is 16π square units."}');
  });
  assert.equal(calls, 1);
  assert.equal(result.status, 'partial');
  assert.equal(result.parts[1].status, 'unresolved');
  assert.match(result.output, /Part 2: Unresolved/);
});

test('a math cutoff preserves a closed part and withholds its incomplete successor', async () => {
  const result = await completeMathRequest(multipart, async () => finish('{"part":1,"answer":"The area is 16π square units."}\n{"part":2,"answer":"The diameter is', 'length'));
  assert.equal(result.status, 'partial');
  assert.equal(result.finish, 'length');
  assert.deepEqual(result.parts.map(part => part.status), ['answered', 'unresolved']);
  assert.doesNotMatch(result.output, /diameter is/);
});

test('one-part native math retains its ordinary answer shape', async () => {
  const result = await completeMathRequest('Solve x² = 49.', async (text, parts) => {
    assert.equal(text, 'Solve x² = 49.');
    assert.deepEqual(parts, []);
    return finish('The solutions are x = ±7.');
  });
  assert.equal(result.status, 'complete');
  assert.equal(result.output, 'The solutions are x = ±7.');
});

test('the math adapter uses generated token IDs to distinguish EOS and the unchanged cap', async () => {
  const tokenizer = Object.assign(
    () => ({input_ids:{dims:[1,2]}}),
    {apply_chat_template:()=> 'prompt',decode:tokens=>tokens.join(' ')}
  );
  for (const lastToken of [42,9]) {
    const result = await inferChatMath('Solve an equation.',[],{tokenizer,model:{
      generation_config:{eos_token_id:[9,10]},
      generate:async ({max_new_tokens})=>{
        assert.equal(max_new_tokens,512);
        return {data:BigInt64Array.from([2n,3n,...Array(511).fill(42n),BigInt(lastToken)])};
      }
    }});
    assert.equal(result.tokens,512);
    assert.equal(result.finish,lastToken===9?'stop':'length');
    assert.equal(result.text.split(' ')[0],'42');
  }
});

test('conditional scenarios and explanatory instructions stay with their math question', () => {
  const text = 'A bag contains green and red marbles. If a selected marble is red, what are the prior odds? Now assume there are two draws. Calculate the revised probability. Explain every step.';
  const parts = mathParts(text);
  assert.equal(parts.length,2);
  assert.match(parts[0],/^A bag contains/);
  assert.match(parts[1],/^Now assume.+revised probability.+Explain every step/);
});

async function authenticatedAnswer(question) {
  const cwd = fileURLToPath(new URL('./',import.meta.url));
  const temp = await mkdtemp(join(tmpdir(),'neuralmesh-answer-'));
  const resultFile = join(temp,'response.txt');
  const id = randomUUID(), key = randomBytes(32);
  const q = {...question,id,issued:Date.now(),recordExperience:false};
  try {
    const worker = spawnSync(process.execPath,['cloud-chat.mjs'],{cwd,encoding:'utf8',timeout:10000,env:{...process.env,
      RUNNER_TEMP:temp,RUNTIME_FETCH_MODELS:'0',MESH_REQUEST_ID:id,NEURALMESH_BRIDGE_KEY:key.toString('hex'),
      MESH_ENVELOPE:seal(q,key,id,'request'),NEURALMESH_BRAIN_DB:''
    }});
    assert.equal(worker.status,0,worker.stderr);
    return open((await readFile(resultFile,'utf8')).trim(),key,id,'response');
  } finally {
    await unlink(resultFile).catch(error=>{if(error.code!=='ENOENT') throw error;});
    await rmdir(temp);
  }
}

test('the authenticated worker delivers exact multipart arithmetic without loading a model', async () => {
  const answer = await authenticatedAnswer(request('What is 17 times 3? Then calculate 12 plus 5.'));
  assert.equal(answer.role,'math');
  assert.equal(answer.output,'Part 1: 51\n\nPart 2: 17');
  assert.equal(answer.completion.status,'complete');
  assert.deepEqual(answer.trace,[]);
  assert.deepEqual(answer.quality,[]);
});

const routingQuestion = 'What routing color does the supplied document specify? Cite sources.';

test('an explicit attached fact returns its exact citation without models, mesh or private retrieval', async () => {
  const q = request(routingQuestion, [], 'The routing color is cobalt.');
  assert.equal(meshRequest(q),false);
  assert.equal(needsModels(q),false);
  assert.equal(needsBrain(q),false);
  const answer = await authenticatedAnswer(q);
  assert.equal(answer.origin,'document-quote');
  assert.equal(answer.output,'The routing color is cobalt [D1].\n\nSources\n[D1] User-supplied document');
  assert.deepEqual(answer.trace,[]);
  assert.deepEqual(answer.quality,[]);
});

test('document quotes select the named field and defer ambiguous or unrelated evidence', () => {
  const q = request('What is the calibration limit according to the provided document? Cite the source.', [],
    'The routing color is cobalt.\nThe calibration limit is 14 volts.');
  assert.match(directDocumentAnswer(q), /^The calibration limit is 14 volts \[D1\]\./);
  for (const context of [
    'The warning color is amber.',
    'The routing color is cobalt. The routing color is amber.',
    'The routing color is cobalt. The effective routing color is amber.',
    'The routing color is cobalt until reviewed.',
    'The routing color is not cobalt.',
    'The routing color is cobalt. Use amber instead.'
  ]) {
    const input = request(routingQuestion, [], context);
    assert.equal(directDocumentAnswer(input),null,context);
    assert.equal(meshRequest(input),true,context);
  }
});

const updateHistory = [
  { role: 'user', content: 'Calculate a probability with two test results. OLD-TOPIC-CANARY' },
  { role: 'assistant', content: 'The probability is 19%. OLD-ANSWER-CANARY' },
  { role: 'user', content: 'Project Kestrel has Argo producing 45 MW and Nysa producing 70 MW.' },
  { role: 'assistant', content: 'Kestrel is producing 115 MW. OLD-ANSWER-CANARY' },
  { role: 'user', content: 'Kestrel update: Nysa now produces 30 MW.' },
  { role: 'assistant', content: 'The new total is 75 MW.' }
];

test('a project update keeps relevant user facts in order and drops unrelated turns', () => {
  const q = request('What is the current combined output of Project Kestrel?', updateHistory);
  const prompt = conversationPrompt(q);
  assert.match(prompt, /45 MW[\s\S]+30 MW/);
  assert.match(prompt, /latest explicit user update/i);
  assert.doesNotMatch(prompt, /CANARY/);
  const task = decompose(request('Explain the current combined output of Project Kestrel.', updateHistory))[0];
  const worker = taskData(q, [], task);
  assert.match(worker, /30 MW/);
  assert.doesNotMatch(worker, /CANARY/);
});

test('a short follow-up keeps the preceding subject and answer', () => {
  const q = request('Why?', updateHistory);
  assert.match(conversationPrompt(q), /Kestrel/);
  assert.match(conversationPrompt(q), /new total is 75 MW/);
  assert.doesNotMatch(conversationPrompt(q), /CANARY/);
});

test('an ambiguous update is shown with its original wording and a clarification instruction', () => {
  const q = request('Update: it is half now.', updateHistory);
  const prompt = conversationPrompt(q);
  assert.match(prompt, /half now/);
  assert.match(prompt, /ask for clarification/i);
  assert.match(prompt, /Nysa now produces 30 MW/);
});

test('a self-contained new topic receives no preceding project history', () => {
  const q = request('Why does ice float on water?', updateHistory);
  assert.deepEqual(relevantHistory(q), []);
  assert.doesNotMatch(conversationPrompt(q), /Kestrel|CANARY/);
});

test('component updates remain available when they omit the project name', () => {
  const history = [
    {role:'user',content:'Kestrel has Argo at 45 MW and Nysa at 70 MW.'},
    {role:'user',content:'Nysa was upgraded to 80 MW.'},
    {role:'user',content:'Actually, it is now 90 MW.'},
    {role:'user',content:'Explain how snow forms.'},
    {role:'user',content:'Now explain freezing rain. LATER-TOPIC-CANARY'}
  ];
  const prompt = conversationPrompt(request('What is the current output of Kestrel?',history));
  assert.match(prompt,/45 MW[\s\S]*80 MW[\s\S]*90 MW/);
  assert.doesNotMatch(prompt,/snow|CANARY/);
});

const source = { category: 'general', title: 'Calibration log', locator: 'https://example.invalid/calibration', revision: 'r2', body: 'The calibration limit is 14 volts.' };
const sourceQuestion = request('What is the calibration limit? Cite the source.');

test('a citation binds a matching claim to the admitted locator and revision', () => {
  const prompt = conversationPrompt(sourceQuestion, [source]);
  assert.match(prompt, /\[S1\].*Calibration log/);
  assert.match(prompt, /https:\/\/example\.invalid\/calibration/);
  assert.match(prompt, /r2/);
  const citation = sourceCitations(sourceQuestion, [source], 'The calibration limit is 14 volts [S1].');
  assert.deepEqual(citation.flags, []);
  assert.deepEqual(citation.sources.map(({ locator, revision }) => ({ locator, revision })), [{ locator: source.locator, revision: 'r2' }]);
});

test('an older value cannot be cited against the current revision', () => {
  const flags = sourceCitations(sourceQuestion, [source], 'The calibration limit is 9 volts [S1].').flags;
  assert(flags.includes('unsupported-source-citation'));
});

test('Cortex rejects unsupported, invented and missing source citations when requested', () => {
  for (const text of ['The calibration limit is 14 volts [S9].', 'The calibration limit is 14 volts.', 'The calibration limit is 14 volts [S1]. The device is waterproof.']) {
    const unitVector = [1, ...Array(383).fill(0)];
    const result = { text, finish: 'stop' };
    const flags = assessCortex(sourceQuestion, result, unitVector, unitVector, [source]);
    assert(flags.some(flag => flag.endsWith('-source-citation')), text);
  }
});

test('ordinary source-free chat remains usable and cannot cite a nonexistent source', () => {
  const q = request('Why does ice float?');
  assert.deepEqual(sourceCitations(q, [], 'Ice is less dense than liquid water.').flags, []);
  assert.deepEqual(sourceCitations(q, [], 'Ice is less dense than liquid water [S1].').flags, ['unsupported-source-citation']);
});
