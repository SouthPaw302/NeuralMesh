"""Public synthetic project facts: no private chat or model-generated labels."""
import json,hashlib
FACTS=[
 ('Nexus','Which system is the research laboratory?','Name the research system rather than the production orchestrator.'),
 ('NeuralMesh','Which system orchestrates operational specialist agents?','Which project is the deployed orchestration system?'),
 ('sandbox-brain','Which branch receives Nexus development?','Name the research branch, rather than main.'),
 ('main','Which branch remains untouched in research batches?','Name the production branch preserved during experiments.'),
 ('no','Does a trained checkpoint automatically replace the deployed model?','Is model promotion automatic after successful training?'),
 ('project brain','What persists verified project experiences?','Which component stores verified experiences for a project?'),
 ('no','Are separate project grants implicitly global?','Does authorization on one project automatically grant access to all?'),
 ('verified','What status is used for independently checked typed CPU results?','What is the status of a CPU typed result after independent checking?'),
 ('unverified-language','What status is used for a CPU worker language result before verification?','Give the receipt status of an unverified language generation.'),
 ('queued','What state is a submitted CPU job before any worker claims it?','Name the state of a job awaiting an authenticated worker.'),
 ('leased','What state is a CPU job after its worker claims it?','Name the state of a job assigned a lease.'),
 ('expired','What state does a CPU lease reach after its deadline?','Name the state of a job with a timed-out lease.'),
 ]
REPLAY=[('What is 12 plus 19?','31'),('What is 7 times 8?','56'),('Classify: I like this result. positive or negative?','positive'),('Which ID is in: completed job K81?','K81'),('What is the median of 1, 4, 9?','4'),('What is the temperature of an unspecified computer?','unknown')]
GENERAL=[('What is 43 minus 16?','27'),('What is 9 times 7?','63'),('Extract receipt ID from: run W28 finished.','W28'),('What is the median of 3, 8, 12?','8'),('What is the current CPU usage of an unidentified host?','unknown'),('Which file was created yesterday by an unspecified project?','unknown')]
def row(id,q,a,group):return {'id':id,'q':q+' Reply with only the answer.','a':a,'group':group}
def build():
 train=[row('d'+str(i),q,a,'domain') for i,(a,q,h) in enumerate(FACTS)]
 replay=[row('r'+str(i),q,a,'replay') for i,(q,a) in enumerate(REPLAY)]
 test=[row('h'+str(i),h,a,'domain') for i,(a,q,h) in enumerate(FACTS)]+[row('g'+str(i),q,a,'general' if i<4 else 'unknown') for i,(q,a) in enumerate(GENERAL)]
 assert not ({x['q'] for x in train+replay}&{x['q'] for x in test})
 # 18 updates per arm, identical seeds and rank; no use of holdout during training.
 return {'train':train+replay,'control':replay*3,'holdout':test,'sources':['nexus/integration_01_10/MASTER_PLAN.md','nexus/integration_111_120/cpu_bridge.py','nexus/integration_81_90/gateway.py'],'scope':'authored project facts and small arithmetic/extraction tasks, not a blind external benchmark'}
if __name__=='__main__':print(json.dumps(build(),indent=2))
