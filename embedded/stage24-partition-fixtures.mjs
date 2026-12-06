import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {AutoTokenizer} from '@huggingface/transformers';

const {embedding}=JSON.parse(await readFile(new URL('./verified-model-lock.json',import.meta.url),'utf8'));
const texts={
 short:'Rain falls.',
 related:'Water falls from dark clouds.',
 unrelated:'A banjo has strings.',
 truncated:'Rain evaporates, forms clouds, and returns as precipitation. '.repeat(15)
};
const tokenizer=await AutoTokenizer.from_pretrained(embedding.repo,{revision:embedding.revision});
function encode(texts){
 const result=tokenizer(texts,{padding:true,truncation:true,max_length:32,return_token_type_ids:true});
 const input_ids=result.input_ids.tolist().map(row=>row.map(Number));
 return {
  input_ids,
  attention_mask:result.attention_mask.tolist().map(row=>row.map(Number)),
  token_type_ids:result.token_type_ids?.tolist().map(row=>row.map(Number))??input_ids.map(row=>row.map(()=>0))
 };
}
const inputs=encode(Object.values(texts)),single=encode([texts.short]);
assert.equal(inputs.input_ids.length,4);
assert.equal(inputs.input_ids[0].length,32);
assert.equal(inputs.attention_mask.at(-1).reduce((a,b)=>a+b,0),32);
assert(inputs.attention_mask[0].includes(0));
assert(single.input_ids[0].length<32);
assert.deepEqual(inputs.input_ids[0].slice(0,single.input_ids[0].length),single.input_ids[0]);
await writeFile(process.argv[2],JSON.stringify({schema:'stage25-minilm-fixtures-v1',revision:embedding.revision,labels:Object.keys(texts),inputs,single})+'\n');
