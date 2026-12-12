// Local-only text generation bridge for the original Python RSI loop.
import {createInterface} from 'node:readline';
import {performance} from 'node:perf_hooks';
import assert from 'node:assert/strict';
import {loadModel,lock} from './cognitive-router.mjs';
const start=performance.now();
const pipe=await loadModel('generation');
const emit=x=>console.log('LDV_JSON '+JSON.stringify(x));
emit({ready:true,model:lock.generation,device:'cpu',load_ms:performance.now()-start});
try {
 for await (const line of createInterface({input:process.stdin,crlfDelay:Infinity})) {
  const req=JSON.parse(line);
  assert.equal(typeof req.system,'string'); assert.equal(typeof req.user,'string');
  const prompt=pipe.tokenizer.apply_chat_template([{role:'system',content:req.system},{role:'user',content:req.user}],{tokenize:false,add_generation_prompt:true});
  const t=performance.now();
  const result=await pipe(prompt,{max_new_tokens:48,do_sample:false,return_full_text:false});
  const output=result[0].generated_text.trim();
  assert(output.length>0,'Model emitted no text');
  emit({id:req.id,text:output,tokens:pipe.tokenizer.encode(output).length,ms:performance.now()-t});
 }
} finally {await pipe.dispose();}
