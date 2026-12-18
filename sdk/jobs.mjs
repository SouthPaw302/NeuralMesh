// Server-side SDK / optional CLI. Owner credentials stay in the environment.
import {repoJob} from '../cloud/api/jobs.mjs';
import {pathToFileURL} from 'node:url';

export async function runJob(request) {
  return repoJob(request,process.env.NEURALMESH_JOBS_TOKEN || process.env.NEURALMESH_GITHUB_TOKEN);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [, , repo, op='inspect', value, ...rest] = process.argv;
  try {
    if (!repo || rest.length || (op === 'inspect' && value)) throw Error('Use REPO inspect | REPO status RUN | REPO OP BASE_SHA');
    const body = op === 'snapshot-status' ? {repo,op,base:value?.split(':')[0],run:Number(value?.split(':')[1])} : op === 'status' ? {repo,op,run:Number(value)} :
      op === 'inspect' ? {repo,op} : {repo,op,base:value};
    console.log(JSON.stringify(await runJob(body)));
  } catch (e) {
    console.error(e.message);
    process.exitCode = 1;
  }
}
