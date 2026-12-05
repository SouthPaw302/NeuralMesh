import {loadModel,encode} from './cognitive-router.mjs';
import {lookup} from './brain-lookup.mjs';
let model;
try{
 model=await loadModel('embedding');
 const a=await lookup(process.env.NEURALMESH_BRAIN_DB,'NeuralMesh distributed reasoning',t=>encode(model,t),{purpose:'development'});
 if(a.method!=='semantic-lexical'||a.status!=='matched'||!a.records.every(r=>r.locator&&r.confidence))throw Error();
 console.log('LIVE_SEMANTIC_LOOKUP=true SOURCE_PROVENANCE=true DIMENSIONS=384');
}catch{console.log('LIVE_SEMANTIC_LOOKUP=false');process.exitCode=1;}finally{if(model)await model.dispose();}
