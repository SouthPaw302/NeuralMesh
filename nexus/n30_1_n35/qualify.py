import argparse,copy,json,os,sys,tempfile,subprocess,time,hashlib,uuid
from pathlib import Path
from lab_runtime import *
from engine import route_score
from federation import initialize
def rejects(fn):
    try:fn()
    except (ValueError,PermissionError,FileExistsError,KeyError):return True
    raise AssertionError('negative check accepted')
def fixture_router(checkpoint):
    if checkpoint:
        from restore import restore as restore_n20
        from federation import ANCHOR
        restore_n20(checkpoint,ANCHOR)
        return NeuralRouter.load(Path(checkpoint)/'neural-router.npz')
    r=NeuralRouter();r.fit(make_rows(TRAIN,'public-fixture',1));return r
def media_fixture(out):
    ff=shutil.which('ffmpeg')
    if not ff:return {'status':'unavailable'}
    f=out/'synthetic.mp4'
    subprocess.run([ff,'-hide_banner','-loglevel','error','-f','lavfi','-i','testsrc2=size=160x90:rate=12','-f','lavfi','-i','sine=frequency=440:sample_rate=44100','-t','1','-c:v','mpeg4','-c:a','aac','-threads','1',str(f)],check=True,timeout=30)
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(f)],timeout=10))
    kinds=sorted(s['codec_type'] for s in probe['streams']);assert kinds==['audio','video']
    return {'status':'fixture-rendered','streams':kinds,'bytes':f.stat().st_size,'sha256':sha_file(f)}
def prepare(out,checkpoint=None):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    root=out/'state';b=install(root,'neuralmesh',router=fixture_router(checkpoint));r=install(root,'godrender',scopes=['neuralmesh']);other=install(root,'libertydj')
    rows=make_rows(TEST,'verified',200)
    for row in rows:b.execute(row)
    bundle=b.export();msg=send(b,'godrender',bundle,'1'*32)
    ack=receive(r,msg,msg['sha256']);assert ack['inserted']==30 and receive(r,msg,msg['sha256'])['status']=='duplicate'
    assert rejects(lambda:receive(other,msg,msg['sha256']))
    fake=copy.deepcopy(msg);fake['data']['id']='2'*32;assert rejects(lambda:receive(r,fake,msg['sha256']))
    assert len(discover(r,'arithmetic','sum integers'))>0 and not discover(other,'arithmetic','sum integers')
    # Retrain verified project-owned arithmetic examples, separate new test phrases.
    train=[x['id'] for x in rows if x['kind']=='arithmetic']
    holdout=[{'id':'hold-'+str(i),'kind':'arithmetic','description':s,'payload':{'values':[9,i]}} for i,s in enumerate(['accumulate quantities','find the combined total','sum every entry','add integer amounts','calculate aggregate numbers'])]
    report=specialist(root,'neuralmesh','arithmetic',train,holdout)
    assert not report['promoted']
    assert rejects(lambda:specialist(root,'neuralmesh','arithmetic',train,[rows[0]]))
    resources=caps(out);requests=[{'id':r['id'],'kind':r['kind'],'model':'typed-v1','bytes':1024,'units':1,'priority':'normal'} for r in rows]
    plan=schedule(requests,resources,max_workers=4)
    assert sum(len(x['tasks']) for x in plan['groups'])+len(plan['deferred'])==30
    assert plan['bytes_reserved']<=plan['limit_bytes']
    dispatched=execute_plan(b,rows,plan);assert dispatched['verified']+len(plan['deferred'])==30 and b.export()==bundle
    limited=schedule(requests,{'cpu':1,'ram_available':1,'disk_available':1},max_workers=1,remote_budget=2);assert len(limited['deferred'])==30 and sum(x['remote_candidate'] for x in limited['deferred'])==2
    snap=snapshot(root,'neuralmesh',out/'snapshots');again=snapshot(root,'neuralmesh',out/'snapshots');assert snap==again
    assert rejects(lambda:restore(snap['path'],'0'*64,out/'invalid'))
    b2=restore(snap['path'],snap['anchor'],out/'restored');assert b2.export()==bundle and route_score(b2.router,rows)==route_score(b.router,rows)
    assert rejects(lambda:restore(snap['path'],snap['anchor'],out/'restored'))
    # Node host hook via actual process, explicitly consented, external denied.
    js=Path(__file__).with_name('agent-hook.mjs').resolve().as_uri()
    code=f"""import {{nexusAddition,nexusVerifiedTask}} from {json.dumps(js)};
    const env={{NEXUS_RUNTIME_ENABLED:'1',NEXUS_STATE_ROOT:{json.dumps(str(out/'hook'))},NEXUS_PYTHON:{json.dumps(sys.executable)}}};
    const q={{id:'00000000-0000-4000-8000-000000000030',message:'what is 14 + 27?',recordExperience:true}};
    for(const role of ['chat','specialist','swarm'])if(!(await nexusAddition(q,'41',role,env))?.verified)process.exit(1);
    if(await nexusAddition({{...q,externalProject:'other'}},'41','chat',env)!==null)process.exit(2);
    if(await nexusAddition({{...q,recordExperience:false}},'41','chat',env)!==null)process.exit(3);
    if(await nexusAddition(q,'41','chat',{{}})!==null)process.exit(4);
    if((await nexusAddition(q,'42','chat',env))?.verified!==false)process.exit(5);"""
    subprocess.run(['node','--input-type=module','-e',code],check=True,timeout=45)
    meta={'source_n20_restored':bool(checkpoint),'verified_tasks':30,'snapshot':snap,'export_sha':bundle['sha256'],'route_correct':route_score(b.router,rows),'mail_delivered':30,'duplicate_suppressed':True,'unauthorized_rejected':True,'discovery_hits':len(discover(r,'arithmetic','sum integers')),'model_candidate':report,'resources':resources,'schedule':plan,'scheduler_verified':dispatched['verified'],'scheduler_processes':len(dispatched['pids']),'restricted_deferred':len(limited['deferred']),'sdk_hook_roles':3,'media':media_fixture(out),'oauth_status':'not authorized or tested; no credentials accessed'}
    # Public runner transport consists of synthetic checkpoint with generated router; actual N20 weights used only local.
    json_new(out/'handoff.json',{'anchor':snap['anchor'],'sha256':snap['sha256'],'export_sha':bundle['sha256'],'route_correct':meta['route_correct']})
    shutil.copyfile(snap['path'],out/'checkpoint.zip')
    json_new(out/'evidence.json',meta);print(json.dumps(meta,indent=2))
def consume(archive,handoff,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True);m=load(handoff)
    assert sha_file(archive)==m['sha256'];b=restore(archive,m['anchor'],out/'state')
    assert b.export()['sha256']==m['export_sha']
    rows=make_rows(TEST,'verified',200);assert route_score(b.router,rows)==m['route_correct']
    for row in rows:b.execute(row,backend='local')
    assert b.export()['sha256']==m['export_sha']
    result={'restored_checkpoint_sha':m['sha256'],'verified':len(rows),'route_correct':m['route_correct'],'export_sha':m['export_sha'],'github_run':os.getenv('GITHUB_RUN_ID'),'github_job':os.getenv('GITHUB_JOB')}
    json_new(out/'evidence.json',result);print(json.dumps(result,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','consume']);p.add_argument('--out',required=True);p.add_argument('--checkpoint');p.add_argument('--archive');p.add_argument('--handoff');a=p.parse_args()
    if a.action=='prepare':prepare(a.out,a.checkpoint)
    else:consume(a.archive,a.handoff,a.out)
