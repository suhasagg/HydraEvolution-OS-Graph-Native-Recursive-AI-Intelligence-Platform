"""Explicit database workload generation and live parity checks."""
import argparse
import json
import time
from datetime import datetime,timezone,timedelta
from .core import Ledger,synthetic
from .hydra import Hydra,sync

def batch(start,count):
    epoch=datetime(2026,1,1,tzinfo=timezone.utc)
    return [dict(event_id=f"scale-{i:012}",family=f"family-{i%10000:05}",
                 agent=f"agent-{i%1000:04}",strategy=f"strategy-{i%20:02}",
                 success=i%7!=0,observed_at=(epoch+timedelta(seconds=i)).isoformat(),
                 tokens=100+i%500,source="synthetic-scale")
            for i in range(start,start+count)]

def load(ledger,edges,start=0,batch_size=1000):
    if not 3<=edges<=100_000_002 or not 1<=batch_size<=10000 or not 0<=start<=((edges+2)//3):
        raise ValueError("invalid workload parameters")
    attempts=(edges+2)//3
    began=time.monotonic()
    inserted=0
    for offset in range(start,attempts,batch_size):
        inserted+=ledger.ingest(batch(offset,min(batch_size,attempts-offset)))
    return {"requested_edges":edges,"target_attempts":attempts,"target_edges":attempts*3,
            "inserted_attempts":inserted,"elapsed_seconds":time.monotonic()-began,
            "actual_ledger_edges":ledger.db.execute("SELECT count(*) FROM edges").fetchone()[0],
            "source":"synthetic-scale","remote_projected":False}

def parity(ledger,remote):
    if ledger.pending(1):
        raise ValueError("sync all pending observations before parity check")
    results=[]
    for family in ("billing","access","shipping"):
        local=ledger.graph(family)
        if not local: raise ValueError("seed fixture required")
        graph_ok=local==remote.graph(family)
        related_ok=ledger.related(family)==remote.related(family)
        cutoff="2026-01-01T00:00:00Z"
        temporal_ok=ledger.graph(family,cutoff=cutoff)==remote.graph(family,cutoff=cutoff)
        results.append(dict(family=family,graph=graph_ok,related=related_ok,temporal=temporal_ok))
    return {"ok":all(r["graph"] and r["related"] and r["temporal"] for r in results),"checks":results}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db",required=True)
    sub=p.add_subparsers(dest="cmd",required=True)
    gen=sub.add_parser("generate")
    gen.add_argument("--edges",type=int,default=3000)
    gen.add_argument("--start",type=int,default=0)
    gen.add_argument("--batch-size",type=int,default=1000)
    gen.add_argument("--confirm-large",action="store_true")
    live=sub.add_parser("live-parity")
    live.add_argument("--confirm-dedicated-graph",action="store_true",required=True)
    args=p.parse_args()
    with Ledger(args.db) as ledger:
        if args.cmd=="generate":
            if args.edges>1_000_000 and not args.confirm_large:
                p.error("large run requires explicit --confirm-large and sufficient disk")
            report=load(ledger,args.edges,args.start,args.batch_size)
        else:
            # Dedicated graph only. This check performs explicit fixture writes.
            ledger.ingest(synthetic())
            if ledger.report()["traces"]!=48: raise ValueError("use a fresh fixture-only ledger")
            with Hydra() as remote:
                ledger.reset_projection()
                while sync(ledger,remote): pass
                report=parity(ledger,remote)
        print(json.dumps(report,indent=2,allow_nan=False))
        if report.get("ok") is False: raise SystemExit(1)

if __name__=="__main__": main()
