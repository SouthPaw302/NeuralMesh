import {test} from 'node:test';
import assert from 'node:assert/strict';
import {key,seal,open,validate,auth,readZip} from './protocol.mjs';
const k=key('ab'.repeat(32)),id='01234567-0123-4123-8123-0123456789ab',q={id,mode:'auto',message:'hello',context:'',history:[]};
test('private roundtrip and authenticated request ID',()=>{const v=seal(q,k,id,'request');assert(!v.includes('hello'));assert.deepEqual(open(v,k,id,'request'),q);assert.throws(()=>open(v,k,id,'response'));assert.throws(()=>open(v,key('bc'.repeat(32)),id,'request'));assert.throws(()=>open(v,k,'different','request'));});
test('owner authorization and bounds',()=>{assert(auth('Bearer '+'x'.repeat(24),'x'.repeat(24)));assert(!auth('Bearer wrong','x'.repeat(24)));assert(!auth('Bearer x','x'));assert.equal(validate(q),q);assert.throws(()=>validate({...q,message:'x'.repeat(2001)}));assert.throws(()=>validate({...q,mode:'shell'}));assert.throws(()=>validate({...q,history:[{role:'system',content:'bad'}]}));assert.throws(()=>readZip(Buffer.from('not zip')));});
