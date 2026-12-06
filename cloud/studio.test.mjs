import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { test } from 'node:test';
import { runInNewContext } from 'node:vm';
import { performance } from 'node:perf_hooks';

const studio = await readFile(new URL('./public/studio.js', import.meta.url), 'utf8');

function browserFixture(answer) {
  const elements = new Map(), payloads = [];
  const element = () => ({
    value: '', textContent: '', dataset: {}, children: [],
    append(...nodes) { this.children.push(...nodes); },
    replaceChildren() { this.children = []; },
    classList: { toggle() {} },
    addEventListener() {}
  });
  const get = id => {
    if (!elements.has(id)) elements.set(id, element());
    return elements.get(id);
  };
  runInNewContext(studio, {
    document: { getElementById: get, createElement: element, querySelector: element, querySelectorAll: () => [] },
    localStorage: { getItem: () => null, removeItem() {} },
    window: {}, URL, URLSearchParams, performance, setTimeout: callback => callback(),
    fetch: async (path, options) => {
      if (options.method === 'POST') payloads.push(JSON.parse(options.body));
      const body = path.includes('?id=') ? {status:'completed',runId:123,answer} : {id:'test-run'};
      return {ok:true,json:async()=>body};
    }
  });
  get('mode').value = 'auto';
  get('token').value = 'synthetic-token';
  return {get,payloads};
}

test('the chat displays completed parts and labels the result partial', async () => {
  const answer = {role:'math',quality:['math-output-truncated'],completion:{status:'partial',parts:[{part:1,status:'answered'},{part:2,status:'unresolved'}]},output:'Part 1: 14.\n\nPart 2: Unresolved.'};
  const {get} = browserFixture(answer);
  await get('unlock').onclick();
  get('prompt').value = 'Calculate two values.';
  await get('send').onclick();
  assert.equal(get('state').textContent,'Partial answer');
  assert.equal(get('progress').textContent,'Some requested parts remain unresolved');
  assert.equal(get('messages').children.at(-1).children.at(-1).textContent,answer.output);
  assert.deepEqual(JSON.parse(get('trace').textContent).completion,answer.completion);
});

test('new chat clears both the conversation and its attached document', async () => {
  const {get,payloads} = browserFixture({role:'generation',output:'Done.',quality:[]});
  await get('unlock').onclick();
  get('context').value = 'SYNTHETIC PRIVATE-DOCUMENT CANARY';
  get('prompt').value = 'Read that document.';
  await get('send').onclick();
  get('new').onclick();
  get('prompt').value = 'How does wind form?';
  await get('send').onclick();
  assert.match(payloads[0].context,/CANARY/);
  assert.equal(payloads[1].context,'');
  assert.deepEqual(payloads[1].history,[]);
});
