import {loadModel,encode} from './cognitive-router.mjs';
import {ipc} from './brain-maintenance.mjs';
const db=process.env.NEURALMESH_BRAIN_DB;
if(!db)throw Error('Private database unavailable');
let pipe;
try{
 const rows=await ipc('wiki-rows',db);
 if(rows.length>60)throw Error('Wiki batch bound');
 if(rows.length){
  pipe=await loadModel('embedding');
  const vectors=[];
  for(const row of rows)vectors.push({id:row.id,vector:await encode(pipe,row.title+' '+row.body)});
  await ipc('vectors',db,vectors);
 }
 console.log('WIKI_EMBEDDINGS_PERSISTED='+rows.length);
}finally{if(pipe)await pipe.dispose();}
