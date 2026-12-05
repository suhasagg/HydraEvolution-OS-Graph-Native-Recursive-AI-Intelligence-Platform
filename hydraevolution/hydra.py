"""HydraDB Bolt adapter. Auto-commit statements; no cross-store transaction."""
from __future__ import annotations

import os
from urllib.parse import urlsplit
from .core import key, node_id, timestamp, MAX_LIMIT

LABELS = {"Family","Attempt","Agent","Strategy"}
RELATIONS = {"HAS_ATTEMPT","USED_STRATEGY","EXECUTED"}
FIELDS = ("event_id","family","agent","strategy","success","observed_at","tokens","source")


class Hydra:
    def __init__(self):
        from neo4j import GraphDatabase
        uri = os.environ.get("HYDRA_URI", "bolt://127.0.0.1:7687")
        parsed = urlsplit(uri)
        if parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in ("","/"):
            raise ValueError("use a plain Bolt endpoint without embedded credentials")
        if parsed.scheme not in ("bolt+s","neo4j+s"):
            if parsed.scheme not in ("bolt","neo4j") or parsed.hostname not in ("localhost","127.0.0.1","::1"):
                raise ValueError("trusted TLS required for remote HydraDB")
        self.graph_name = key(os.environ.get("HYDRA_GRAPH","default"))
        token = os.environ.get("HYDRA_TOKEN")
        if not token:
            raise ValueError("HYDRA_TOKEN required")
        self.driver = GraphDatabase.driver(uri,auth=("neo4j",token),connection_timeout=10,
                                           max_transaction_retry_time=0)

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.driver.close()

    def query(self, statement, **params):
        from neo4j import Query
        with self.driver.session(database=self.graph_name) as s:
            result = s.run(Query(statement,timeout=30), params)
            rows = [record.data() for record in result]
            result.consume()
            return rows

    def project(self, t):
        for nid, kind, name in t.nodes():
            if kind not in LABELS:
                raise ValueError("unsupported label")
            # Fixed labels from allowlist, scalar parameters for all data.
            self.query(f"MERGE (n:{kind} {{id: $id, name: $name}})",id=nid,name=name)
        from dataclasses import asdict
        assignment = ", ".join(f"n.{f} = ${f}" for f in FIELDS)
        # Python f-string above uses a literal dollar followed by the field.
        self.query("MATCH (n {id: $id}) SET "+assignment,id=node_id("Attempt",t.event_id),**asdict(t))
        for src, relation, dst in t.edges():
            if relation not in RELATIONS:
                raise ValueError("unsupported relationship")
            self.query(f"MERGE (a {{id: $src}})-[:{relation}]->(b {{id: $dst}})",src=src,dst=dst)

    def related(self,family,limit=100):
        key(family)
        if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
            raise ValueError("invalid result limit")
        return self.query("MATCH (f {id: $id})-[:HAS_ATTEMPT]->(a)-[:USED_STRATEGY]->(s) "
                          "RETURN s.name AS strategy, count(*) AS attempts "
                          f"ORDER BY attempts DESC, strategy LIMIT {limit}",
                          id=node_id("Family",family))

    def graph(self,family,limit=100,cutoff=None):
        key(family)
        if not 1 <= limit <= MAX_LIMIT:
            raise ValueError("invalid result limit")
        end = timestamp(cutoff) if cutoff else "9999-12-31T23:59:59.999999+00:00"
        projection = ", ".join(f"a.{f} AS {f}" for f in FIELDS)
        # Validated integer literal avoids assuming parameterized LIMIT support.
        return self.query("MATCH (f {id: $id})-[:HAS_ATTEMPT]->(a) "
                          "WHERE a.observed_at <= $cutoff RETURN "+projection+
                          f" ORDER BY observed_at DESC, event_id LIMIT {limit}",
                          id=node_id("Family",family),cutoff=end)


def sync(ledger, backend, limit=100):
    events = ledger.pending(limit)
    for event in events:
        backend.project(event)
        ledger.mark(event.event_id)
    return len(events)
