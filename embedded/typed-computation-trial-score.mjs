// Corrected retrospective evaluator. The original frozen run remains immutable.
export function cleanLines(input){
 if(Array.isArray(input)){if(!input.every(x=>typeof x==='string'))throw Error('expected string lines');return input.flatMap(cleanLines);}
 if(typeof input!=='string')throw Error('expected text or string array');
 return input.replace(/\*\*/g,'').trim().split('\n').map(line=>line.trim().replace(/^[-*]\s+/,'').replace(/\.$/,'').replace(/\s+/g,' ').toLowerCase()).filter(Boolean);
}
export function score(output,expected){
 const actual=cleanLines(output),wanted=cleanLines(expected);
 return {correct:wanted.length>0&&actual.length===wanted.length&&new Set(actual).size===actual.length&&new Set(wanted).size===wanted.length&&wanted.every(x=>actual.includes(x)),actual,wanted};
}
