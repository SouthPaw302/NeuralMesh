"""No live credentials. Synthetic fixtures; optional restored N20 source."""
import argparse,copy,json,tempfile,time,statistics,subprocess,sys
from pathlib import Path
from federation import Brain,initialize,packet,fingerprint,NeuralRouter,LABELS
from engine import make_rows,TRAIN,TEST,route_score,receipt_for
def reject(fn,err=(ValueError,PermissionError,RuntimeError)):
    try:fn()
    except err:return True
    raise AssertionError('expected rejection')
def qualify(root,checkpoint=None):
    t=time.perf_counter();root=Path(root);root.mkdir(parents=True,exist_ok=True)
    a=initialize(root,'neuralmesh',checkpoint) if checkpoint else Brain(root,'neuralmesh',NeuralRouter())
    b=Brain(root,'godrender',allowed_sources=['neuralmesh']);c=Brain(root,'libertydj')
    rows=make_rows(TEST,'n29',200);local=[];remote=[];equal=0
    for row in rows:
        start=time.perf_counter();p=a.execute(row,role='chat');local.append((time.perf_counter()-start)*1000)
        # actual separate process for representative six categories
        if row['id'].endswith('-0'):
            start=time.perf_counter();q=a.execute(row,role='swarm',backend='process');remote.append((time.perf_counter()-start)*1000);assert p==q;equal+=1
    assert len(a.rows())==30
    assert not b.rows() and not c.rows()
    bundle=a.export()
    assert b.ingest(bundle,expected_sha=bundle['sha256'])==30
    assert b.ingest(bundle,expected_sha=bundle['sha256'])==0
    assert reject(lambda:c.ingest(bundle,expected_sha=bundle['sha256']))
    fake=copy.deepcopy(bundle);fake['data']['packets'][0]['data']['receipt']['result']={'wrong':1}
    fake['data']['packets'][0]['sha256']=fingerprint(fake['data']['packets'][0]['data'])
    fake['sha256']=fingerprint(fake['data'])
    assert reject(lambda:b.ingest(fake,expected_sha=fake['sha256']))
    assert reject(lambda:b.ingest(bundle,expected_sha='0'*64))
    assert reject(lambda:a.execute(rows[0],backend='github'))
    assert reject(lambda:a.execute(rows[0],backend='openai'))
    assert reject(lambda:a.execute(rows[0],role='unknown'))
    assert b.export()['data']['packets']==[]
    # Restore project-owned state to separate directory and compare.
    restored=Brain(root/'restore','neuralmesh')
    assert restored.ingest(bundle,expected_sha=bundle['sha256'])==30
    assert restored.export()==bundle
    assert Brain(root,'neuralmesh').export()==bundle
    # SDK exercises actual Node -> Python subprocess using specialist + chat.
    js=Path(__file__).with_name('sdk.mjs').resolve().as_uri()
    code=f"""import {{NexusClient}} from {json.dumps(js)};
    const c=new NexusClient({{root:{json.dumps(str(root))},project:'sdk-fixture',python:{json.dumps(sys.executable)}}});
    let row={json.dumps(rows[0])}; let a=await c.execute(row,{{role:'specialist'}});let b=await c.execute(row,{{role:'chat'}});
    if(a.sha256!==b.sha256||(await c.export()).data.packets.length!==1)process.exit(2);"""
    subprocess.run(['node','--input-type=module','-e',code],check=True,timeout=40)
    before=after=learned=None
    if checkpoint:
        holdout={k:[v+' please' for v in vs] for k,vs in TRAIN.items()}
        # Different descriptions, but overlapping training vocabulary; not independent general reasoning.
        holdout=make_rows(holdout,'n29-holdout',400)
        before=route_score(a.router,holdout)
        learned=a.learn()
        after=route_score(a.router,holdout)
        a.save_router(root/'neuralmesh'/'incremental.npz')
        assert route_score(NeuralRouter.load(root/'neuralmesh'/'incremental.npz'),holdout)==after
        assert a.learn()==0
    collaboration=None
    if checkpoint:
        cb=initialize(root,'collaboration',checkpoint)
        examples=[{'id':f'collab-a-{i}','kind':'arithmetic','description':'sum these integers','payload':{'values':[i,-i,7]}} for i in range(12)]
        examples += [{'id':f'collab-t-{i}','kind':'temperature','description':'convert temperature units','payload':{'celsius':i-12}} for i in range(12)]
        trials=[cb.collaborate(row) for row in examples]
        collaboration=sum(r.get('proposal_agrees') is True for r in trials)
        assert collaboration==24
    # Near-paraphrases of old examples, not independent general reasoning.
    return {'source_checkpoint_restored':bool(checkpoint),'local_verified':30,'learned_specialist_agreement':collaboration,'process_verified':equal,'project_count':3,'exchange_imported':30,'duplicate_imported':0,'unauthorized_import_rejected':True,'rehashed_wrong_result_rejected':True,'bad_anchor_rejected':True,'transitive_export_empty':True,'unsupported_backend_rejected':True,'restore_exact':True,'node_sdk_roundtrip':True,'router_before':before,'router_after_on_near_paraphrases':after,'router_holdout_total':48 if checkpoint else None,'learned_examples':learned,'local_median_ms':statistics.median(local),'process_median_ms':statistics.median(remote),'elapsed_seconds':time.perf_counter()-t,'bundle_sha256':bundle['sha256']}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--checkpoint');p.add_argument('--out',required=True);p.add_argument('--state');a=p.parse_args()
    if a.state:
        if Path(a.state).exists():raise FileExistsError(a.state)
        result=qualify(a.state,a.checkpoint)
    else:
        with tempfile.TemporaryDirectory() as tmp:result=qualify(tmp,a.checkpoint)
    Path(a.out).write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
