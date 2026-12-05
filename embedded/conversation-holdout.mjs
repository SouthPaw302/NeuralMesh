// Exercise the real sealed runtime with public fixtures and a disposable database.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {createHash, randomBytes, randomUUID} from 'node:crypto';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {cases} from './conversation-holdout-cases.mjs';

const [name, variant] = process.argv.slice(2);
const fixture = cases[name];
assert(fixture && ['main', 'candidate'].includes(variant), 'Unknown release case or variant');
const root = path.resolve(process.env.ENGINE_ROOT ?? '.');
const commit = process.env.ENGINE_COMMIT;
assert.match(commit ?? '', /^[a-f0-9]{40}$/);
const {seal, open} = await import(pathToFileURL(path.join(root, 'cloud/lib/protocol.mjs')));
const {meshTier} = await import(pathToFileURL(path.join(root, 'embedded/mesh-chat-contract.mjs')));
const workingDirectory = process.cwd();
process.chdir(path.join(root, 'embedded'));
const {unwrap} = await import('./experiential-memory.mjs');
process.chdir(workingDirectory);
const temp = await fs.mkdtemp(path.join(process.env.RUNNER_TEMP || os.tmpdir(), 'mesh-release-'));
const id = randomUUID(), key = randomBytes(32);
const run = process.env.GITHUB_RUN_ID ?? 'release-local';
const request = {id, mode: 'auto', message: fixture.question, context: fixture.context ?? '', history: fixture.history ?? [], issued: Date.now(), recordExperience: false};
const db = fixture.brain ? path.join(temp, 'brain.sqlite3') : '';
const outputs = path.join(temp, 'outputs');
const env = {...process.env, RUNNER_TEMP: temp, GITHUB_OUTPUT: outputs, GITHUB_RUN_ID: run,
  GITHUB_SHA: commit, MESH_SYNTHETIC: 'false', NEURALMESH_BRIDGE_KEY: key.toString('hex'),
  MESH_REQUEST_ID: id, MESH_ENVELOPE: seal(request, key, id, 'request'), BRAIN_WRITE: 'false',
  NEURALMESH_BRAIN_DB: db, RUNTIME_FETCH_MODELS: '1'};
const timings = {};

async function call(program, args, cwd, phase) {
  const started = performance.now();
  const child = spawn(program, args, {cwd, env, stdio: 'inherit'});
  const timer = setTimeout(() => child.kill(), 650000);
  try {
    await new Promise((resolve, reject) => {
      child.once('error', reject);
      child.once('close', (code, signal) => code === 0 ? resolve() : reject(Error(`${phase} failed (${code ?? signal})`)));
    });
    timings[phase] = Math.round(performance.now() - started);
  } finally {
    clearTimeout(timer);
  }
}

function phase(name, slot) {
  const args = slot === undefined ? [name] : [name, slot];
  return call(process.execPath, ['mesh-chat-runtime.mjs', ...args], path.join(root, 'embedded'), args.join('-'));
}

async function read(relative, type, optional = false) {
  const sealed = await fs.readFile(path.join(temp, relative), 'utf8').catch(error => {
    if (optional && error.code === 'ENOENT') return null;
    throw error;
  });
  return sealed === null ? null : open(sealed.trim(), key, id, type);
}

function measured(response, ms) {
  if (!response) return null;
  return {output: response.output ?? response.text ?? '', quality: response.quality ?? response.flags ?? [],
    modelCalls: (response.trace?.length ?? 0) + (response.operations?.length ?? 0),
    role: response.role ?? null, origin: response.origin ?? null, error: response.error ?? null, ms};
}

function maximum(prefix) {
  return Math.max(0, ...Object.entries(timings).filter(([key]) => key.startsWith(prefix)).map(([, ms]) => ms));
}

async function benchmark() {
  if (db) {
    await call('python', ['-B', '-m', 'embedded.release_fixture_brain', db, name],
      fileURLToPath(new URL('../', import.meta.url)), 'fixture');
    delete timings.fixture;
  }
  const tier = meshTier(request);
  let preview = null, cortex = null, evidence = null, meshDiagnostics = null, routing = null, finalMs;
  if (tier === 0) {
    await call(process.execPath, ['cloud-chat.mjs'], path.join(root, 'embedded'), 'direct');
    finalMs = timings.direct;
  } else {
    await phase('plan');
    const kind = part => `mesh-chat-${run}-${commit}-${part}`;
    const wrappedPlan = await read('mesh-plan/plan.txt', kind('plan'));
    const plan = unwrap(wrappedPlan);
    assert.equal(plan.id, id);
    assert.equal(plan.commit, commit);
    await phase('cortex-baseline');
    const lines = (await fs.readFile(outputs, 'utf8')).trim().split('\n');
    const vars = Object.fromEntries(lines.map(line => line.split(/=(.*)/s, 2)));
    const assist = variant === 'main' || vars.assist === 'true';
    if (variant === 'candidate') assert.match(vars.assist, /^(true|false)$/);
    const baseline = unwrap(await read('cortex-baseline/baseline.txt', kind('cortex-baseline')));
    assert.equal(baseline.planHash, wrappedPlan.sha256);
    assert.equal(baseline.commit, commit);
    routing = baseline.routing ?? null;
    if (variant === 'candidate') assert.equal(routing.assist, assist);
    const baselineMs = timings.plan + timings['cortex-baseline'];
    evidence = plan.records.map(({title, body, confidence, locator, revision}) => ({title, body, confidence, locator, revision}));
    cortex = {...measured(baseline, baselineMs), model: baseline.model,
      evidenceSha: createHash('sha256').update(JSON.stringify([request.context,evidence])).digest('hex')};
    preview = measured(await read('cortex-preview/response.txt', 'response-preview', true), baselineMs);
    if (assist) {
      for (const slot of JSON.parse(vars.slots)) await phase('worker', slot);
      await fs.rename(path.join(temp, 'mesh-worker'), path.join(temp, 'mesh-workers'));
      for (const slot of JSON.parse(vars.review_slots)) await phase('review', slot);
      await fs.rename(path.join(temp, 'mesh-review'), path.join(temp, 'mesh-reviews'));
      await phase('synthesize');
    }
    const peerMs = maximum('worker-') + maximum('review-');
    const inferenceMs = variant === 'main'
      ? Math.max(timings['cortex-baseline'], peerMs) : timings['cortex-baseline'] + peerMs;
    finalMs = timings.plan + inferenceMs + (timings.synthesize ?? 0);
  }
  const response = await read('response.txt', 'response');
  assert.equal(response.id, id);
  assert.equal(response.commit, commit);
  if (response.cognition) {
    meshDiagnostics = {quorum: response.cognition.communication.quorum,
      selection: response.cognition.synthesis.selection, attempts: response.cognition.synthesisAttempts};
  }
  const final = measured(response, finalMs);
  const report = {variant, commit, case: name, tier, final, preview, cortex, evidence, meshDiagnostics, routing, timings,
    runnerProcessMs: Object.values(timings).reduce((sum, ms) => sum + ms, 0)};
  await fs.writeFile(path.resolve(process.env.RELEASE_RESULT ?? 'release-result.json'), JSON.stringify(report, null, 2));
  console.log(JSON.stringify(report));
}

try {
  await benchmark();
} finally {
  await fs.rm(temp, {recursive: true, force: true});
}
