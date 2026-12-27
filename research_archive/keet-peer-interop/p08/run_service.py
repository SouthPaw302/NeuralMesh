"""Single-owner host launcher. Never initiates runners or changes network policy."""
import argparse, fcntl, os, socket, stat, subprocess, tempfile, time, sys
from pathlib import Path
from socket_rpc import SocketRPC
# P07 remains the source of the message contract and adapter.
P07 = Path(__file__).resolve().parent.parent / 'p07'
if not P07.exists(): P07 = Path(__file__).resolve().parent.parent / 'keet-p07'
sys.path.insert(0,str(P07))
from p04_bridge import key_from_env
from service import Store,serve
from keet_adapter import KeetDaemonAdapter

PIN='82ee3f93f9fa2b67e2ce8e75fc13f5b8076d234d'

def preflight(app):
    checks={}
    for family, kind in [('AF_UNIX',socket.SOCK_STREAM),('AF_NETLINK',socket.SOCK_RAW)]:
        try:
            with socket.socket(getattr(socket,family),kind): pass
            checks[family]='available'
        except (AttributeError,OSError) as e:
            checks[family]=type(e).__name__+':'+str(getattr(e,'errno',None))
    checks['keet_core_worker']=(app/'.webpack/main/workers/core/index.mjs').is_file()
    checks['keet_app_manifest']=(app/'package.json').is_file()
    return checks

def main():
    a=argparse.ArgumentParser()
    a.add_argument('--keet-app',required=True)
    a.add_argument('--preflight-only',action='store_true')
    a.add_argument('--reviewed-cli');a.add_argument('--dedicated-profile')
    a.add_argument('--db');a.add_argument('--ready')
    a.add_argument('--reviewed-and-authorized-direct-room',action='store_true')
    args=a.parse_args()
    app=Path(args.keet_app).resolve()
    checks=preflight(app)
    import json
    print(json.dumps(checks),flush=True)
    qualified=all(v=='available' or v is True for v in checks.values())
    if args.preflight_only: return 0 if qualified else 2
    if not qualified: raise SystemExit('Host incompatible. No daemon started.')
    if not args.reviewed_and_authorized_direct_room or not all((args.reviewed_cli,args.dedicated_profile,args.db,args.ready)):
        raise SystemExit('Require reviewed CLI and authorized dedicated profile/room')
    repo=Path(args.reviewed_cli).resolve();profile=Path(args.dedicated_profile).resolve()
    if not (repo/'src/cli.js').is_file() or not profile.is_dir():
        raise SystemExit('Missing source/profile')
    head=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
    dirty=subprocess.check_output(['git','-C',str(repo),'status','--porcelain','--untracked-files=normal'],text=True)
    if head!=PIN or dirty:raise SystemExit('CLI checkout not pinned and clean')
    room=os.environ['NEXUS_KEET_ROOM_ID'];key=key_from_env();os.umask(0o077)
    # Refuse competing bridge owners. The official GUI must be closed for this dedicated profile.
    with open(profile/'.nexus-service.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with tempfile.TemporaryDirectory(prefix='nexus-keet-') as tmp:
            sock=Path(tmp)/'daemon.sock'
            env={k:os.environ[k] for k in ('HOME','PATH','LANG','TMPDIR','XDG_CONFIG_HOME','XDG_CACHE_HOME') if k in os.environ}
            env.update(KEET_APP_STORAGE=str(profile),KEET_APP_PATH=str(app))
            p=subprocess.Popen(['node',str(repo/'src/cli.js'),'daemon','--room',room,'--socket',str(sock),'--jsonl'],cwd=repo,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                deadline=time.monotonic()+45
                while not sock.exists():
                    if p.poll() is not None:raise RuntimeError('daemon exited')
                    if time.monotonic()>deadline:raise TimeoutError('daemon startup')
                    time.sleep(.1)
                if not stat.S_ISSOCK(sock.stat().st_mode):raise RuntimeError('unexpected socket type')
                rpc=SocketRPC(sock)
                adapter=KeetDaemonAdapter(rpc,room)
                adapter.checked('current',{},'current')
                serve(Store(args.db),adapter,key,args.ready)
            finally:
                if p.poll() is None:p.terminate()
                try:p.wait(timeout=7)
                except subprocess.TimeoutExpired:p.kill();p.wait()
    return 0
if __name__=='__main__':raise SystemExit(main())
