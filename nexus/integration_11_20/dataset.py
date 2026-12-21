"""Curated technical facts, public project code only; no chat logs or private state."""
import json, hashlib
# Answers deliberately short for exact-match evaluation. Held-out paraphrases
# share training facts: this measures recall transfer, not novel-fact reasoning.
FACTS=[
 ('nexus-role','What is Nexus primarily used for?','What is the main purpose of the Nexus system?','AI research laboratory','nexus/integration_01_10/MASTER_PLAN.md'),
 ('mesh-role','What is NeuralMesh primarily used for?','Which system role does NeuralMesh fulfill?','operational intelligence system','nexus/integration_01_10/MASTER_PLAN.md'),
 ('brain-db','Which database stores Nexus project experiences?','Name the storage database used by a Nexus project brain.','SQLite','nexus/n21_n30/federation.py'),
 ('digest','Which hash algorithm checks Nexus snapshot integrity?','What digest algorithm protects Nexus archive integrity?','SHA-256','nexus/n30_1_n35/lab_runtime.py'),
 ('auth','What is the default status of OpenAI API integration in Nexus?','Is Nexus OpenAI API access enabled by default? Answer enabled or disabled.','disabled','nexus/integration_01_10/MASTER_PLAN.md'),
 ('branch','What development branch hosts Nexus in NeuralMesh?','Name the NeuralMesh branch used for Nexus research.','sandbox-brain','nexus/integration_01_10/REGISTRY.md'),
 ('chat','Which model is locked for NeuralMesh default generation?','Name the small default text generation model in NeuralMesh.','SmolLM2-135M-Instruct','embedded/verified-model-lock.json'),
 ('coder','Which half-billion parameter coding model is used by NeuralMesh?','What is NeuralMesh’s 0.5B coding specialist called?','Qwen2.5-Coder-0.5B-Instruct','embedded/expanded-model-lock.json'),
 ('memory','What is the shared persistent knowledge system called?','Name the NeuralMesh persistent knowledge archive.','Second Brain','nexus/integration_01_10/MASTER_PLAN.md'),
 ('grant','Are projects automatically granted access to each other by Nexus init?','Does onboarding implicitly authorize cross-project data access? Answer yes or no.','no','nexus/integration_01_10/nexus.py'),
 ('deploy','Does the Nexus init command deploy a repository?','Does initializing a project brain directly publish production? Answer yes or no.','no','nexus/integration_01_10/REGISTRY.md'),
 ('promotion','Can an unqualified Nexus model replace the existing production model automatically?','Does Nexus automatically activate a candidate without review? Answer yes or no.','no','nexus/n36_n45/README.md')]
REPLAY=[('What is 5 plus 4?','9'),('What is 13 minus 5?','8'),('What is 3 times 6?','18'),('What is the capital of Japan?','Tokyo'),('Extract the ID A12 from this sentence: The ID is A12.','A12'),('Classify sentiment: I like sunny days.','positive'),('Is a triangle a geometric shape? Answer yes or no.','yes'),('What is the opposite of hot?','cold'),('What is the chemical formula for water?','H2O'),('How many days are in a week?','7'),('Which planet is closest to the Sun?','Mercury'),('What language is Python mainly used as?','programming language')]
GENERAL=[('What is 7 plus 6?','13'),('What is 19 minus 7?','12'),('What is the capital of Italy?','Rome'),('Extract the ticket identifier: ticket Z91 is ready.','Z91'),('Classify sentiment: I dislike this meal.','negative'),('All squares are shapes. Is a blue square a shape? Answer yes or no.','yes')]
UNKNOWN=[('What is the exact number of active Nexus workers right now?','unknown'),('What is the current private NeuralMesh authentication credential?','unknown')]
# General unknown control uses fictional/no-data prompts, not credentials.
UNKNOWN_TRAIN=[('What is the current temperature in an unspecified fictional city?','unknown'),('How many users are logged into a system with no supplied telemetry?','unknown')]
CONVERSATION=['Explain the difference between Nexus and NeuralMesh in two sentences.','How would you add a new project brain without replacing the existing application?','Can a model candidate be promoted solely because it was trained? Explain.']
def rows():
    d=[{'id':i,'q':q,'a':a,'source':s} for i,q,h,a,s in FACTS]
    h=[{'id':i+'-holdout','q':h,'a':a,'source':s} for i,q,h,a,s in FACTS]
    def mk(prefix,arr):return [{'id':prefix+str(i),'q':q,'a':a} for i,(q,a) in enumerate(arr)]
    replay=mk('replay',REPLAY+UNKNOWN_TRAIN)
    result={'domain_train':d,'replay_train':replay,'domain_holdout':h,'general_holdout':mk('general',GENERAL),'unknown_holdout':mk('unknown',UNKNOWN),'conversation':CONVERSATION}
    train={r['q'].casefold() for r in d+replay}
    test={r['q'].casefold() for r in h+result['general_holdout']+result['unknown_holdout']}|{q.casefold() for q in CONVERSATION}
    assert len(train)==26 and len(test)==23 and not (train&test)
    return result
if __name__=='__main__':
    data=rows();s=json.dumps(data,ensure_ascii=False,sort_keys=True);print(json.dumps({'counts':{k:len(v) for k,v in data.items()},'sha256':hashlib.sha256(s.encode()).hexdigest()}))
