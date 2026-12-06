const roles=new Set(['generation','translation','sentiment','entities','math','coding','reasoning','embedding']);
const digest=/^[0-9a-f]{64}$/;
const revision=/^[0-9a-f]{40}$/;

export function browserHint(query){
 const hint=query.browserHint;
 if(query.mode!=='auto'||query.context||query.history?.length||query.memory?.length||query.feedback?.length) return null;
 if(hint?.version!==1||!roles.has(hint.role)||typeof hint.revision!=='string'||typeof hint.checkpoint!=='string'||!revision.test(hint.revision)||!digest.test(hint.checkpoint)) return null;
 return {version:1,role:hint.role,revision:hint.revision,checkpoint:hint.checkpoint};
}

// Compare the device suggestion without replacing server routing.
export function compareBrowserHint(query,encoder,checkpoint,role){
 const hint=browserHint(query);
 if(!hint)return null;
 if(hint.revision!==encoder.revision||hint.checkpoint!==checkpoint?.sha256)return 'stale-checkpoint';
 if(!role)return 'server-classifier-unused';
 return hint.role===role?'agreed':'disagreed';
}
