"""Upload only encrypted dedicated profile into an owner-preallocated Drive file.
Reuses approved private-result ACL checks and conditional upload. Never prints keys or contents.
"""
import base64,hashlib,json,os,re,sys
from pathlib import Path
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account
from neural_mesh.second_brain.private_result import (require,digest,find,metadata,conditional_private_upload,FOLDER,FOLDER_HASH,WRITER)
def main():
    rid=os.environ["REQUEST_ID"]
    require(re.fullmatch(r"[0-9a-f]{32}",rid) is not None)
    preflight=sys.argv[1]=="--preflight"
    data=b"" if preflight else Path(sys.argv[1]).read_bytes()
    require(preflight or 0<len(data)<=4*1024**2)
    info=json.loads(os.environ["NEURALMESH_DRIVE_SA_JSON"]);require(info["client_email"]==WRITER)
    credentials=service_account.Credentials.from_service_account_info(info,scopes=["https://www.googleapis.com/auth/drive"])
    pending={"request_id":rid,"state":"pending","project":"NeuralMesh","operation":"keet-new-test-identity"}
    raw=json.dumps(pending).encode()
    payload=json.dumps(dict(pending,state="complete",result={"kind":"encrypted-dedicated-test-profile","cipher":"CMS AES-256-GCM","cipher_sha256":digest(data),"cipher_bytes":len(data),"cipher_base64":base64.b64encode(data).decode(),"run":os.environ["GITHUB_RUN_ID"],"commit":os.environ["GITHUB_SHA"]})).encode()
    with AuthorizedSession(credentials) as session:
        folder=find(session,"name = 'NeuralMesh-Private-Results' and mimeType = '"+FOLDER+"'")
        require(digest(folder.encode())==FOLDER_HASH);metadata(session,folder)
        name=rid+".json";fid=find(session,f"'{folder}' in parents and name = '{name}'")
        slot,_=metadata(session,fid)
        require(slot["parents"]==[folder] and slot["name"]==name and slot["mimeType"]=="application/json" and slot["capabilities"]["canEdit"])
        require(slot["sha256Checksum"]==digest(raw))
        if preflight:
            print("PRIVATE_SLOT_READY=true");return
        conditional_private_upload(session,fid,slot,raw,payload)
        final,_=metadata(session,fid)
        require(final["parents"]==[folder] and final["sha256Checksum"]==digest(payload))
    print(json.dumps({"private_profile_verified":True,"cipher_sha256":digest(data),"cipher_bytes":len(data)}))
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("PRIVATE_PROFILE_WRITE_FAILED",type(e).__name__,getattr(getattr(e,"response",None),"status_code",None),file=sys.stderr)
        sys.exit(1)
