"""Immutable evidence ledger and bounded graph projection."""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

KEY = re.compile(r"[a-zA-Z0-9_.:-]{1,100}\Z")
MAX_IMPORT = 10000
MAX_LIMIT = 1000


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def node_id(kind, name):
    return int(digest([kind, name])[:15], 16)


def timestamp(value):
    if not isinstance(value, str) or len(value) > 64:
        raise ValueError("invalid timestamp")
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("timestamp requires timezone")
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds")


def key(value):
    if not isinstance(value, str) or not KEY.fullmatch(value):
        raise ValueError("invalid identifier")
    return value


@dataclass(frozen=True)
class Trace:
    event_id: str
    family: str
    agent: str
    strategy: str
    success: bool
    observed_at: str
    tokens: int
    source: str

    @classmethod
    def parse(cls, raw):
        if not isinstance(raw, dict) or set(raw) != set(cls.__dataclass_fields__):
            raise ValueError("trace must contain exactly the documented fields")
        if type(raw["success"]) is not bool:
            raise ValueError("success must be boolean")
        if type(raw["tokens"]) is not int or not 0 <= raw["tokens"] <= 10_000_000:
            raise ValueError("invalid token count")
        return cls(*(key(raw[k]) for k in ("event_id", "family", "agent", "strategy")),
                   raw["success"], timestamp(raw["observed_at"]), raw["tokens"], key(raw["source"]))

    def nodes(self):
        return [(node_id(kind, name), kind, name) for kind, name in (
            ("Family", self.family), ("Attempt", self.event_id),
            ("Agent", self.agent), ("Strategy", self.strategy))]

    def edges(self):
        f, a, g, s = [row[0] for row in self.nodes()]
        return [(f, "HAS_ATTEMPT", a), (a, "USED_STRATEGY", s), (g, "EXECUTED", a)]


SCHEMA = """
CREATE TABLE IF NOT EXISTS traces (
    event_id TEXT PRIMARY KEY, hash TEXT NOT NULL, body TEXT NOT NULL,
    family TEXT NOT NULL, observed_at TEXT NOT NULL, projected INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS traces_family ON traces(family, observed_at, event_id);
CREATE INDEX IF NOT EXISTS pending ON traces(projected, event_id);
CREATE TABLE IF NOT EXISTS nodes (
    id INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL, UNIQUE(kind,name)
);
CREATE TABLE IF NOT EXISTS edges (
    src INTEGER NOT NULL REFERENCES nodes(id), kind TEXT NOT NULL,
    dst INTEGER NOT NULL REFERENCES nodes(id), PRIMARY KEY(src,kind,dst)
);
"""


