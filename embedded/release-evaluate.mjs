import fs from 'node:fs/promises';
import path from 'node:path';
import {cases, usable} from './release-cases.mjs';

const median = values => {
  if (values.some(x => !Number.isFinite(x))) return null;
  const sorted = [...values].sort((a, b) => a - b);
  return (sorted[Math.floor((sorted.length - 1) / 2)] + sorted[Math.floor(sorted.length / 2)]) / 2;
};
const ms = value => Number.isFinite(value) ? (value / 1000).toFixed(2) + ' s' : '—';
const base = process.env.BASE_COMMIT;
const head = process.env.ENGINE_COMMIT;
const directory = process.argv[2];
const results = {};
const failures = [];
const challengeOutcomes = {};
for (const [name, fixture] of Object.entries(cases)) {
  const pair = {};
  for (const [variant, commit] of [['main', base], ['candidate', head]]) {
    try {
      const file = path.join(directory, `release-${variant}-${name}`, 'release-result.json');
      const r = JSON.parse(await fs.readFile(file, 'utf8'));
      if (r.commit !== commit || r.variant !== variant || r.case !== name) throw Error('Report provenance mismatch');
      pair[variant] = {...r, firstUsableMs: usable(fixture, r.preview) ? r.preview.ms : usable(fixture, r.final) ? r.final.ms : null};
    } catch {
      failures.push(`${variant}/${name} report absent, invalid or from the wrong commit.`);
    }
  }
  results[name] = pair;
  if (!pair.candidate || !pair.main) continue;
  const {main, candidate} = pair;
  const finalPass = usable(fixture, candidate.final);
  const peersRan = Object.keys(candidate.timings).some(p => /^(?:worker|review)-|^synthesize$/.test(p));
  if (!finalPass) failures.push(`${name} candidate answer failed the rubric.`);
  if (candidate.preview && !usable(fixture, candidate.preview)) failures.push(`${name} published an unusable preview.`);
  if (fixture.ordinary && peersRan) {
    failures.push(`${name} consumed peer inference without source evidence.`);
  }
  if (fixture.cortexCheck) {
    if (!main.cortex || !candidate.cortex || !(fixture.context || candidate.evidence?.length)
      || main.cortex.evidenceSha !== candidate.cortex.evidenceSha || main.cortex.model !== candidate.cortex.model) {
      failures.push(`${name} lacks a matched Cortex control.`);
      continue;
    }
    const cortexPass = usable(fixture, candidate.cortex);
    if (fixture.cortexCheck === 'early-exit') {
      if (!cortexPass || candidate.final.origin !== 'independent-cortex' || candidate.final.output !== candidate.cortex.output
        || candidate.routing?.reason !== 'verified-source-answer' || peersRan || candidate.runnerProcessMs >= main.runnerProcessMs) {
        failures.push(`${name} did not preserve the correct Cortex answer while saving peer compute.`);
      }
    } else {
      if (candidate.routing?.assist !== true || !candidate.timings.synthesize) failures.push(`${name} did not exercise escalation.`);
      challengeOutcomes[name] = finalPass === cortexPass ? (finalPass ? 'both pass' : 'both fail')
        : (finalPass ? 'candidate improved the answer' : 'candidate regressed');
    }
  }
}

const ordinary = Object.entries(cases).filter(([, fixture]) => fixture.ordinary).map(([name]) => results[name]);
const first = {
  main: median(ordinary.map(pair => pair.main?.firstUsableMs)),
  candidate: median(ordinary.map(pair => pair.candidate?.firstUsableMs)),
};
const compute = Object.fromEntries(['main', 'candidate'].map(variant => [
  variant, ordinary.every(pair => Number.isFinite(pair[variant]?.runnerProcessMs))
    ? ordinary.reduce((sum, pair) => sum + pair[variant].runnerProcessMs, 0) : null,
]));
if (!(first.candidate !== null && first.main !== null && first.candidate < first.main)) {
  failures.push('Ordinary-case median time to a usable answer did not improve or was unmeasurable.');
}
if (!(compute.candidate !== null && compute.main !== null && compute.candidate < compute.main)) {
  failures.push('Ordinary-case summed runner process time did not improve or was unmeasurable.');
}

const lines = ['## NeuralMesh matched release check', '',
  `Main \`${base}\` and candidate \`${head}\``, '',
  '| Case | Main final | Cortex control | Candidate final | First usable main → candidate | Final main → candidate |',
  '| --- | --- | --- | --- | --- | --- |'];
for (const [name, pair] of Object.entries(results)) {
  const mark = response => response ? (usable(cases[name], response) ? 'pass' : 'fail') : '—';
  lines.push(`| ${name} | ${mark(pair.main?.final)} | ${mark(pair.candidate?.cortex)} | ${mark(pair.candidate?.final)} | ${ms(pair.main?.firstUsableMs)} → ${ms(pair.candidate?.firstUsableMs)} | ${ms(pair.main?.final?.ms)} → ${ms(pair.candidate?.final?.ms)} |`);
}
lines.push('', `Ordinary median first usable: ${ms(first.main)} → ${ms(first.candidate)}.`,
  `Ordinary summed runner process time: ${ms(compute.main)} → ${ms(compute.candidate)}.`, '',
  ...Object.entries(challengeOutcomes).map(([name, outcome]) => `Same-evidence challenge (${name}): ${outcome}.`),
  '',
  'Latency estimates follow the production job dependencies using measured phase durations on isolated case runners. They exclude GitHub queueing, artifact transfer and browser polling.',
  'Answers and phase durations are included in the artifact for factual review.', '',
  ...(failures.length ? failures.map(failure => '- ' + failure) : ['Automated checks passed.']));
const summary = lines.join('\n') + '\n';
console.log(summary);
if (process.env.GITHUB_STEP_SUMMARY) await fs.appendFile(process.env.GITHUB_STEP_SUMMARY, summary);
await fs.writeFile(path.join(process.env.RUNNER_TEMP, 'release-report.json'),
  JSON.stringify({base, head, results, first, compute, challengeOutcomes, failures}, null, 2));
if (failures.length) process.exitCode = 1;
