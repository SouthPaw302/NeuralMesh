"""Actual synthetic-trained model, dual signed encrypted SI04 replication and recovery."""
import copy
import hashlib
import io
import json
import os
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path
from hs_crypto.adapters import ALGORITHMS
from hs_fabric import anchor
from hs_intelligence.telemetry import Classifier, dataset, sanitize
from hs_kernel.kernel import canonical
from hs_storage import signed_manifest as hs
from hs_storage.vault import AgeVault
from local_vault import LocalBlobStore
from encrypted_replica import replicate,recover

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
checks=[]
def check(name, ok):
    checks.append({"check":name,"pass":bool(ok)})
    assert ok,name

def expect_reject(name,call,dest):
    try:call()
    except (OSError,ValueError): check(name,not dest.exists())
    else:raise AssertionError("accepted "+name)

with tempfile.TemporaryDirectory(prefix="nexus-encrypted-lab-") as d:
    root=Path(d)
    keyhome=root/"owner";keyhome.mkdir(mode=0o700)
    bin=Path(os.environ["HS_AGE_BIN"]).absolute()
    key=keyhome/"recovery.key"
    subprocess.run([bin/"age-keygen","-pq","-o",key],capture_output=True,check=True)
    recipient=subprocess.check_output([bin/"age-keygen","-y",key]).decode().strip()
    signers={a:ALGORITHMS[a][2].generate() for a in hs.SIGNERS}
    wkeys={a:ALGORITHMS[a][2].generate() for a in hs.SIGNERS}
    trust=hs.Trust("nexus-si04","synthetic-hs-classifier",1,recipient,
        tuple((a,k.public_key().public_bytes_raw()) for a,k in signers.items()),
        tuple(("w"+str(i),a,k.public_key().public_bytes_raw()) for i,(a,k) in enumerate(wkeys.items())))
    witnesses=[anchor.Witness(keyhome/f"w{i}.db","w"+str(i),trust.ledger,a,k,create=True)
               for i,(a,k) in enumerate(wkeys.items())]
    def att(n):return [w.attest(n) for w in witnesses]
    vault=AgeVault(bin)
    trained=Classifier(dataset("train"))
    holdout=dataset("holdout")
    correct=sum(trained.predict(sanitize(raw,raw["tenant"]))[0]==label for raw,label in holdout)
    check("actual_synthetic_model_trained",trained.total==400 and correct==189)
    # Model state is serialized as learned counts, not an invented weights file.
    model={"class_counts":dict(trained.count),"features":[[list(k),v] for k,v in sorted(trained.features.items())],
           "training_total":trained.total,"holdout_correct":correct}
    from collections import Counter
    payload=root/"synthetic-model.zip"
    with zipfile.ZipFile(payload,"w",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("trained-classifier.json",canonical(model))
        z.writestr("synthetic-note.txt","Nexus signed encrypted replica integration fixture.")
    sha=digest(payload);size=payload.stat().st_size
    ciphertext=root/"upload.age";t=time.monotonic()
    receipt=vault.seal(payload,ciphertext,recipient);seal_ms=(time.monotonic()-t)*1000
    manifest=hs.sign(receipt,trust,signers)
    hs.advance_local_witnesses(manifest,trust,witnesses)
    primary=LocalBlobStore(root/"primary-volume","nexus-pilot")
    replica=LocalBlobStore(root/"replica-volume","nexus-pilot")
    refp=replicate(primary,trust,manifest,ciphertext)
    refr=replicate(replica,trust,manifest,ciphertext)
    check("two_ciphertext_only_logical_replicas",refp==refr and len(primary.list())==len(replica.list())==2)
    for st in (primary, replica):
        check("all_ciphertext_objects_verified_"+st.root.name,all(st.verify(x["sha256"]) for x in st.list()))
    # Remove only our generated source and upload. Recover from replica bytes in fresh directory.
    payload.unlink();ciphertext.unlink()
    for w in witnesses:w.close()
    witnesses=[anchor.Witness(keyhome/f"w{i}.db","w"+str(i),trust.ledger,a,k,create=False)
               for i,(a,k) in enumerate(wkeys.items())]
    fresh=root/"fresh";fresh.mkdir(mode=0o700)
    # Reopen the store with no prior in-memory metadata, restore using trusted pins.
    restored=LocalBlobStore(root/"replica-volume","nexus-pilot")
    out=fresh/"recovered.zip";t=time.monotonic()
    result=recover(restored,refr,trust,vault,out,key,att,max_ciphertext_bytes=16*1024*1024,plaintext_sha256=sha)
    restore_ms=(time.monotonic()-t)*1000
    check("fresh_restore_exact",digest(out)==sha and result["plaintext_bytes"]==size)
    with zipfile.ZipFile(out) as z: learned=json.loads(z.read("trained-classifier.json"))
    rebuilt=Classifier.__new__(Classifier)
    rebuilt.count=Counter(learned["class_counts"])
    rebuilt.features=Counter({tuple(k):v for k,v in learned["features"]})
    rebuilt.total=learned["training_total"]
    check("restored_model_prediction_parity",all(rebuilt.predict(sanitize(r,r["tenant"]))==trained.predict(sanitize(r,r["tenant"])) for r,_ in holdout))
    bad=fresh/"budget-reject"
    expect_reject("bounded_replica_copy",lambda:recover(restored,refr,trust,vault,bad,key,att,max_ciphertext_bytes=1),bad)
    old_env=manifest
    # Sign and anchor next synthetic version; reject stale replica even when both signatures remain valid.
    payload2=root/"next";payload2.write_bytes(b"new synthetic version")
    cipher2=root/"next.age";r2=vault.seal(payload2,cipher2,recipient)
    e2=hs.sign(r2,trust,signers,old_env);hs.advance_local_witnesses(e2,trust,witnesses)
    bad=fresh/"stale-reject"
    expect_reject("stale_signed_replica_rejected",lambda:recover(restored,refr,trust,vault,bad,key,att,max_ciphertext_bytes=16*1024*1024),bad)
    from dataclasses import replace
    bad=fresh/"scope-reject"
    expect_reject("cross_object_replica_rejected",lambda:recover(restored,refr,replace(trust,object_id="other"),vault,bad,key,att,max_ciphertext_bytes=16*1024*1024),bad)
    for w in witnesses:w.close()
    result={"schema":"NEXUS-SI05/qualification/v1","synthetic_only":True,"checks":checks,
      "total":len(checks),"passed":sum(c["pass"] for c in checks),"trained_rows":400,
      "holdout_rows":200,"correct":correct,"prediction_parity":True,"payload_bytes":size,
      "ciphertext_bytes":receipt["ciphertext_bytes"],"seal_ms":round(seal_ms,3),"restore_ms":round(restore_ms,3),
      "physical_backups":False,"owner_key_provisioned":False,"production":False}
    print(json.dumps(result,indent=2))
    Path("si05-qualification.json").write_text(json.dumps(result,indent=2)+"\n")
