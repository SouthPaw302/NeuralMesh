"""Candidate launch entry point, NOT qualified against a live Keet daemon.

Run only on an explicitly authorized, compatible persistent host after reviewing the
pinned third-party CLI and dependencies and pairing a dedicated Keet identity in
one approved direct conversation. No installation, room join or network-policy changes.
"""
import argparse,os,subprocess
from pathlib import Path
from p04_bridge import key_from_env
from service import Store,serve
from jsonl_rpc import DaemonRPC
from keet_adapter import KeetDaemonAdapter
PIN='82ee3f93f9fa2b67e2ce8e75fc13f5b8076d234d'
def main():
 a=argparse.ArgumentParser();a.add_argument('--reviewed-cli',required=True);a.add_argument('--dedicated-profile',required=True);a.add_argument('--db',required=True);a.add_argument('--ready',required=True);a.add_argument('--reviewed-and-authorized-direct-room',action='store_true');args=a.parse_args()
 if not args.reviewed_and_authorized_direct_room:raise SystemExit('Live adapter needs reviewed CLI and authorized direct room')
 room=os.environ['NEXUS_KEET_ROOM_ID']; key=key_from_env()
 repo=Path(args.reviewed_cli).resolve();profile=Path(args.dedicated_profile).resolve()
 if not (repo/'src/cli.js').is_file() or not profile.is_dir():raise SystemExit('Missing reviewed source or dedicated profile')
 head=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
 dirty=subprocess.check_output(['git','-C',str(repo),'status','--porcelain','--untracked-files=no'],text=True)
 if head!=PIN or dirty:raise SystemExit('CLI revision or source not verified')
 os.umask(0o077)
 env={k:os.environ[k] for k in ('HOME','PATH','LANG','TMPDIR','XDG_CONFIG_HOME','XDG_CACHE_HOME') if k in os.environ}
 env['KEET_APP_STORAGE']=str(profile)
 # No bridge secret or arbitrary request text is included in the daemon args.
 p=subprocess.Popen(['node',str(repo/'src/cli.js'),'daemon','--room',room,'--jsonl'],cwd=repo,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
 rpc=DaemonRPC(p)
 try:
  adapter=KeetDaemonAdapter(rpc,room);adapter.checked('current',{},'current')
  serve(Store(args.db),adapter,key,args.ready)
 finally:
  rpc.close()
  if p.poll() is None:p.terminate()
  try:p.wait(timeout=5)
  except subprocess.TimeoutExpired:p.kill();p.wait()
if __name__=='__main__':main()
