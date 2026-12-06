import os from 'node:os';
import {statfs} from 'node:fs/promises';

const reserve=256*1024*1024;
export async function runnerResources(dir){
 const disk=await statfs(dir);
 return {arch:os.arch(),platform:os.platform(),cpus:os.availableParallelism(),ram:os.totalmem(),free:os.freemem(),disk:disk.bavail*disk.bsize,measuredAt:Date.now()};
}

export function runnerPayloadLimit(resources){
 return Math.max(0,Math.min(resources.free-reserve,Math.floor(resources.disk/2)));
}