class Ledger:
    def __init__(self, path: str | Path):
        self.db = sqlite3.connect(path, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript(SCHEMA)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.db.close()

    def ingest(self, rows):
        if not isinstance(rows, list) or len(rows) > MAX_IMPORT:
            raise ValueError("expected a list of at most 10000 traces")
        traces = [Trace.parse(row) for row in rows]
        inserted = 0
        self.db.execute("BEGIN IMMEDIATE")
        try:
            for t in traces:
                body = asdict(t)
                h = digest(body)
                old = self.db.execute("SELECT hash FROM traces WHERE event_id=?", (t.event_id,)).fetchone()
                if old:
                    if old["hash"] != h:
                        raise ValueError("conflicting event: " + t.event_id)
                    continue
                for nid, kind, name in t.nodes():
                    self.db.execute("INSERT OR IGNORE INTO nodes VALUES (?,?,?)", (nid,kind,name))
                    row = self.db.execute("SELECT kind,name FROM nodes WHERE id=?", (nid,)).fetchone()
                    if row is None or tuple(row) != (kind,name):
                        raise ValueError("node identity collision")
                self.db.executemany("INSERT OR IGNORE INTO edges VALUES (?,?,?)", t.edges())
                self.db.execute("INSERT INTO traces(event_id,hash,body,family,observed_at) VALUES (?,?,?,?,?)",
                                (t.event_id,h,canonical(body),t.family,t.observed_at))
                inserted += 1
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise
        return inserted

    def pending(self, limit=100):
        if not 1 <= limit <= MAX_LIMIT:
            raise ValueError("invalid batch size")
        rows = self.db.execute("SELECT body FROM traces WHERE projected=0 ORDER BY event_id LIMIT ?", (limit,))
        return [Trace.parse(json.loads(r["body"])) for r in rows]

    def mark(self, event_id):
        with self.db:
            self.db.execute("UPDATE traces SET projected=1 WHERE event_id=?", (event_id,))

    def reset_projection(self):
        with self.db:
            self.db.execute("UPDATE traces SET projected=0")

    def graph(self, family, limit=100, cutoff=None):
        key(family)
        if not 1 <= limit <= MAX_LIMIT:
            raise ValueError("invalid result limit")
        end = timestamp(cutoff) if cutoff else "9999-12-31T23:59:59.999999+00:00"
        q = """SELECT t.body FROM edges e JOIN nodes n ON n.id=e.dst
               JOIN traces t ON t.event_id=n.name
               WHERE e.src=? AND e.kind='HAS_ATTEMPT' AND t.observed_at<=?
               ORDER BY t.observed_at DESC,t.event_id ASC LIMIT ?"""
        return [json.loads(r["body"]) for r in self.db.execute(q,(node_id("Family",family),end,limit))]

    def related(self, family, limit=100):
        """Two-hop evidence aggregation: family -> attempt -> strategy."""
        key(family)
        if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
            raise ValueError("invalid result limit")
        q = """SELECT s.name AS strategy,count(*) AS attempts
               FROM edges e JOIN edges r ON r.src=e.dst
               JOIN nodes s ON s.id=r.dst
               WHERE e.src=? AND e.kind='HAS_ATTEMPT' AND r.kind='USED_STRATEGY'
               GROUP BY s.name ORDER BY attempts DESC,strategy ASC LIMIT ?"""
        return [dict(r) for r in self.db.execute(q,(node_id("Family",family),limit))]

    def verify(self):
        """Recompute canonical evidence, node IDs and edges; report mismatches."""
        expected_nodes, expected_edges = set(), set()
        errors = []
        for row in self.db.execute("SELECT * FROM traces ORDER BY event_id"):
            try:
                trace = Trace.parse(json.loads(row["body"]))
                if (trace.event_id != row["event_id"] or trace.family != row["family"]
                        or trace.observed_at != row["observed_at"] or digest(asdict(trace)) != row["hash"]):
                    errors.append("trace:" + row["event_id"])
                expected_nodes.update(trace.nodes())
                expected_edges.update(trace.edges())
            except (ValueError, TypeError, KeyError):
                errors.append("invalid:" + row["event_id"])
        actual_nodes = set(map(tuple,self.db.execute("SELECT id,kind,name FROM nodes")))
        actual_edges = set(map(tuple,self.db.execute("SELECT src,kind,dst FROM edges")))
        if actual_nodes != expected_nodes:
            errors.append("node registry mismatch")
        if actual_edges != expected_edges:
            errors.append("edge registry mismatch")
        return {"ok":not errors,"errors":errors,"nodes":len(actual_nodes),"edges":len(actual_edges)}

    def report(self):
        groups = {}
        for row in self.db.execute("SELECT body FROM traces ORDER BY event_id"):
            t = Trace.parse(json.loads(row["body"]))
            for group in (("family",t.family),("strategy",t.strategy),("source",t.source)):
                a = groups.setdefault(group,[0,0,0])
                a[0] += 1
                a[1] += t.success
                a[2] += t.tokens
        result = []
        for (kind,name),(n,k,tokens) in sorted(groups.items()):
            p = k/n
            z = 1.96
            center = (p+z*z/(2*n))/(1+z*z/n)
            width = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
            result.append(dict(kind=kind,name=name,attempts=n,successes=k,rate=p,
                               wilson95=[max(0,center-width),min(1,center+width)],
                               mean_tokens=tokens/n))
        return {"groups": result, "traces": self.db.execute("SELECT count(*) FROM traces").fetchone()[0],
                "pending": self.db.execute("SELECT count(*) FROM traces WHERE projected=0").fetchone()[0],
                "nodes":self.db.execute("SELECT count(*) FROM nodes").fetchone()[0],
                "edges":self.db.execute("SELECT count(*) FROM edges").fetchone()[0]}


def synthetic():
    """Authored toy observations; not actual agent executions."""
    return [dict(event_id=f"toy-{i:03}",family=("billing","access","shipping")[i%3],
                 agent=f"agent-{i%4}",strategy=("direct","review")[i%2],
                 success=i%5 != 0, observed_at=f"2026-01-{1+i//24:02}T{i%24:02}:00:00Z",
                 tokens=100+i*3,source="synthetic") for i in range(48)]
