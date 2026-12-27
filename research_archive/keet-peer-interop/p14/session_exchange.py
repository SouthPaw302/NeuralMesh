"""Fixed, owner-allocated encrypted handoff for one ephemeral Keet worker."""
import base64,hashlib,json,os,re,subprocess,sys,tarfile,time
from pathlib import Path
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account
from neural_mesh.second_brain.private_result import require,digest,find,metadata,conditional_private_upload,FOLDER,FOLDER_HASH,WRITER,FILES

rid=os.environ["REQUEST_ID"]
require(re.fullmatch(r"[0-9a-f]{32}",rid) is not None)
work=Path(sys.argv[2]).resolve();work.mkdir(mode=0o700,parents=True,exist_ok=True)
os.umask(0o077)
mode=sys.argv[1]
def pending(kind):return {"request_id":rid,"state":"pending","project":"NeuralMesh","operation":"keet-restore-session","kind":kind}
def get_slot(session,folder,kind):
    name=rid+"-"+kind+".json";fid=find(session,f"'{folder}' in parents and name = '{name}'")
    slot,_=metadata(session,fid)
    require(slot["parents"]==[folder] and slot["name"]==name and slot["mimeType"]=="application/json")
    return fid,slot
def put(session,folder,kind,result):
    fid,slot=get_slot(session,folder,kind);before=json.dumps(pending(kind)).encode()
    require(slot["sha256Checksum"]==digest(before) and slot["capabilities"]["canEdit"])
    payload=json.dumps(dict(pending(kind),state="complete",result=result)).encode()
    conditional_private_upload(session,fid,slot,before,payload)
    final,_=metadata(session,fid);require(final["parents"]==[folder] and final["sha256Checksum"]==digest(payload))
def read_packet(session,folder):
    deadline=time.monotonic()+180
    while time.monotonic()<deadline:
        try:fid,slot=get_slot(session,folder,"packet")
        except ValueError:time.sleep(3);continue
        r=session.get(FILES+"/"+fid,params={"alt":"media"},timeout=20);r.raise_for_status()
        raw=r.content;require(0<len(raw)<=8*1024**2 and digest(raw)==slot["sha256Checksum"])
        return json.loads(raw)
    raise TimeoutError("private packet not received")
def decode(obj,key,max_bytes):
    b=base64.b64decode(obj[key],validate=True);require(0<len(b)<=max_bytes);return b
def decrypt(src,dst):
    subprocess.run(["openssl","cms","-decrypt","-inform","DER","-in",str(src),"-recip",str(work/"session.cert"),"-inkey",str(work/"session.key"),"-out",str(dst)],check=True,capture_output=True,timeout=30)
def main():
    info=json.loads(os.environ["NEURALMESH_DRIVE_SA_JSON"]);require(info["client_email"]==WRITER)
    credentials=service_account.Credentials.from_service_account_info(info,scopes=["https://www.googleapis.com/auth/drive"])
    with AuthorizedSession(credentials) as session:
        folder=find(session,"name = 'NeuralMesh-Private-Results' and mimeType = '"+FOLDER+"'")
        require(digest(folder.encode())==FOLDER_HASH);metadata(session,folder)
        if mode=="prepare":
            for kind in ("cert","result"):
                _,slot=get_slot(session,folder,kind);require(slot["sha256Checksum"]==digest(json.dumps(pending(kind)).encode()))
            subprocess.run(["openssl","req","-x509","-newkey","rsa:3072","-nodes","-sha256","-days","1","-subj","/CN=Nexus Keet one-time restore","-keyout",str(work/"session.key"),"-out",str(work/"session.cert")],check=True,capture_output=True,timeout=20)
            cert=(work/"session.cert").read_bytes();fp=digest(cert)
            put(session,folder,"cert",{"run":os.environ["GITHUB_RUN_ID"],"commit":os.environ["GITHUB_SHA"],"cert_sha256":fp,"certificate":cert.decode()})
            print("PRIVATE_SESSION_CERT_READY",fp,flush=True)
            packet=read_packet(session,folder)
            require(packet.get("request_id")==rid and packet.get("state")=="ready" and packet.get("run")==os.environ["GITHUB_RUN_ID"] and packet.get("commit")==os.environ["GITHUB_SHA"] and packet.get("cert_sha256")==fp)
            for name,limit in (("profile",4*1024**2),("contact",16384)):
                b=decode(packet,name+"_cipher",limit);require(digest(b)==packet[name+"_sha256"])
                path=work/(name+".cms");path.write_bytes(b);decrypt(path,work/(name+".clear"))
            config=json.loads((work/"contact.clear").read_text())
            require(set(config)=={"username","display_name","text","reply_probe"})
            require(re.fullmatch(r"[a-z0-9_]{3,32}",config["username"]) and 1<=len(config["display_name"])<=64 and 1<=len(config["text"])<=200 and config["reply_probe"]=="RECEIVED")
            root=work/"profile/config/Keet";root.mkdir(mode=0o700,parents=True)
            with tarfile.open(work/"profile.clear","r:xz") as tar:
                members=tar.getmembers()
                require(0<len(members)<=300 and sum(x.size for x in members)<=100*1024**2)
                for m in members:
                    pp=Path(m.name);require(not pp.is_absolute() and ".." not in pp.parts and pp.parts[0]=="app-storage" and (m.isfile() or m.isdir()))
                tar.extractall(root,filter="data")
            (work/"profile.clear").unlink();(work/"session.key").unlink()
            print("RESTORED_PRIVATE_PROFILE=true",flush=True)
        elif mode=="finish":
            state=json.loads((work/"gui-result.json").read_text())
            require(set(state)=={"profile_restored","contact_verified","send_state","inbound_probe","stage"})
            require(state["send_state"] in ["not_sent","submitted","indeterminate"])
            result=dict(state,run=os.environ["GITHUB_RUN_ID"],commit=os.environ["GITHUB_SHA"])
            profile=work/"updated.cms"
            if profile.exists():
                data=profile.read_bytes();require(0<len(data)<=4*1024**2)
                result.update(cipher_sha256=digest(data),cipher_bytes=len(data),cipher_base64=base64.b64encode(data).decode())
            put(session,folder,"result",result)
            print("PRIVATE_SESSION_RESULT_VERIFIED=true; SEND_STATE="+state["send_state"],flush=True)
        else:raise ValueError("operation")
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("PRIVATE_SESSION_EXCHANGE_FAILED",type(e).__name__,getattr(getattr(e,"response",None),"status_code",None),file=sys.stderr);sys.exit(1)
