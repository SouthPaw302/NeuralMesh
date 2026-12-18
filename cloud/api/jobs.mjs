import {prepare,label} from '../lib/repo-snapshot.mjs';
// Owner-only GitHub CI. No model text, project inference tokens or arbitrary workflow inputs.
import {createHash, timingSafeEqual} from 'node:crypto';

const owner = 'SouthPaw302';
const ownerId = 103312472;
const sha = /^[0-9a-f]{40}$/;
const name = /^[A-Za-z0-9_.-]{1,100}$/;
const digest = s => createHash('sha256').update(s).digest();
class Problem extends Error {
  constructor(status, message) { super(message); this.status = status; }
}
function requireValue(ok, status, message) {
  if (!ok) throw new Problem(status, message);
}

function routes(repo) {
  const map = new Map([['check', ['agent-check.yml', {}]]]);
  if (repo === 'GodRender') map.set('score-fixture', ['godrender-score-specialist.yml', {fixture:true}]);
  if (repo === 'Libertas0') {
    map.set('sync-soak', ['sync-soak-v3.yml', {}]);
    map.set('automix-test', ['automix-transition.yml', {}]);
  }
  return map;
}

export async function repoJob(body, token, transport=fetch, secret=process.env.NEURALMESH_BRIDGE_KEY) {
  requireValue(token, 503, 'runner-credential-missing');
  requireValue(body && Object.getPrototypeOf(body) === Object.prototype, 400, 'object-required');
  const {repo, op, base, run} = body;
  requireValue(typeof repo === 'string' && name.test(repo) && !repo.includes('..') && repo !== '.', 400, 'invalid-repository');
  const table = routes(repo);
  const expected = op === 'snapshot-status' ? 'base,op,repo,run' : op === 'inspect' ? 'op,repo' : op === 'status' ? 'op,repo,run' : 'base,op,repo';
  requireValue(Object.keys(body).sort().join(',') === expected, 400, 'invalid-fields');
  if (op === 'snapshot-status') requireValue(typeof base === 'string' && sha.test(base),400,'invalid-base');
  if (op === 'status' || op === 'snapshot-status') requireValue(Number.isSafeInteger(run) && run > 0, 400, 'invalid-run');
  else if (op !== 'inspect') {
    requireValue((op === 'snapshot' || table.has(op)) && typeof base === 'string' && sha.test(base), 400, 'invalid-operation-or-base');
  }
  const full = owner + '/' + repo;
  const root = 'https://api.github.com/repos/' + full;
  async function gh(path, data, optional=false, destination=root) {
    const sending = data !== undefined;
    let response;
    try {
      response = await transport(destination + path, {
        method: sending ? 'POST' : 'GET', redirect:'error', cache:'no-store',
        signal:AbortSignal.timeout(7000),
        headers:{Authorization:'Bearer ' + token, Accept:'application/vnd.github+json',
          'Content-Type':'application/json','X-GitHub-Api-Version':'2026-03-10'},
        body:sending ? JSON.stringify(data) : undefined
      });
    } catch {
      throw new Problem(502, sending ? 'dispatch-unconfirmed-do-not-retry' : 'github-unreachable');
    }
    if (response.status === 404 && optional) return null;
    if ([401,403,404].includes(response.status)) throw new Problem(response.status, 'github-denied-or-missing');
    requireValue(response.ok, 502, sending ? 'dispatch-unconfirmed-do-not-retry' : 'github-error');
    try { return await response.json(); }
    catch { throw new Problem(502, sending ? 'dispatch-unconfirmed-do-not-retry' : 'invalid-response'); }
  }
  const info = await gh('');
  requireValue(info.full_name === full && info.owner?.id === ownerId && info.owner?.type === 'User',
    403, 'ownership-mismatch');
  const mesh='https://api.github.com/repos/SouthPaw302/NeuralMesh';
  const snapshotPath='/actions/workflows/repository-snapshot.yml';
  if (op === 'snapshot-status' || op === 'snapshot')
    requireValue(typeof secret==='string' && /^[a-fA-F0-9]{64}$/.test(secret),503,'missing-bridge-key');
  if (op === 'snapshot-status') {
    const row=await gh('/actions/runs/'+run,undefined,false,mesh);
    requireValue(row.id===run && row.path==='.github/workflows/repository-snapshot.yml' &&
      row.event==='workflow_dispatch' && row.head_branch==='main' &&
      row.display_title==='Snapshot '+label(secret,full,base),403,'snapshot-mismatch');
    return {repo,base,run,status:row.conclusion||row.status};
  }
  if (op === 'status') {
    const result = await gh('/actions/runs/' + run);
    requireValue(result.id === run && result.event === 'workflow_dispatch' &&
      result.head_branch === 'main' && [...table.values()].some(([file]) =>
        result.path === '.github/workflows/' + file), 403, 'not-an-approved-run');
    return {repo, run, base:result.head_sha, status:result.conclusion || result.status,
      url:'https://github.com/' + full + '/actions/runs/' + run};
  }
  requireValue(!info.archived && !info.disabled && info.default_branch === 'main',409,'unsupported-repository');
  const tip = (await gh('/branches/main', undefined, true))?.commit?.sha;
  requireValue(typeof tip === 'string' && sha.test(tip),409,'no-main');
  const enabled = async file => {
    const workflow = await gh('/actions/workflows/' + file, undefined, true);
    return workflow?.state === 'active' && workflow.path === '.github/workflows/' + file;
  };
  if (op === 'inspect') {
    const available = await Promise.all([...table].map(async ([key,[file]]) =>
      await enabled(file) ? key : null));
    if (typeof secret==='string' && /^[a-fA-F0-9]{64}$/.test(secret) &&
        (await gh(snapshotPath,undefined,true,mesh))?.state==='active') available.push('snapshot');
    return {repo, base:tip, operations:available.filter(Boolean), issues:info.has_issues === true};
  }
  requireValue(tip === base,409,'stale-main');
  if (op==='snapshot') {
    const commit=await gh('/git/commits/'+base);
    requireValue(commit.sha===base && sha.test(commit.tree?.sha),409,'invalid-commit');
    const tree=await gh('/git/trees/'+commit.tree.sha);
    requireValue(tree.sha===commit.tree.sha,409,'invalid-tree');
    let inputs;
    try { inputs=prepare(secret,full,base,tree); }
    catch { throw new Problem(422,'unsupported-snapshot'); }
    const result=await gh(snapshotPath+'/dispatches',{ref:'main',inputs},false,mesh);
    const id=result.workflow_run_id;
    requireValue(Number.isSafeInteger(id) && id>0,502,'dispatch-unconfirmed-do-not-retry');
    return {repo,base,run:id,status:'submitted',url:'https://github.com/SouthPaw302/NeuralMesh/actions/runs/'+id};
  }
  const [file,inputs] = table.get(op);
  requireValue(await enabled(file),409,'workflow-unavailable');
  const result = await gh('/actions/workflows/' + file + '/dispatches',{ref:'main',inputs});
  const id = result.workflow_run_id;
  requireValue(Number.isSafeInteger(id) && id > 0,502,'dispatch-unconfirmed-do-not-retry');
  return {repo, requestedBase:tip, run:id, status:'submitted',
    url:'https://github.com/' + full + '/actions/runs/' + id};
}

export default async function handler(req,res) {
  res.setHeader('Cache-Control','no-store');
  const send = (status, data) => res.status(status).json(data);
  if (req.method !== 'POST') return send(405,{error:'post-only'});
  if (process.env.VERCEL_ENV && (process.env.VERCEL_ENV !== 'production' ||
      process.env.VERCEL_GIT_COMMIT_REF !== 'main')) return send(403,{error:'not-production-main'});
  const secret = process.env.NEURALMESH_ACCESS_TOKEN;
  if (!secret || secret.length < 24) return send(503,{error:'owner-auth-unavailable'});
  const supplied = req.headers.authorization;
  if (typeof supplied !== 'string' || !timingSafeEqual(digest(supplied),digest('Bearer ' + secret)))
    return send(401,{error:'owner-only'});
  try {
    const body = typeof req.body === 'string' ? JSON.parse(req.body) : req.body;
    const data = await repoJob(body, process.env.NEURALMESH_JOBS_TOKEN || process.env.NEURALMESH_GITHUB_TOKEN);
    return send(data.status === 'submitted' ? 202 : 200, data);
  } catch (err) {
    if (err instanceof Problem) return send(err.status, {error:err.message});
    return send(400,{error:'invalid-request'});
  }
}
