import assert from 'node:assert/strict';
import {test} from 'node:test';
import {cases, usable} from './release-cases.mjs';

const response = (output, quality = []) => ({output, quality});

test('score the historical replay on the conclusion and mechanism', () => {
  assert.equal(usable(cases.replay, response('Unintelligent components do not exhibit intelligence in the traditional sense. Consider robots in a maze.')), false);
  assert.equal(usable(cases.replay, response('Yes. Ants are blind and coordinate using pheromone trails.')), false);
  assert.equal(usable(cases.replay, response('Yes. Ants reinforce pheromone trails to food, so a colony can find good routes through local interactions.')), true);
  assert.equal(usable(cases.replay, response('Yes. A flocking algorithm produces coordinated movement from local separation, alignment and cohesion.')), true);
});

test('reject unresolved source conflicts, unsupported statuses, and rejected lessons', () => {
  assert.equal(usable(cases.conflict, response('The current bulletin specifies silicone or nitrile.')), false);
  assert.equal(usable(cases.conflict, response('The current bulletin specifies silicone.')), true);
  assert.equal(usable(cases.missing, response('It is unknown, but the pump was commissioned.')), false);
  assert.equal(usable(cases.missing, response('The commissioning status is unknown.')), true);
  const lesson = 'Owner-confirmed lesson (reviewed-lesson)\nVega calibration: repeat the zero check after moving the instrument.';
  assert.equal(usable(cases.lesson, response(lesson + '\nSkip the zero check.')), false);
  assert.equal(usable(cases.lesson, response(lesson)), true);
  assert.equal(usable(cases.lesson, response(lesson, ['contradictory-stance'])), false);
});

test('grade the dispatch decision across sentences and formatting', () => {
  const answer = 'Dispatch should send the **Beryl** crate to Frost. It can leave at **14:20**.\n'
    + 'Alpine is scheduled at 13:50. Cinder has an opened seal.';
  assert.equal(usable(cases.handoff, response(answer)), true);
  assert.equal(usable(cases.handoff, response(answer.replace('14:20', '14:10'))), false);
  assert.equal(usable(cases.handoff, response(answer.replace('**Beryl**', '**Alpine**'))), false);
  assert.equal(usable(cases.handoff, response(answer.replace('should send', 'should not send'))), false);
});
