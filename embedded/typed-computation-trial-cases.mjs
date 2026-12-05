// Fresh authored pilot, frozen before any model execution. Public data only.
import {createState} from './typed-computation-state.mjs';
const F=(entity,field,revision='r3')=>({entity,field,revision});
const I=(value,unit='1')=>({kind:'integer',value,unit});
const D=(value,unit)=>({kind:'decimal',value,unit});
const B=value=>({kind:'boolean',value,unit:null});
const T=value=>({kind:'time',value,unit:'minute-of-day'});
const S=value=>({kind:'text',value,unit:null});
const O=(target,value)=>({type:'observation',target,value});
const R=(target,operator,...operands)=>({type:'rule',target,operator,operands});
const stock=field=>F('inventory',field),route=field=>F('shipment',field),auth=field=>F('release',field),sensor=field=>F('gauge',field),safe=field=>F('backup',field);
const fixture=(id,records,requested)=>({id,initial:createState({request:id,sources:[{name:id+'-records',revision:'r3',text:records.map(JSON.stringify).join('\n')}],requested}),question:'Answer this record-and-rule question: what are the values of '+requested.map(t=>t.entity+'.'+t.field+' ['+t.revision+']').join(', ')+'? Use only the supplied observation and rule records. Resolve exact entity, field and revision; do not guess missing or conflicting values. For each requested field return exactly one line in the format entity.field [revision]: value unit. Boolean values are Yes or No, time is HH:MM, omit unit for dimensionless or Boolean values. Use Unresolved for a missing or conflicting dependency. Do not include any other fields or commentary.',context:records.map(JSON.stringify).join('\n')});
export const cases=Object.fromEntries([
 fixture('inventory',[R(stock('remaining'),'subtract',stock('produced'),stock('shipped')),O(stock('batch-size'),I(7,'item')),O(stock('shipped'),I(13,'item')),O(stock('batches'),I(12)),R(stock('produced'),'multiply',stock('batches'),stock('batch-size')),O(F('inventory','shipped','r2'),I(21,'item'))],[stock('remaining'),stock('produced')]),
 fixture('shipment',[O(route('deadline'),T(900)),R(route('eligible'),'all',route('on-time'),route('cooled')),O(route('departure'),T(825)),O(route('cooled'),B(true)),R(route('arrival'),'add',route('departure'),route('duration')),O(route('duration'),I(55,'minute')),R(route('on-time'),'lte',route('arrival'),route('deadline'))],[route('arrival'),route('eligible')]),
 fixture('release',[O(auth('electrical'),S('R7')),R(auth('eligible'),'all',auth('matching'),auth('signed')),O(auth('signed'),B(true)),O(auth('mechanical'),S('R8')),R(auth('matching'),'equal',auth('mechanical'),auth('electrical')),O(F('release','electrical','r2'),S('R8'))],[auth('matching'),auth('eligible')]),
 fixture('gauge',[O(sensor('reference'),D('10.20','C')),R(sensor('within'),'lte',sensor('residual'),sensor('tolerance')),O(sensor('reading'),D('13.75','C')),O(sensor('tolerance'),D('2.5','C')),R(sensor('residual'),'subtract',sensor('reading'),sensor('reference'))],[sensor('residual'),sensor('within')]),
 fixture('conflict',[O(sensor('reading'),I(14,'C')),O(safe('ready'),B(true)),O(sensor('reference'),I(10,'C')),O(sensor('reading'),I(15,'C')),R(sensor('residual'),'subtract',sensor('reading'),sensor('reference'))],[sensor('residual'),safe('ready')]),
 fixture('missing',[O(route('departure'),T(500)),O(F('shipment','duration','r2'),I(40,'minute')),R(route('arrival'),'add',route('departure'),route('duration')),O(route('cooled'),B(false))],[route('arrival'),route('cooled')])
].map(x=>[x.id,x]));
