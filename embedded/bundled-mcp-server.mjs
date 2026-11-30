import readline from 'node:readline';
const rl=readline.createInterface({input:process.stdin,crlfDelay:Infinity});
let initialized=false,ready=false;
const reply=(id,result)=>console.log(JSON.stringify({jsonrpc:'2.0',id,result}));
const err=(id,code,message)=>console.log(JSON.stringify({jsonrpc:'2.0',id,error:{code,message}}));
const number=x=>Number.isSafeInteger(x)&&Math.abs(x)<=1000000000;
for await(const line of rl){
 if(line.length>8192)break;
 let p;try{p=JSON.parse(line);}catch{err(null,-32700,'parse error');continue;}
 if(p.jsonrpc!=='2.0'){err(p.id??null,-32600,'invalid request');continue;}
 if(p.method==='initialize'&&!initialized){initialized=true;reply(p.id,{protocolVersion:'2025-06-18',capabilities:{tools:{}},serverInfo:{name:'neuralmesh-arithmetic',version:'1.0.0'}});}
 else if(p.method==='notifications/initialized'&&initialized&&p.id===undefined){ready=true;}
 else if(p.method==='tools/list'&&ready){reply(p.id,{tools:[{name:'add',description:'Add two bounded integers',inputSchema:{type:'object',properties:{a:{type:'integer',minimum:-1000000000,maximum:1000000000},b:{type:'integer',minimum:-1000000000,maximum:1000000000}},required:['a','b'],additionalProperties:false}}]});}
 else if(p.method==='tools/call'&&ready){
  const a=p.params?.arguments;
  if(p.params?.name!=='add'||!a||Object.keys(a).sort().join(',')!=='a,b'||!number(a.a)||!number(a.b)){err(p.id,-32602,'invalid arguments');continue;}
  reply(p.id,{content:[{type:'text',text:JSON.stringify({sum:a.a+a.b})}],isError:false});
 }else if(p.id!==undefined)err(p.id,-32601,'unsupported method or lifecycle');
}
