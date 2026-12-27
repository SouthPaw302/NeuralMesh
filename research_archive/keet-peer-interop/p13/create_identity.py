"""One dedicated test profile through the official Keet UI.
No screen text, secret recovery phrase, or private profile is printed.
"""
import csv, io, json, os, pathlib, re, signal, subprocess, sys, time
from collections import defaultdict

root=pathlib.Path(sys.argv[1]).resolve()
app=pathlib.Path(sys.argv[2]).resolve()
output=pathlib.Path(sys.argv[3]).resolve()
cert=pathlib.Path(sys.argv[4]).resolve()
root.mkdir(mode=0o700,parents=True,exist_ok=True)
for name in ("home","config","cache","data","state"):
    (root/name).mkdir(mode=0o700,exist_ok=True)
os.umask(0o077)
env=dict(os.environ)
env.update(HOME=str(root/"home"),XDG_CONFIG_HOME=str(root/"config"),
 XDG_CACHE_HOME=str(root/"cache"),XDG_DATA_HOME=str(root/"data"),
 XDG_STATE_HOME=str(root/"state"),APPDIR=str(app.parent),NO_AT_BRIDGE="0")
p=None;win=None;stage="launch";profile_created=False
def cmd(args,timeout=8):
    return subprocess.run(args,check=True,timeout=timeout,capture_output=True,text=True).stdout
def get_window():
    global win
    r=cmd(["xdotool","search","--onlyvisible","--name","Keet"])
    ids=r.strip().splitlines()
    if len(ids)!=1:raise RuntimeError("ambiguous Keet window")
    win=ids[0]
    return win
def grab():
    # Single verified app window, screenshot never uploaded or printed.
    get_window()
    screenshot=root/"screen.png"
    try:
        subprocess.run(["import","-window",win,str(screenshot)],check=True,timeout=10,capture_output=True)
        lines=[]
        for psm in ("11","6"):
            t=cmd(["tesseract",str(screenshot),"stdout","--psm",psm,"tsv"],timeout=12)
            groups=defaultdict(list)
            for row in csv.DictReader(io.StringIO(t),delimiter="\t"):
                if row.get("text") and row.get("level")=="5":
                    try:groups[(row["block_num"],row["par_num"],row["line_num"])].append((row["text"],int(row["left"]),int(row["top"]),int(row["width"]),int(row["height"])))
                    except (ValueError,KeyError):pass
            for words in groups.values():
                label=" ".join(x[0] for x in words)
                x1=min(x[1] for x in words);y1=min(x[2] for x in words)
                x2=max(x[1]+x[3] for x in words);y2=max(x[2]+x[4] for x in words)
                lines.append((label,x1,y1,x2,y2))
        return lines
    finally:screenshot.unlink(missing_ok=True)
def normal(s):return re.sub(r"[^a-z0-9]+"," ",s.lower()).strip()
def found(lines,*labels):
    options={normal(x) for x in labels}
    return next((x for x in lines if normal(x[0]) in options),None)
def contains(lines,s):
    return normal(s) in " ".join(normal(x[0]) for x in lines)
def wait_for(check,seconds):
    end=time.monotonic()+seconds
    while time.monotonic()<end and p.poll() is None:
        try:
            lines=grab()
            if check(lines):return lines
        except (subprocess.SubprocessError,RuntimeError):pass
        time.sleep(.6)
    raise RuntimeError("expected UI state absent")
def click(line,dy=0):
    if not line:raise RuntimeError("required control absent")
    _,x1,y1,x2,y2=line
    cmd(["xdotool","mousemove","--window",win,str((x1+x2)//2),str((y1+y2)//2+dy),"click","1"])
def shutdown():
    if not p:return
    if p.poll() is None and win:
        try:cmd(["xdotool","windowfocus",win,"key","alt+F4"])
        except Exception:pass
        try:p.wait(timeout=8)
        except subprocess.TimeoutExpired:pass
    if p.poll() is None:
        os.killpg(p.pid,signal.SIGTERM)
        try:p.wait(timeout=10)
        except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
try:
    with open(root/"gui.log","wb") as log:
        p=subprocess.Popen([str(app),"--force-renderer-accessibility"],cwd=app.parent,env=env,
            stdout=log,stderr=log,start_new_session=True)
        lines=wait_for(lambda z:found(z,"Get started with Keet","Get started") and contains(z,"already use Keet"),45)
        stage="welcome_verified"
        click(found(lines,"Get started with Keet","Get started"))
        lines=wait_for(lambda z:contains(z,"set up your profile") and contains(z,"display name"),25)
        stage="profile_form_verified"
        field=found(lines,"Display name","Display name required")
        # First click at the label center and then use keyboard tab navigation if
        # no text appears. Only the dedicated test display name is entered.
        click(field,dy=28)
        cmd(["xdotool","type","--clearmodifiers","Nexus Test 2"])
        try:lines=wait_for(lambda z:contains(z,"Nexus Test 2") and found(z,"Agree and continue","Agree & continue"),8)
        except RuntimeError:
            lines=grab();click(found(lines,"Display name","Display name required"));cmd(["xdotool","key","Tab"]);cmd(["xdotool","type","--clearmodifiers","Nexus Test 2"])
            lines=wait_for(lambda z:contains(z,"Nexus Test 2") and found(z,"Agree and continue","Agree & continue"),8)
        stage="display_name_verified"
        click(found(lines,"Agree and continue","Agree & continue"))
        stage="creation_submitted"
        lines=wait_for(lambda z:contains(z,"Welcome to Keet") and (contains(z,"Start chat") or contains(z,"Share profile")),100)
        profile_created=True;stage="welcome_profile_verified"
        shutdown()
    profile=root/"config"/"Keet"/"app-storage"
    if not profile.is_dir() or len(list(profile.rglob("*")))<3:raise RuntimeError("profile state missing")
    # Only dedicated profile storage, encrypted before any file exchange.
    with open(output,"wb") as out:
        tar=subprocess.Popen(["tar","-C",str(profile.parent),"-cf","-",profile.name],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        xz=subprocess.Popen(["xz","-9","-T1"],stdin=tar.stdout,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        tar.stdout.close()
        enc=subprocess.run(["openssl","cms","-encrypt","-binary","-aes-256-gcm","-outform","DER",str(cert)],stdin=xz.stdout,stdout=out,stderr=subprocess.DEVNULL,timeout=45)
        xz.stdout.close()
        if enc.returncode or xz.wait(timeout=10) or tar.wait(timeout=10):raise RuntimeError("encryption failed")
    if not 0<output.stat().st_size<=4*1024**2:raise RuntimeError("cipher size")
    print(json.dumps({"identity_created":True,"display_name_verified":True,"encrypted_profile_bytes":output.stat().st_size,"contacts_sent":0}))
except Exception:
    # Never log raw UI data or application stdout.
    print(json.dumps({"identity_created":profile_created,"stage":stage,"encrypted_profile_saved":False,"contacts_sent":0}))
    sys.exit(2)
finally:shutdown()
