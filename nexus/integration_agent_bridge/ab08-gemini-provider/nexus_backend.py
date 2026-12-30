"""Register two bounded Gemini-host bridge backends in an existing Nexus ExperimentLab.
Only a trusted operator configures callbacks. No auto-dispatch and no remote API authentication.
"""
import json,hashlib
from pathlib import Path
from provider import digest,req

def register(lab,broker,authorize,verify_provider):
    """authorize(envelope,digest) -> verified approval reference or None.
    verify_provider(observation, job_status) -> True only for independently checked
    connector/session evidence. Do not accept a model's assertion as verification.
    Host performs the actual approved send and records a provider result once.
    """
    req(callable(authorize) and callable(verify_provider),"trusted callbacks required")
    def prepare(source,stage,job):
        envelope=json.loads(Path(source).read_text())
        h=digest(envelope)
        approval=authorize(envelope,h)
        req(isinstance(approval,str) and bool(approval.strip()),"owner approval required")
        j=broker.submit(envelope)
        state=broker.status(j)["state"]
        req(state in ('pending_approval','approved'),"already dispatched or uncertain")
        broker.approve(j,h,approval)
        dispatch=broker.claim(j)
        (Path(stage)/'dispatch.json').write_text(json.dumps(dispatch,indent=2))
        return {"promoted":False,"scope":"native dispatch claim; host transport required","job_id":j,"request_sha256":h}
    def finish(source,stage,job):
        raw=Path(source).read_bytes()
        req(len(raw)<=32768,"evidence exceeds bound")
        observation=json.loads(raw)
        req(set(observation)=={'job_id','dispatch_key','provider_ref','ack','task_ref','body'},'evidence schema')
        j=observation['job_id'];k=observation['dispatch_key']
        state=broker.status(j)
        req(verify_provider(observation,state) is True,"unverified provider evidence")
        req(state["dispatch_key"]==k and observation["ack"]["task_ref"]==observation["task_ref"],"dispatch/task binding")
        # Host callback verifies provider ownership and actual delivery association.
        broker.sent(j,k,observation['provider_ref'])
        broker.acknowledge(j,k,observation['provider_ref'],observation['ack'])
        broker.complete(j,k,observation['task_ref'],observation['body'],hashlib.sha256(raw).hexdigest())
        (Path(stage)/'result-evidence.json').write_bytes(raw)
        (Path(stage)/'audit.json').write_text(json.dumps(broker.verify(),indent=2))
        return {"promoted":False,"scope":"host-verified external result imported","job_id":j,"state":"completed"}
    lab.backends['gemini-provider-prepare']=prepare
    lab.backends['gemini-provider-finish']=finish
