import test from 'node:test';
import assert from 'node:assert/strict';
import {formalProblem,formalForRequest,verifyFormalAnswer,formalNote,checkedCandidate} from './mesh-chat-formal.mjs';
import {benchmarkCase,benchmarkScore} from './stage26-benchmark.mjs';
const cases=[
  [
    "Determine the schedule under these constraints: X, Y, Z and W each work exactly one of four consecutive shifts. W works first. Y works immediately before Z. X works after Z. Give the order in one sentence only.",
    "The order is W, Y, Z, X.",
    "The order is W, Z, Y, X."
  ],
  [
    "Determine the schedule under these constraints: Alice, Bob and Cara each occupy exactly one of three consecutive positions. Bob is last. Alice is immediately after Cara. State the order.",
    "The order is Cara, Alice, Bob.",
    "The order is Alice, Cara, Bob."
  ],
  [
    "Solve under these rules: A shopkeeper bought 31 apples, sold 8, and received 4 more. How many apples remain? Reply with one sentence only.",
    "The shopkeeper has 27 apples remaining.",
    "The shopkeeper has 28 apples remaining."
  ],
  [
    "Solve under these rules: A baker baked 20 loaves, sold 7, and baked 2 more. A jar holding 42 flowers broke. Flowers and jars do not affect bread inventory. How many loaves remain? Reply with one sentence only.",
    "The baker initially had 20 loaves, sold 7 to leave 13, then baked 2 more to reach a total of 15 loaves, so 15 loaves remain.",
    "The baker initially had 20 loaves, sold 7 to leave 14, then baked 2 more to reach a total of 15 loaves, so 15 loaves remain."
  ],
  [
    "Solve this price problem under these rules: before tax, a book and a pen together cost $3.00. The book costs $1.40 more than the pen. Sales tax is 5% on each item. Do not round to whole cents. What is the pen's price including tax? Reply with one sentence only.",
    "The pen costs $0.84 including tax.",
    "The pen costs $0.80 including tax."
  ],
  [
    "Analyze these rules in order: Rule 1: archived files go to Tier X. Rule 2: encrypted files go to Tier Y. Rule 3: encrypted files marked urgent go to Tier Z, overriding Rule 2. The file is encrypted and urgent. Which tier receives it? Reply with one sentence only.",
    "The file goes to Tier Z.",
    "The file goes to Tier Y."
  ]
];
test('unseen entities, stock counts, prices and rule destinations are computed from premises',()=>{
 for(const [q,yes,no] of cases){const p=formalProblem(q);assert(p);assert.equal(p.status,'unique');assert(verifyFormalAnswer(p,yes));assert(!verifyFormalAnswer(p,no));assert(verifyFormalAnswer(p,p.answer));}
});
test('unsupported constraints abstain and context does not get silently discarded',()=>{
 for(const q of ["Determine the schedule under these constraints: A, B and C each work exactly one of three consecutive shifts. A works first. B works before C. C prefers nights. Give the order in one sentence only.","Solve under these rules: A baker baked 12 loaves, sold 5, and baked 3 more. A vase holding 9 loaves broke. Loaves and vases do not affect bread inventory. How many loaves remain? Reply with one sentence only.","Solve under these rules: A baker baked 12 loaves, sold 20, and baked 3 more. How many loaves remain? Reply with one sentence only."])assert.equal(formalProblem(q),null);
 assert.equal(formalForRequest({mode:'auto',message:cases[0][0],context:'other data',history:[]}),null);
 assert.equal(formalForRequest({mode:'auto',message:cases[0][0],context:'',history:[{role:'user',content:'other data'}]}),null);
});
test('inconsistent and nonunique schedules do not invent a unique order',()=>{
 const a=formalProblem("Determine the schedule under these constraints: A, B and C each work exactly one of three consecutive shifts. A works first. Give the order in one sentence only."),b=formalProblem("Determine the schedule under these constraints: A, B and C each work exactly one of three consecutive shifts. A works first. B works first. Give the order in one sentence only.");
 assert.equal(a.status,'ambiguous');assert.equal(b.status,'inconsistent');assert(!verifyFormalAnswer(a,'The order is A, B, C.'));assert(!verifyFormalAnswer(b,'The order is A, B, C.'));
});
test('incorrect generated schedules fail delivery verification while raw control stays unchanged',()=>{
 const p=formalProblem(benchmarkCase('shifts').prompt),raw={text:'The schedule is A, D, C, B.',flags:[]};
 assert.deepEqual(checkedCandidate(p,raw).flags,['formal-constraint-violation']);assert.deepEqual(raw.flags,[]);
 assert.equal(checkedCandidate(p,{text:p.answer,flags:[]}).flags.length,0);assert(formalNote(p).includes(p.answer));
});
test('one-sentence bakery proofs require correct operations and intermediate balances',()=>{
 const f=benchmarkCase('bakery');
 for(const a of ["The baker initially had 12 loaves, sold 5 to leave 7, then baked 3 more to reach a total of 10 loaves, so 10 loaves remain.","The baker started with 12 loaves, sold 5 to have 7 left, then baked 3 more to reach a total of 10 loaves, so 10 loaves remain.","12 - 5 + 3 = 10 loaves remain."])assert(benchmarkScore(f,a));
 assert(!benchmarkScore(f,'The baker initially had 12 loaves, sold 5 to leave 9, then baked 3 more to reach a total of 10 loaves, so 10 loaves remain.'));
 assert(!benchmarkScore(f,'10 loaves remain. 9 flowers remain.'));
});
test('original references remain valid and decimal tax rejects incorrect units and rounding',()=>{
 for(const id of ['surgeon','bakery','shifts','storage','bat']){const f=benchmarkCase(id);for(const a of f.expected)assert(benchmarkScore(f,a),a);}
 const f=benchmarkCase('bat');assert(benchmarkScore(f,'5.5¢.'));assert(!benchmarkScore(f,'The ball costs $0.06.'));assert(!benchmarkScore(f,'The ball costs 0.055 cents.'));
});
