// Additive provider registry; no credential storage, network login or automatic fallback.
import {NeuralMeshProject} from '../integration_81_90/mesh-client.mjs';
import {readFileSync} from 'node:fs';
const catalog=JSON.parse(readFileSync(new URL('./catalog.json',import.meta.url),'utf8'));
export function discover(capability){
 if(typeof capability!=='string'||!capability||capability.length>80)throw Error('invalid capability');
 return catalog.filter(x=>x.capabilities.includes(capability)).map(x=>({repo:x.repo??null,app:x.homepage??null,connection:x.connection,liveVerified:false,available:false}));
}
export function providers(){return [{id:'neuralmesh',state:'configuration_required'},{id:'chatgpt-plan',state:'disabled_pending_authorization'},{id:'openai-api',state:'disabled'}]}
export function connect(id,hostConfig){
 if(id!=='neuralmesh')throw Error('provider disabled');
 if(!hostConfig||hostConfig.enabled!==true)throw Error('connection not enabled');
 const entry=catalog.find(x=>x.name==='NeuralMesh');
 if(hostConfig.origin!==entry.homepage)throw Error('origin not in project catalog');
 return new NeuralMeshProject({origin:hostConfig.origin,project:hostConfig.project,token:hostConfig.token});
}
