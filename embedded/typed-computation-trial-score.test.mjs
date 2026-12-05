import {test} from 'node:test';
import assert from 'node:assert/strict';
import {score} from './typed-computation-trial-score.mjs';
const gold=['inventory.remaining [r3]: 71 item','inventory.produced [r3]: 84 item'];
test('two-field regression: arrays preserve line boundaries',()=>{assert(score(gold.join('\n'),gold).correct);assert(score(gold.slice().reverse().join('\n'),gold).correct);});
test('reject missing, duplicate, extra, wrong, joined and empty answers',()=>{for(const x of [gold[0],gold[0]+'\n'+gold[0],gold.join('\n')+'\nextra',gold.join(', '),gold.join('\n').replace('71','17'),''])assert(!score(x,gold).correct);assert(!score('',[]).correct);});
test('normalization remains the frozen contract',()=>assert(score('- **'+gold[0]+'**.\n* '+gold[1].toUpperCase(),gold).correct));
