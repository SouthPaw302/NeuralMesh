"""Observe the restored dedicated app window without sending or creating an identity."""
import json,os,pathlib,subprocess,sys,signal,time
root=pathlib.Path(sys.argv[1]).resolve();app=pathlib.Path(sys.argv[2]).resolve()
out=pathlib.Path(sys.argv[3]).resolve();cert=pathlib.Path(sys.argv[4]).resolve()
os.umask(0o077)
for name in ("home","config","cache","data","state"):(root/name).mkdir(mode=0o700,parents=True,exist_ok=True)
env={**os.environ,"HOME":str(root/"home"),"XDG_CONFIG_HOME":str(root/"config"),"XDG_CACHE_HOME":str(root/"cache"),"XDG_DATA_HOME":str(root/"data"),"XDG_STATE_HOME":str(root/"state"),"APPDIR":str(app.parent),"NO_AT_BRIDGE":"0"}
state={"profile_restored":False,"contact_verified":False,"send_state":"not_sent","inbound_probe":False,"stage":"diagnostic_started"}
p=None;png=root/"diagnostic.png"
try:
 with open(root/"diag.log","wb") as log:
  p=subprocess.Popen([str(app),"--force-renderer-accessibility"],cwd=app.parent,env=env,stdout=log,stderr=log,start_new_session=True)
  deadline=time.monotonic()+40;win=None
  while time.monotonic()<deadline and p.poll() is None:
   q=subprocess.run(["xdotool","search","--onlyvisible","--name","Keet"],capture_output=True,text=True,timeout=3)
   if q.returncode==0 and len(q.stdout.strip().splitlines())==1:
    win=q.stdout.strip();break
   time.sleep(1)
  if win:
   time.sleep(14)
   subprocess.run(["import","-window",win,str(png)],check=True,timeout=12,capture_output=True)
   ocr=subprocess.run(["tesseract",str(png),"stdout","--psm","11"],capture_output=True,text=True,timeout=15).stdout.lower()
   flags={k:v for k,v in {"welcome": "welcome to keet" in ocr,"welcome_back":"welcome back" in ocr,"search":"search or join" in ocr,"onboarding":"get started with keet" in ocr and "already use keet" in ocr,"possible_recovery":"recovery phrase" in ocr or "backup your phrase" in ocr,"qr_screen":"qr code" in ocr}.items()}
   state["profile_restored"]=flags["welcome"] or flags["welcome_back"] or flags["search"]
   state["stage"]="window_visible:"+",".join(k for k,v in flags.items() if v)
   # Do not retain a detected recovery or QR screen. Otherwise encrypt the one
   # dedicated account diagnostic frame at source, never upload it unencrypted.
   if not flags["possible_recovery"] and not flags["qr_screen"]:
    subprocess.run(["openssl","cms","-encrypt","-binary","-aes-256-gcm","-in",str(png),"-outform","DER","-out",str(out/"diagnostic.cms"),str(cert)],check=True,capture_output=True,timeout=15)
  else:state["stage"]="window_not_visible"
except Exception:state["stage"]+=":diagnostic_error"
finally:
 png.unlink(missing_ok=True)
 if p and p.poll() is None:
  os.killpg(p.pid,signal.SIGTERM)
  try:p.wait(timeout=7)
  except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
 # Count diagnostic categories without leaking actual log content.
 log_text=(root/"diag.log").read_text(errors="replace").lower() if (root/"diag.log").exists() else ""
 flags=[k for k in ("error","fatal","database","locked","keyring","decrypt","sandbox","segmentation fault","gpu process") if k in log_text]
 state["stage"]+=";log_categories="+",".join(flags)
 (out/"gui-result.json").write_text(json.dumps(state))
 print(json.dumps(state),flush=True)
