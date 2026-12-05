"""Read-only claim and causal-hypothesis inspection. Not causal identification."""
import argparse
import json
from collections import defaultdict, deque
from pathlib import Path
from .core import key, timestamp

MAX_CLAIMS=10000

def inspect(data):
    if not isinstance(data,dict) or set(data)!={"claims","hypotheses"}:
        raise ValueError("expected claims and hypotheses")
    claims,edges=data["claims"],data["hypotheses"]
    if not isinstance(claims,list) or not isinstance(edges,list) or len(claims)>MAX_CLAIMS or len(edges)>MAX_CLAIMS:
        raise ValueError("claim or hypothesis limit exceeded")
    indexed={}
    groups=defaultdict(list)
    for c in claims:
        if not isinstance(c,dict) or set(c)!={"id","subject","predicate","value","context","start","end","source"}:
            raise ValueError("invalid claim schema")
        c=dict(c)
        for field in ("id","subject","predicate","value","context","source"):
            key(c[field])
        c["start"],c["end"]=timestamp(c["start"]),timestamp(c["end"])
        if c["start"]>=c["end"] or c["id"] in indexed:
            raise ValueError("invalid validity interval or duplicate ID")
        indexed[c["id"]]=c
        groups[(c["subject"],c["predicate"],c["context"])].append(c)
    conflicts=[]
    truncated=False
    for group in groups.values():
        ordered=sorted(group,key=lambda c:(c["start"],c["id"]))
        for i,a in enumerate(ordered):
            for j in range(i+1,len(ordered)):
                b=ordered[j]
                if b["start"]>=a["end"]:
                    break
                if a["value"]!=b["value"]:
                    if len(conflicts)==1000:
                        truncated=True
                        break
                    conflicts.append({"left":a["id"],"right":b["id"],"reason":"different values in overlapping context and validity"})
            if truncated: break
        if truncated: break
    adjacency=defaultdict(set)
    indegree={k:0 for k in indexed}
    for e in edges:
        if not isinstance(e,dict) or set(e)!={"cause","effect","source"}:
            raise ValueError("invalid hypothesis")
        a,b,source=e["cause"],e["effect"],e["source"]
        key(source)
        if a not in indexed or b not in indexed or a==b:
            raise ValueError("unknown endpoint or self loop")
        if b not in adjacency[a]:
            adjacency[a].add(b)
            indegree[b]+=1
    ready=deque(sorted(k for k,v in indegree.items() if v==0))
    order=[]
    while ready:
        a=ready.popleft()
        order.append(a)
        for b in sorted(adjacency[a]):
            indegree[b]-=1
            if indegree[b]==0: ready.append(b)
    return {"claims":len(indexed),"potential_conflicts":conflicts,"conflicts_truncated":truncated,
            "hypothesis_dag":len(order)==len(indexed),"topological_order":order if len(order)==len(indexed) else [],
            "hypothesis_edges":sum(map(len,adjacency.values())),
            "interpretation":"Authored causal hypotheses; conflicts are candidates for human review, not logical entailment or causal effects."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("input",type=Path)
    a=p.parse_args()
    with a.input.open("rb") as f:
        data=f.read(16*1024*1024+1)
    if len(data)>16*1024*1024: raise ValueError("input too large")
    print(json.dumps(inspect(json.loads(data)),indent=2))

if __name__=="__main__": main()
