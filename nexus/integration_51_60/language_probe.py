"""Previously trained SmolLM2 advisory selector; independent numeric gate."""
import argparse,json,os,time
from specialists import *
from network import metric,transform,write_wav
PIN={'adapter_model.safetensors':'499a7148cf4940208c2013cd2da586241e6564b08f01673f5577db75a68ee29d','adapter_config.json':'6bfa230941fc1ba81d3d31d1f84f1c9bbb1a35a5d52a5a148fcc36f7af9532a6'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--adapter',required=True);p.add_argument('--folder',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModelForCausalLM,AutoTokenizer
    from peft import PeftModel
    t=time.perf_counter();out=Path(a.out);out.mkdir(parents=True,exist_ok=False)
    adapter=Path(a.adapter)
    for n,s in PIN.items():need(sha_file(adapter/n)==s,'adapter pin mismatch')
    spec=json.loads((HERE.parent/'integration_11_20/models.json').read_text())['smollm2']
    torch.set_num_threads(min(4,os.cpu_count() or 1));torch.set_num_interop_threads(1)
    bd=Path(snapshot_download(spec['repo'],revision=spec['revision'],allow_patterns=['config.json','generation_config.json','tokenizer*','vocab.json','merges.txt','special_tokens_map.json','model.safetensors'],max_workers=2))
    need(bd.name==spec['revision'] and sha_file(bd/'model.safetensors')==spec['sha256'],'base model pin')
    tok=AutoTokenizer.from_pretrained(bd,local_files_only=True,trust_remote_code=False)
    base=AutoModelForCausalLM.from_pretrained(bd,local_files_only=True,trust_remote_code=False,torch_dtype=torch.float32,attn_implementation='sdpa').eval()
    nparams=sum(x.numel() for x in base.parameters())
    f=Path(a.folder);h=json.loads((f/'handoff.json').read_text());rec=json.loads((f/'pulse.json').read_text())
    net=Network.restore(out/'probe.sqlite',rec,h['anchor']);repo='fixture/libertydj';k=h['child'];source=net.read(repo,k);peak=source['metric']['peak']
    trials=[(4000,[50,100,150]),(11000,[200,50,150]),(14000,[100,180,50])]
    @torch.inference_mode()
    def choices(model,target,gains):
        q=f'Audio peak is {peak}. Target peak is {target}. Choose gain percent bringing peak closest to target. A: {gains[0]} percent. B: {gains[1]} percent. C: {gains[2]} percent. Answer A, B, or C only.'
        x=tok.apply_chat_template([{'role':'system','content':'Select an audio effect option.'},{'role':'user','content':q}],tokenize=True,add_generation_prompt=True,return_tensors='pt')
        logits=model(input_ids=x,use_cache=False).logits[0,-1].float().log_softmax(0)
        labels=[]
        for c in 'ABC':
            ids=tok.encode(c,add_special_tokens=False);need(len(ids)==1,'single-token candidates');labels.append(float(logits[ids[0]]))
        return {'selected':gains[max(range(3),key=lambda i:labels[i])],'log_probabilities':labels}
    baselines=[choices(base,target,g) for target,g in trials]
    model=PeftModel.from_pretrained(base,adapter,is_trainable=False,local_files_only=True).eval()
    rows=[]
    for (target,gains),bl in zip(trials,baselines):
        pred=choices(model,target,gains)
        vals={g:metric(transform([source['artifact']],{'name':'gain','value':g}))['peak'] for g in gains}
        best=min(gains,key=lambda g:abs(vals[g]-target));chosen=pred['selected'];eligible=abs(vals[chosen]-target)<abs(peak-target);node=None
        if eligible:
            op={'name':'gain','value':chosen}
            prior=[i for i,v in net.state()['nodes'].items() if v['owner']==repo and v['parents']==[k] and v['op']==op]
            node=prior[0] if prior else net.remix(repo,[k],op,['fixture/godrender','fixture/neuralmesh','fixture/oringo'])
            need(net.read(repo,node)['metric']['peak']==vals[chosen],'independent verification')
            write_wav(out/f'target-{target}.wav',net.read(repo,node))
        rows.append({'target':target,'gains':gains,'actual_peaks':vals,'optimal_gain':best,'base':bl,'candidate':pred,'accepted':eligible,'pulse_node':node})
    result={'model':spec,'base_parameters':nparams,'adapter':PIN,'rows':rows,'base_optimal':sum(x['base']['selected']==x['optimal_gain'] for x in rows),'candidate_optimal':sum(x['candidate']['selected']==x['optimal_gain'] for x in rows),'accepted':sum(x['accepted'] for x in rows),'total':len(rows),'promoted':False,'seconds':time.perf_counter()-t,'scope':'constrained next-token advisory choices, independent numeric gate, fixture inputs','github_run':os.getenv('GITHUB_RUN_ID')}
    (out/'evidence.json').write_bytes(canonical(result));(out/'pulse.json').write_bytes(canonical(net.export()));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
