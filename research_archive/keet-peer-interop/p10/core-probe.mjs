import { openKeetCore, callWithTimeout } from './src/keet-core-session.js'
let core
try {
  core=await openKeetCore({swarming:false})
  const result=await callWithTimeout('getRecentRooms',()=>core.api.core.getRecentRooms({limit:1}),20000)
  if(!result||!Array.isArray(result.rooms))throw new Error('unexpected reply')
  if(result.rooms.length!==0)throw new Error('fresh profile not empty')
  console.log(JSON.stringify({official_core_rpc:true,synthetic_profile:true,swarming:false,rooms:0}))
} catch(e) {console.log(JSON.stringify({official_core_rpc:false,reason:String(e?.message||e).slice(0,300),code:e?.code||null,stage:core?'rpc':'open',synthetic_only:true}));process.exitCode=1}
finally {if(core)await core.close()}
