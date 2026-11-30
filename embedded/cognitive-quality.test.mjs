import {test} from 'node:test';
import assert from 'node:assert/strict';
import {arithmetic} from './fast-arithmetic.mjs';
import {choose,needsModels,needsBrain,needsLearnedRoute,normalizeOutput,answerFlags,conversationRole,generationBudget} from './cloud-executive.mjs';
const q=message=>({mode:'auto',context:'',message});
test('bounded exact arithmetic never evaluates code or word problems',()=>{
 for(const [x,y] of [['Calculate 19 times 37. Give only the numerical result.','703'],['What is -12 plus 5?','-7'],['42 divided by 6','7'],['1 divided by 8','0.125'],['-1 / 3','-1/3'],['15% of 80','12'],['999999999999 times 999999999999','999999999998000000000001']])assert.equal(arithmetic(x)?.answer,y,x);
 for(const x of ['1+2*3','3 + process.exit()','A machine makes 7 parts per minute. How many in 20 minutes?','2 ** 1000','3 + 5 and 4','1e3 + 2'])assert.equal(arithmetic(x),null,x);
 assert.equal(needsModels(q('Calculate 19 times 37.')),false);
 assert.equal(needsBrain(q('Calculate 19 times 37.')),false);
});
test('direct intent wins, learned routes remain bounded',()=>{
 for(const role of ['vision','coding','math','translation','embedding'])assert.equal(choose(q('Explain what a neural network is.'),role).role,'generation');
 assert.equal(choose(q('How many people live in Rome?'),'math').role,'generation');
 assert.equal(choose(q('Write a Python function to sort numbers.'),'vision').role,'coding');
 assert.equal(choose(q('Translate into English: Hola'),'generation').role,'translation');
 assert.equal(choose(q('Calculate 7 times 9'),'translation').role,'arithmetic');
 assert.equal(needsLearnedRoute(q('Explain why leaves change colour.')),false);
 assert.equal(needsBrain(q('Second Brain: graph')),true);
 assert.equal(needsModels(q('Second Brain: graph')),false);
 assert.equal(needsModels(q('Second Brain: remember: test')),true);
 assert.equal(conversationRole(q('Explain a neural network with an example.')),'coding');
});
test('output cleanup is constrained and example requests are screened',()=>{
 const f=String.fromCharCode(96).repeat(3),v=[{generated_text:'Here is code:\n'+f+'python\nreturn 1\n'+f+'\nWrong or unfinished explanation'}];
 assert.equal(normalizeOutput('coding','Write code',v)[0].generated_text,f+'python\nreturn 1\n'+f);
 assert.equal(normalizeOutput('coding','Write code and explain it',v),v);
 assert.equal(normalizeOutput('translation','Translate',[{translation_text:'Translated by: Hello.'}])[0].translation_text,'Hello.');
 assert(answerFlags('Explain a neural network with an example.','A neural network learns patterns.','generation').includes('missing-example'));
 assert(!answerFlags('Explain a neural network with an example.','A neural network learns patterns. For example, it can recognize handwritten numbers.','generation').includes('missing-example'));
});

test('preserve multiple code blocks and definition token budget',()=>{
 const f=String.fromCharCode(96).repeat(3),v=[{generated_text:f+'python\nx=1\n'+f+'\n'+f+'python\ny=2\n'+f}];
 assert.deepEqual(normalizeOutput('coding','Write two snippets',v),v);
 assert.equal(generationBudget(q('What is the difference between a map and a photograph?'),false),160);
});

test('ordinary definitions retain the original conversational model',()=>{assert.equal(conversationRole(q('Define an ecosystem.')),'generation');});
