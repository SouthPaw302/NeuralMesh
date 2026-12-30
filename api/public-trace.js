// Public, read-only, bounded projection of already-public workflow metadata.
// Never return raw upstream objects, error bodies, URLs, names, run IDs or logs.
const UPSTREAM='https://api.github.com/repos/SouthPaw302/NeuralMesh/actions';
const WORKFLOW='stage21-chat.yml';
const STATUS=new Set(['queued','in_progress','completed','waiting','pending','requested']);
const CONCLUSION=new Set(['success','failure','cancelled','timed_out','neutral','skipped','action_required','stale']);
const STAGES=['Protocol','Planning','Workers','Baseline','Review','Synthesis','Inference','Other'];
const MAX_RUNS=10,MAX_JOBS=100;
const phase=n=>typeof n==='string'?(/^protocol-test$/i.test(n)?'Protocol':/^(mesh-plan|mesh-retry-plan|mesh-accept)$/i.test(n)?'Planning':/^(Mesh worker [12] \/ |Unbatched control \/ |mesh-workers$|mesh-replacements$)/i.test(n)?'Workers':/^cortex-baseline$/i.test(n)?'Baseline':/^(Semantic peer review \/ |mesh-review$)/i.test(n)?'Review':/^mesh-synthesis$/i.test(n)?'Synthesis':/^(inference|synthetic-inference)$/i.test(n)?'Inference':'Other'):'Other';
const state=s=>STATUS.has(s)?s:'unknown';
const conclusion=s=>CONCLUSION.has(s)?s:null;
const count=rows=>({queued:rows.filter(r=>['queued','waiting','pending','requested'].includes(r.status)).length,running:rows.filter(r=>r.status==='in_progress').length,completed:rows.filter(r=>r.status==='completed').length,unknown:rows.filter(r=>!STATUS.has(r.status)).length});
const sampleTime=()=>new Date(Math.floor(Date.now()/60000)*60000).toISOString();
function durationBucket(run){const start=Date.parse(run.run_started_at??run.created_at),end=run.status==='completed'?Date.parse(run.updated_at):Date.now();if(!Number.isFinite(start)||!Number.isFinite(end)||end<start)return null;const minutes=(end-start)/60000;return minutes<1?'<1 min':minutes<5?'1–5 min':minutes<15?'5–15 min':minutes<60?'15–60 min':'60+ min';}
async function fetchJson(fetcher,url){
 const headers={'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','User-Agent':'NeuralMesh-public-telemetry'};
 // No caller-provided token, URL or query. Anonymous public metadata only.
 const response=await fetcher(url,{headers,signal:AbortSignal.timeout(6500),redirect:'error'});
 if(!response.ok)throw Error('PUBLIC_SOURCE_UNAVAILABLE');
 const declared=Number(response.headers.get('content-length')??0);if(declared>2_000_000)throw Error('BOUNDED_RESPONSE');
 const raw=await response.text();if(raw.length>2_000_000)throw Error('BOUNDED_RESPONSE');return JSON.parse(raw);
}
const base=()=>({schema:'nm.public-trace.v1',observedAt:sampleTime(),source:'public-workflow-metadata',sampleLimit:MAX_RUNS});
export async function collectPublicTrace(fetcher=globalThis.fetch){
 try{
  const data=await fetchJson(fetcher,UPSTREAM+'/workflows/'+WORKFLOW+'/runs?branch=main&event=workflow_dispatch&per_page='+MAX_RUNS);
  if(!Array.isArray(data.workflow_runs))throw Error('INVALID_SOURCE');
  const runs=data.workflow_runs.slice(0,MAX_RUNS).filter(r=>r&&r.head_branch==='main'&&r.event==='workflow_dispatch'&&Number.isSafeInteger(r.id)&&r.id>0);
  const selected=runs.find(r=>r.status==='in_progress')??runs.find(r=>['queued','pending','waiting','requested'].includes(r.status))??runs[0];
  const counters=count(runs);const recent={...counters,success:runs.filter(r=>r.status==='completed'&&r.conclusion==='success').length,unsuccessful:runs.filter(r=>r.status==='completed'&&['failure','cancelled','timed_out','action_required','stale'].includes(r.conclusion)).length};
  let stages=[],detail='none';
  if(selected){try{
    const j=await fetchJson(fetcher,UPSTREAM+'/runs/'+selected.id+'/jobs?filter=latest&per_page='+MAX_JOBS);
    if(!Array.isArray(j.jobs))throw Error('INVALID_SOURCE');const rows=j.jobs.slice(0,MAX_JOBS).filter(x=>x&&typeof x==='object');
    stages=STAGES.map(label=>{const classified=rows.filter(x=>phase(x.name)===label);return {phase:label,...count(classified)};}).filter(x=>x.queued+x.running+x.completed+x.unknown>0);
    detail=Number.isSafeInteger(j.total_count)&&j.total_count>MAX_JOBS?'partial':'available';
   }catch{detail='unavailable';}}
  return {...base(),available:true,recent,selected:selected?{status:state(selected.status),conclusion:conclusion(selected.conclusion),duration:durationBucket(selected),detail}:null,stages};
 }catch{return {...base(),available:false,recent:null,selected:null,stages:[]};}
}
export default async function handler(req,res){
 res.setHeader('X-Content-Type-Options','nosniff');res.setHeader('Referrer-Policy','no-referrer');
 if(req.method!=='GET'){res.setHeader('Allow','GET');res.setHeader('Cache-Control','no-store');return res.status(405).json({error:'Method not allowed'});}
 // Reject arbitrary query strings to keep the public CDN cache bounded.
 if(req.query&&Object.keys(req.query).length){res.setHeader('Cache-Control','no-store');return res.status(400).json({error:'No parameters accepted'});}
 const trace=await collectPublicTrace();res.setHeader('Cache-Control',trace.available?'public, max-age=0, s-maxage=150, stale-while-revalidate=120':'public, max-age=0, s-maxage=60');return res.status(trace.available?200:503).json(trace);
}
