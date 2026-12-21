"""Trusted host entry point. No credentials or paths accepted from caller envelopes."""
import argparse,json,os,re,sys
from pathlib import Path
from transport import FederationHost
from orchestrator import MAX,strict
def main():
    p=argparse.ArgumentParser();p.add_argument('--config',required=True);a=p.parse_args()
    cfg=json.loads(Path(a.config).read_text());strict(cfg,['root','policy','pulse_policy','registry','router_path','router_sha','signing','trusted'])
    keys={};names=set()
    for principal in cfg['policy']['principals']:
        env='NEXUS_KEY_'+principal.upper().replace('-','_')
        if not re.fullmatch('[A-Z0-9_]+',env) or env in names:raise ValueError('principal collision')
        names.add(env)
        if env in os.environ:keys[principal]=bytes.fromhex(os.environ[env])
    if len(set(keys.values()))!=len(keys):raise ValueError('distinct principal keys required')
    h=FederationHost(cfg['root'],cfg['policy'],keys,cfg['pulse_policy'],cfg['registry'],cfg['router_path'],cfg['router_sha'],signing=cfg['signing'],trusted=cfg['trusted'])
    raw=sys.stdin.buffer.read(MAX+1)
    if len(raw)>MAX:raise ValueError('request limit')
    print(json.dumps(h.handle(json.loads(raw)),allow_nan=False))
if __name__=='__main__':main()
