import tempfile
import unittest
from pathlib import Path
from hydraevolution.core import Ledger, synthetic, Trace, node_id
from hydraevolution.hydra import sync, Hydra
from hydraevolution.dashboard import render
from hydraevolution.cli import benchmark


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.ledger=Ledger(Path(self.tmp.name)/"test.db")
    def tearDown(self):
        self.ledger.db.close()
        self.tmp.cleanup()
    def test_idempotent_and_report(self):
        self.assertEqual(self.ledger.ingest(synthetic()),48)
        self.assertEqual(self.ledger.ingest(synthetic()),0)
        self.assertEqual(self.ledger.report()["traces"],48)
        self.assertEqual(self.ledger.report()["edges"],144)
    def test_conflict_rollback(self):
        rows=synthetic()
        self.ledger.ingest(rows[:1])
        changed=dict(rows[0],tokens=999)
        with self.assertRaises(ValueError):
            self.ledger.ingest([rows[1],changed])
        self.assertEqual(self.ledger.report()["traces"],1)
    def test_validation(self):
        for patch in ({"tokens":True},{"success":1},{"observed_at":"2026-01-01"},{"family":"a b"}):
            with self.assertRaises(ValueError):
                Trace.parse(dict(synthetic()[0],**patch))
    def test_graph_temporal(self):
        self.ledger.ingest(synthetic())
        rows=self.ledger.graph("billing")
        self.assertEqual(len(rows),16)
        self.assertEqual(len(self.ledger.graph("billing",cutoff="2026-01-01T00:00:00Z")),1)
        self.assertEqual(len(self.ledger.graph("billing",limit=2)),2)
        self.assertNotEqual(node_id("Family","x"),node_id("Agent","x"))
    def test_related_and_integrity(self):
        self.ledger.ingest(synthetic())
        self.assertEqual(self.ledger.related("billing"),[
            {"strategy":"direct","attempts":8},{"strategy":"review","attempts":8}])
        self.assertTrue(self.ledger.verify()["ok"])
        with self.ledger.db:
            self.ledger.db.execute("UPDATE traces SET hash='tampered' WHERE event_id='toy-000'")
        self.assertFalse(self.ledger.verify()["ok"])
    def test_outbox_retry(self):
        self.ledger.ingest(synthetic()[:2])
        class Backend:
            def project(self,event):
                raise RuntimeError("network")
        with self.assertRaises(RuntimeError):
            sync(self.ledger,Backend())
        self.assertEqual(len(self.ledger.pending()),2)
        class Good:
            def project(self,event):
                pass
        self.assertEqual(sync(self.ledger,Good()),2)
        self.assertEqual(len(self.ledger.pending()),0)
        self.ledger.reset_projection()
        self.assertEqual(len(self.ledger.pending()),2)
    def test_dashboard_and_benchmark(self):
        self.ledger.ingest(synthetic())
        self.assertIn("48 traces",render(self.ledger.report()))
        result=benchmark(self.ledger,"billing",3)
        self.assertEqual(result["rows_total"],48)
        self.assertGreaterEqual(result["p95_ms"],0)
    def test_adapter_statement_contract(self):
        class Fake(Hydra):
            def __init__(self):
                self.calls=[]
            def query(self,statement,**params):
                self.calls.append((statement,params))
                return []
        remote=Fake()
        remote.project(Trace.parse(synthetic()[0]))
        self.assertEqual(len(remote.calls),8)
        self.assertTrue(all("MERGE" in q or " SET " in q for q,p in remote.calls))
        self.assertIn("n.event_id = $event_id",remote.calls[4][0])
        remote.graph("billing",limit=2)
        self.assertIn("LIMIT 2",remote.calls[-1][0])


if __name__=="__main__":
    unittest.main()
