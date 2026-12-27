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
def cyan_button(region):
    """Find a wide turquoise button in the verified screen region."""
    get_window()
    screenshot=root/"button.png"
    try:
        subprocess.run(["import","-window",win,str(screenshot)],check=True,timeout=10,capture_output=True)
        dims=cmd(["identify","-format","%w %h",str(screenshot)]).split()
        w,h=map(int,dims)
        data=subprocess.run(["convert",str(screenshot),"-depth","8","rgb:-"],check=True,timeout=8,capture_output=True).stdout
        if len(data)!=w*h*3:raise RuntimeError("unexpected frame")
        x1,y1,x2,y2=region(w,h)
        rows=[]
        for y in range(max(0,y1),min(h,y2)):
            start=None
            for x in range(max(0,x1),min(w,x2)+1):
                if x<min(w,x2):
                    r,g,b=data[(y*w+x)*3:(y*w+x)*3+3]
                    is_cyan=(r<100 and g>135 and b>135 and g-r>55 and b-r>55)
                else:is_cyan=False
                if is_cyan and start is None:start=x
                if not is_cyan and start is not None:
                    if x-start>=45:rows.append((x-start,start,x,y))
                    start=None
        if not rows:raise RuntimeError("primary button not visible")
        length,a,b,y=max(rows)
        nearby=[j for j in rows if abs((j[1]+j[2])//2-(a+b)//2)<25 and j[0]>=length*.65 and abs(j[3]-y)<50]
        if len(nearby)<5:raise RuntimeError("not a button")
        return ("verified visual button",a,min(j[3] for j in nearby),b,max(j[3] for j in nearby))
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
config=json.loads(pathlib.Path(sys.argv[5]).read_text())
result_path=pathlib.Path(sys.argv[6]).resolve()
state={"profile_restored":False,"contact_verified":False,"send_state":"not_sent","inbound_probe":False,"stage":"launch"}
username=config["username"];name=config["display_name"];message=config["text"];probe=config["reply_probe"]
def size():
    geom=cmd(["xdotool","getwindowgeometry","--shell",win])
    v=dict(x.split("=",1) for x in geom.splitlines() if "=" in x)
    return int(v["WIDTH"]),int(v["HEIGHT"])
def exact_name(lines,n):
    return next((x for x in lines if normal(x[0])==normal(n)),None)
def profile_user(lines):
    return any(normal(x[0]).replace(" ","")==normal(username).replace(" ","") and x[1]>size()[0]*.45 for x in lines)
def logstate(stage):state["stage"]=stage
try:
    with open(root/"gui.log","wb") as log:
        p=subprocess.Popen([str(app),"--force-renderer-accessibility"],cwd=app.parent,
            env=env,stdout=log,stderr=log,start_new_session=True)
        def home(z):
            # The genuine restored welcome screen says "Here's how to get started
            # with Keet"; don't confuse that subtitle with the onboarding heading.
            return (contains(z,"Welcome to Keet") and (contains(z,"No chats yet") or contains(z,"Share profile link"))) or (contains(z,"Welcome back") and contains(z,"Select a chat")) or (contains(z,"Search or join with a link") and not found(z,"Get started with Keet"))
        lines=wait_for(home,60)
        state["profile_restored"]=True;logstate("restored_home")
        search=found(lines,"Search or join with a link","Search or join with link")
        if not search:
            search=next((x for x in lines if contains([x],"search or join") and x[1]<size()[0]*.45),None)
        if not search:
            # Official documented restored welcome view has its sole search field
            # at top-left. The verified home state is mandatory before this click.
            w,h=size()
            if not home(lines):raise RuntimeError("search location unverified")
            # Use the upper-left sidebar only, never the compose field.
            search=("verified welcome search",int(w*.10),int(h*.075),int(w*.21),int(h*.115))
        click(search);cmd(["xdotool","key","ctrl+a"]);cmd(["xdotool","type","--clearmodifiers",username])
        lines=wait_for(lambda z:contains(z,"Global Search") and exact_name(z,name) and exact_name(z,username),40)
        logstate("exact_global_search")
        target=exact_name(lines,name);require_left=target and target[1]<size()[0]*.48
        if not require_left:raise RuntimeError("search result not verified")
        click(target)
        lines=wait_for(lambda z:contains(z,"User Profile") and exact_name(z,name) and exact_name(z,username),25)
        if not profile_user(lines):raise RuntimeError("profile handle unverified")
        state["contact_verified"]=True;logstate("contact_profile_verified")
        choices=[x for x in lines if normal(x[0])=="message" and x[1]>size()[0]*.45]
        if len(choices)!=1:raise RuntimeError("message control ambiguous")
        click(choices[0])
        lines=wait_for(lambda z:contains(z,"Invite "+name+" to chat") and contains(z,"Message"),20)
        logstate("invite_dialog_verified")
        choices=[x for x in lines if normal(x[0])=="message"]
        if not choices:raise RuntimeError("invite message field not visible")
        w,h=size();field=min(choices,key=lambda x:abs((x[1]+x[3])/2-w/2)+abs((x[2]+x[4])/2-h*.4))
        click(field,dy=40);cmd(["xdotool","type","--clearmodifiers",message])
        lines=wait_for(lambda z:contains(z,message) and contains(z,"Invite "+name+" to chat"),12)
        btn=found(lines,"Send request")
        if not btn:btn=cyan_button(lambda w,h:(int(w*.48),int(h*.45),int(w*.8),int(h*.9)))
        state["send_state"]="indeterminate";logstate("send_requested")
        click(btn)
        lines=wait_for(lambda z:contains(z,"You started a chat with "+name) and contains(z,message),35)
        state["send_state"]="submitted";logstate("request_verified")
        print("KEET_INVITE_SUBMITTED=true",flush=True)
        try:
            lines=wait_for(lambda z:contains(z,name) and contains(z,message) and exact_name(z,probe),80)
            state["inbound_probe"]=True;logstate("reply_probe_observed")
        except RuntimeError:pass
except Exception:
    try:
        z=grab()
        # Finite nonsecret UI state classifications only, no raw OCR or screenshots.
        state["stage"] += ":" + ",".join(k for k,v in {"welcome":contains(z,"Welcome to Keet"),"welcome_back":contains(z,"Welcome back"),"search":contains(z,"Search or join"),"onboarding":bool(found(z,"Get started with Keet")),"already_use":contains(z,"already use Keet"),"profile":contains(z,"User Profile"),"global_search":contains(z,"Global Search"),"invite":contains(z,"Invite")}.items() if v)
    except Exception:state["stage"]+=":window_unavailable"
finally:
    shutdown()
    profile=root/"config"/"Keet"/"app-storage"
    if state["profile_restored"] and profile.is_dir():
        try:
            with open(output,"wb") as out:
                tar=subprocess.Popen(["tar","-C",str(profile.parent),"-cf","-",profile.name],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
                xz=subprocess.Popen(["xz","-9","-T1"],stdin=tar.stdout,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
                tar.stdout.close()
                enc=subprocess.run(["openssl","cms","-encrypt","-binary","-aes-256-gcm","-outform","DER",str(cert)],stdin=xz.stdout,stdout=out,stderr=subprocess.DEVNULL,timeout=45)
                xz.stdout.close()
                if enc.returncode or xz.wait(timeout=10) or tar.wait(timeout=10):raise RuntimeError("encryption failed")
            if not 0<output.stat().st_size<=4*1024**2:raise RuntimeError("cipher size")
        except Exception:output.unlink(missing_ok=True)
    result_path.write_text(json.dumps(state))
    print(json.dumps(state),flush=True)
