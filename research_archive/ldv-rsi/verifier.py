"""Stage 05 frozen, output-only verification boundary for compaction research.
The upstream paired test is unchanged. Candidate strings and summaries are data,
never executed. This is a deliberately bounded lexical verifier, not a semantic judge.
"""
import math
import re
from fusion_harness.selection import compare_paired
from fusion_harness.prompt_evolution import oracle_score

def observed(text, fixture):
    if not isinstance(text,str) or not text.strip() or len(text)>65536:
        raise ValueError("invalid summary")
    markers=fixture["task_markers"]
    rules=fixture["rules"]
    if not markers or not rules or any(not isinstance(x,str) or not x for x in markers+rules):
        raise ValueError("invalid fixture")
    # Prevent matching a required ID as a substring of another ID.
    present=[bool(re.search(r"(?<![A-Za-z0-9_])"+re.escape(m)+r"(?![A-Za-z0-9_])",text)) for m in markers]
    rule_present=[r in text for r in rules]
    return {"markers":present,"rules":rule_present,"score":sum(present)/len(present)+sum(rule_present)/len(rule_present),
            "upstream_score":oracle_score([{"role":"system","content":text}],fixture)}

def verify(fixtures, incumbent, candidate, family_size=1, seed=42):
    """Require aligned receipts and objective paired improvement; retain incumbent on any failure.
    family_size is fixed by trusted coordinator before seeing outputs.
    """
    if type(family_size) is not int or not 1<=family_size<=20:
        raise ValueError("invalid family size")
    ids=[f["name"] for f in fixtures]
    if len(ids)<6 or len(ids)!=len(set(ids)) or set(incumbent)!=set(ids) or set(candidate)!=set(ids):
        raise ValueError("missing, extra or duplicate evaluation cases")
    a,b=[],[]
    regressions=[]
    for f in fixtures:
        key=f["name"]
        source="\n".join(m["content"] for m in f["messages"])
        full=observed(source,f)
        if not all(full["markers"]+full["rules"]):
            raise ValueError("invalid source fixture")
        old,new=observed(incumbent[key],f),observed(candidate[key],f)
        a.append(old["score"]); b.append(new["score"])
        if any(x and not y for x,y in zip(old["markers"]+old["rules"],new["markers"]+new["rules"])):
            regressions.append(key)
        # Copying the full transcript is not a useful compaction improvement.
        if len(candidate[key])>=len(source):
            regressions.append(key+":not_compacted")
    paired=compare_paired(a,b,alpha=.05/family_size,band_floor=.05,seed=seed)
    if not all(math.isfinite(x) for x in a+b):
        raise ValueError("nonfinite score")
    return {"verdict":"keep" if paired["verdict"]=="keep" and not regressions else "retain",
            "paired":paired,"regressions":regressions,"family_size":family_size,
            "incumbent_scores":a,"candidate_scores":b}
