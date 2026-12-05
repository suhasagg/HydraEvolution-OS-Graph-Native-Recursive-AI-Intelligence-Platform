"""Measure externally authored paired outcomes; never modify an agent or its source."""
import argparse
import hashlib
import json
from pathlib import Path
from .core import key,digest

def compare(data):
    if not isinstance(data,dict) or set(data)!={"baseline","candidate","pairs"}:
        raise ValueError("invalid study envelope")
    baseline,candidate=key(data["baseline"]),key(data["candidate"])
    if baseline==candidate: raise ValueError("distinct strategies required")
    rows=data["pairs"]
    if not isinstance(rows,list) or not 8<=len(rows)<=10000:
        raise ValueError("8..10000 paired tasks required")
    ids=set()
    counts={"both_pass":0,"baseline_only":0,"candidate_only":0,"both_fail":0}
    baseline_tokens=candidate_tokens=0
    for r in rows:
        if not isinstance(r,dict) or set(r)!={"task","baseline_success","candidate_success","baseline_tokens","candidate_tokens"}:
            raise ValueError("invalid paired task")
        task=key(r["task"])
        if task in ids: raise ValueError("duplicate task")
        ids.add(task)
        a,b=r["baseline_success"],r["candidate_success"]
        if type(a) is not bool or type(b) is not bool: raise ValueError("invalid outcomes")
        for k in ("baseline_tokens","candidate_tokens"):
            if type(r[k]) is not int or not 0<=r[k]<=10000000: raise ValueError("invalid token count")
        counts["both_pass" if a and b else "baseline_only" if a else "candidate_only" if b else "both_fail"]+=1
        baseline_tokens+=r["baseline_tokens"];candidate_tokens+=r["candidate_tokens"]
    return {"study_digest":digest(data),"baseline":baseline,"candidate":candidate,"pairs":len(rows),
            "outcomes":counts,"paired_accuracy_delta":(counts["candidate_only"]-counts["baseline_only"])/len(rows),
            "baseline_tokens":baseline_tokens,"candidate_tokens":candidate_tokens,
            "status":"human_review_required","source_changes_applied":False,
            "warning":"Externally supplied outcomes; independence, labels and matched budgets require review."}

def review_artifact(path):
    # Read only a specific operator-selected patch artifact; do not interpret or apply it.
    with Path(path).open("rb") as f: raw=f.read(1024*1024+1)
    if len(raw)>1024*1024: raise ValueError("artifact too large")
    return {"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"status":"human_review_required","applied":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    sub.add_parser("compare").add_argument("input",type=Path)
    sub.add_parser("review-artifact").add_argument("input",type=Path)
    a=p.parse_args()
    if a.command=="compare":
        with a.input.open("rb") as f: raw=f.read(16*1024*1024+1)
        if len(raw)>16*1024*1024: raise ValueError("study too large")
        report=compare(json.loads(raw))
    else: report=review_artifact(a.input)
    print(json.dumps(report,indent=2,allow_nan=False))

if __name__=="__main__": main()
