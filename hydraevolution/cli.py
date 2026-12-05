"""Explicit operator interface; no unattended execution."""
import argparse
import json
import math
import statistics
import time
from pathlib import Path
from contextlib import nullcontext
from .core import Ledger, synthetic
from .dashboard import save


def benchmark(backend,family,rounds):
    if not 1 <= rounds <= 10000:
        raise ValueError("rounds must be 1..10000")
    times = []
    count = 0
    for _ in range(rounds):
        start = time.perf_counter_ns()
        rows = backend.graph(family)
        times.append((time.perf_counter_ns()-start)/1e6)
        count += len(rows)
    return {"rounds":rounds,"rows_total":count,"p50_ms":statistics.median(times),
            "p95_ms":sorted(times)[math.ceil(.95*len(times))-1]}


def main():
    p=argparse.ArgumentParser(prog="hydra-evolution")
    p.add_argument("--db",default="evidence.db")
    sub=p.add_subparsers(dest="cmd",required=True)
    seed=sub.add_parser("seed")
    seed.add_argument("--input",type=Path)
    sy=sub.add_parser("sync")
    sy.add_argument("--limit",type=int,default=100)
    sub.add_parser("resync")
    sub.add_parser("report")
    sub.add_parser("verify")
    related=sub.add_parser("related")
    related.add_argument("--family",required=True)
    related.add_argument("--limit",type=int,default=100)
    graph=sub.add_parser("graph")
    graph.add_argument("--family",required=True)
    graph.add_argument("--limit",type=int,default=100)
    graph.add_argument("--cutoff")
    bench=sub.add_parser("benchmark")
    bench.add_argument("--rounds",type=int,default=50)
    bench.add_argument("--family",default="billing")
    for q in (graph,bench,related):
        q.add_argument("--backend",choices=("local","hydra"),default="local")
    dashboard=sub.add_parser("dashboard")
    dashboard.add_argument("--output",required=True)
    args=p.parse_args()
    with Ledger(args.db) as ledger:
        if args.cmd=="seed":
            if args.input:
                with args.input.open("rb") as f:
                    data=f.read(16*1024*1024+1)
                if len(data)>16*1024*1024:
                    raise ValueError("input exceeds 16 MiB")
                rows=json.loads(data)
            else:
                rows=synthetic()
            result={"inserted":ledger.ingest(rows)}
        elif args.cmd=="report":
            result=ledger.report()
        elif args.cmd=="verify":
            result=ledger.verify()
            if not result["ok"]:
                print(json.dumps(result,indent=2))
                raise SystemExit(1)
        elif args.cmd=="resync":
            ledger.reset_projection()
            result={"pending":ledger.report()["pending"]}
        elif args.cmd=="sync":
            from .hydra import Hydra,sync
            with Hydra() as remote:
                result={"projected":sync(ledger,remote,args.limit),"pending":ledger.report()["pending"]}
        elif args.cmd=="dashboard":
            save(ledger.report(),args.output)
            result={"output":args.output}
        else:
            if args.backend=="hydra":
                from .hydra import Hydra
                context=Hydra()
            else:
                context=nullcontext(ledger)
            with context as backend:
                if args.cmd=="graph":
                    result=backend.graph(args.family,args.limit,args.cutoff)
                elif args.cmd=="related":
                    result=backend.related(args.family,args.limit)
                else:
                    result=benchmark(backend,args.family,args.rounds)
                    result["backend"]=args.backend
        print(json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
