"""Probe the official Keet Linux app's visible UI and accessibility tree.
Fresh synthetic profile only; does not sign in, pair, or send messages.
"""
import json,os,pathlib,signal,subprocess,sys,time
ROOT=pathlib.Path(sys.argv[1]).resolve()
APP=pathlib.Path(sys.argv[2]).resolve()
ROOT.mkdir(parents=True,exist_ok=True)
for name in ("home","config","cache","data","state"):
    (ROOT/name).mkdir(mode=0o700,exist_ok=True)
env=dict(os.environ)
env.update(HOME=str(ROOT/"home"), XDG_CONFIG_HOME=str(ROOT/"config"),
           XDG_CACHE_HOME=str(ROOT/"cache"), XDG_DATA_HOME=str(ROOT/"data"),
           XDG_STATE_HOME=str(ROOT/"state"), NO_AT_BRIDGE="0", APPDIR=str(APP.parent))
# Fresh GUI profile, standard Electron accessibility flag, normal sandbox.
p=None
def result_tree():
    import pyatspi
    tree=[];roles={};apps=[]
    desktop=pyatspi.Registry.getDesktop(0)
    todo=[]
    for app in desktop:
        name=app.name or ""
        apps.append(name[:80]);todo.append((app,0))
    while todo and len(tree)<256:
        obj,depth=todo.pop(0)
        try:
            role=obj.getRoleName();name=(obj.name or "")[:100]
            roles[role]=roles.get(role,0)+1;tree.append({"role":role,"name":name})
            if depth<9:
                for child in list(obj)[:64]:todo.append((child,depth+1))
        except Exception:continue
    return {"applications":apps,"node_count":len(tree),"roles":roles,
            "controls":[x for x in tree if x["role"] in ("push button","text","entry","link","toggle button","check box","combo box")][:30]}
try:
    with open(ROOT/"gui.log","wb") as log:
        p=subprocess.Popen([str(APP),"--force-renderer-accessibility"],cwd=APP.parent,
                           env=env,stdout=log,stderr=log,start_new_session=True)
        deadline=time.monotonic()+60
        windows=[];tree={}
        while time.monotonic()<deadline and p.poll() is None:
            result=subprocess.run(["xdotool","search","--onlyvisible","--name","Keet"],
                                  capture_output=True,text=True,timeout=3)
            if result.returncode==0:windows=result.stdout.strip().splitlines()
            if windows:
                try:tree=result_tree()
                except Exception:tree={}
                if tree.get("node_count",0)>3 or time.monotonic()+35>deadline:break
            time.sleep(1)
        ocr=""
        if windows:
            try:
                snap=ROOT/"fixture-window.png"
                subprocess.run(["import","-window",windows[0],str(snap)],check=True,timeout=8)
                ocr=subprocess.run(["tesseract",str(snap),"stdout","--psm","11"],capture_output=True,text=True,timeout=12,check=True).stdout.strip()[:1200]
                snap.unlink(missing_ok=True)
            except Exception:pass
        evidence={"visible_synthetic_text":ocr,"official_linux_app_alive":p.poll() is None,"visible_keet_windows":len(windows),
                  "accessibility":tree,"synthetic_profile":True,"actual_keet_messages":0}
        print(json.dumps(evidence,ensure_ascii=True),flush=True)
        if not (p.poll() is None and windows):
            # Synthetic local startup errors only.
            log.flush()
            print((ROOT/"gui.log").read_text(errors="replace")[-3500:],flush=True)
            sys.exit(2)
        if tree.get("node_count",0)<=3 and not ocr:sys.exit(3)
finally:
    if p and p.poll() is None:
        os.killpg(p.pid,signal.SIGTERM)
        try:p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid,signal.SIGKILL);p.wait()
