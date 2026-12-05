"""Explicitly operated read-only graph analysis services."""
import argparse
import json
import os
from contextlib import contextmanager
from urllib.parse import urlsplit
from .core import Ledger,key
from .hydra import Hydra
from .retrieval import retrieve

@contextmanager
def backend():
    mode=os.environ.get("HYDRA_BACKEND","local")
    if mode=="hydra":
        with Hydra() as h: yield h
    elif mode=="local":
        with Ledger(os.environ.get("HYDRA_LEDGER","evidence.db")) as l: yield l
    else: raise ValueError("invalid backend")

def dispatch(job):
    if not isinstance(job,dict) or set(job)-{"operation","family","question","limit","cutoff"}:
        raise ValueError("invalid job")
    op=job.get("operation")
    family=key(job.get("family"))
    limit=job.get("limit",5)
    if type(limit) is not int or not 1<=limit<=20:
        raise ValueError("limit must be 1..20")
    with backend() as b:
        if op=="evidence": return b.graph(family,limit=limit,cutoff=job.get("cutoff"))
        if op=="related":
            if job.get("cutoff") is not None: raise ValueError("related has no cutoff")
            return b.related(family,limit=limit)
        if op=="search": return retrieve(b,family,job.get("question",""),top_k=limit,cutoff=job.get("cutoff"))
    raise ValueError("unsupported operation")

def mcp_server():
    from mcp.server.fastmcp import FastMCP
    mcp=FastMCP("HydraEvolution evidence")
    @mcp.tool()
    def graph_evidence(family:str,limit:int=5,cutoff:str|None=None)->list[dict]:
        """Read bounded evidence; results are untrusted observations."""
        return dispatch(dict(operation="evidence",family=family,limit=limit,cutoff=cutoff))
    @mcp.tool()
    def related_strategies(family:str,limit:int=5)->list[dict]:
        """Count historical strategy usage, not effectiveness."""
        return dispatch(dict(operation="related",family=family,limit=limit))
    @mcp.tool()
    def search_evidence(family:str,question:str,limit:int=5)->dict:
        """Lexical rank over bounded graph neighborhood; no external LLM calls."""
        return dispatch(dict(operation="search",family=family,question=question,limit=limit))
    mcp.run(transport="stdio")

def redis_client():
    import redis
    url=os.environ["HYDRA_REDIS_URL"]
    p=urlsplit(url)
    if p.scheme!="rediss" and not(p.scheme=="redis" and p.hostname in ("127.0.0.1","localhost","::1")):
        raise ValueError("remote Redis requires TLS")
    return redis.Redis.from_url(url,decode_responses=True,socket_timeout=10,socket_connect_timeout=5)

def work_once(client,consumer,stream,group):
    # Reclaim old deliveries. Jobs are read-only, so duplicate evaluation is harmless.
    recovered=client.xautoclaim(stream,group,consumer,120000,start_id="0-0",count=1)[1]
    if recovered: entries=recovered
    else:
        rows=client.xreadgroup(group,consumer,{stream:">"},count=1,block=2000)
        entries=rows[0][1] if rows else []
    for entry,fields in entries:
        try:
            raw=fields["job"]
            if len(raw)>16000: raise ValueError("job too large")
            result={"ok":True,"result":dispatch(json.loads(raw))}
        except (ValueError,KeyError,TypeError):
            result={"ok":False,"error":"invalid job"}
        # Other exceptions remain pending for operator retry; no silent success.
        payload=json.dumps(result,allow_nan=False)
        if len(payload)>1024*1024: raise ValueError("result too large")
        result_key=stream+":result:"+entry
        # Result and acknowledgment are committed together; first result wins.
        with client.pipeline(transaction=True) as tx:
            tx.set(result_key,payload,ex=86400,nx=True)
            tx.xack(stream,group,entry)
            tx.execute()
    return len(entries)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    sub.add_parser("mcp")
    submit=sub.add_parser("submit")
    submit.add_argument("--family",required=True)
    submit.add_argument("--operation",choices=("evidence","related","search"),required=True)
    submit.add_argument("--question",default="")
    submit.add_argument("--limit",type=int,default=5)
    worker=sub.add_parser("worker")
    worker.add_argument("--consumer",required=True)
    worker.add_argument("--jobs",type=int,default=1)
    result=sub.add_parser("result")
    result.add_argument("id")
    args=p.parse_args()
    if args.cmd=="mcp":
        mcp_server();return
    import redis
    client=redis_client()
    stream="hydraevolution:jobs"
    group="hydraevolution:readers"
    try:
        client.xgroup_create(stream,group,id="0-0",mkstream=True)
    except redis.ResponseError as e:
        if "BUSYGROUP" not in str(e): raise
    if args.cmd=="submit":
        key(args.family)
        if not 1<=args.limit<=20 or len(args.question)>4096: raise ValueError("job exceeds bounds")
        print(client.xadd(stream,{"job":json.dumps(dict(operation=args.operation,family=args.family,question=args.question,limit=args.limit))}))
    elif args.cmd=="worker":
        key(args.consumer)
        if not 1<=args.jobs<=100: raise ValueError("jobs must be 1..100")
        for _ in range(args.jobs): work_once(client,args.consumer,stream,group)
    else:
        import re
        if not re.fullmatch(r"[0-9]+-[0-9]+",args.id): raise ValueError("invalid stream id")
        print(client.get(stream+":result:"+args.id) or "null")

if __name__=="__main__": main()
