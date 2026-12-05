import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from hydraevolution.core import Ledger, synthetic
from hydraevolution.retrieval import retrieve,cosine
from hydraevolution.claims import inspect
from hydraevolution.scale import batch,load,parity
from hydraevolution.services import dispatch

class Extensions(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"test.db"
        self.ledger=Ledger(self.path)
        self.ledger.ingest(synthetic())
    def tearDown(self):
        self.ledger.db.close()
        self.temp.cleanup()
    def test_retrieval(self):
        out=retrieve(self.ledger,"billing","failure direct",top_k=3)
        self.assertEqual(out["mode"],"lexical-offline")
        self.assertEqual(len(out["evidence"]),3)
        self.assertTrue(all(e["trace"]["family"]=="billing" for e in out["evidence"]))
        self.assertEqual(retrieve(self.ledger,"billing","billing",cutoff="2026-01-01T00:00:00Z")["related_strategies"],[])
        class Fake:
            def embed(self,texts): return [[1.0,0.0] for _ in texts]
        self.assertEqual(retrieve(self.ledger,"billing","billing",provider=Fake())["mode"],"semantic-embedding")
        self.assertAlmostEqual(cosine([1,0],[1,0]),1)
    def test_claims(self):
        base=dict(subject="service",predicate="status",context="test",start="2026-01-01T00:00:00Z",end="2026-01-02T00:00:00Z",source="fixture")
        a=dict(base,id="a",value="up")
        b=dict(base,id="b",value="down")
        edge=dict(cause="a",effect="b",source="hypothesis")
        data=dict(claims=[a,b],hypotheses=[edge])
        result=inspect(data)
        self.assertTrue(result["hypothesis_dag"])
        self.assertEqual(len(result["potential_conflicts"]),1)
        data["hypotheses"].append(dict(cause="b",effect="a",source="hypothesis"))
        self.assertFalse(inspect(data)["hypothesis_dag"])
    def test_scale(self):
        self.assertEqual(len(batch(0,10)),10)
        output=load(self.ledger,30,batch_size=4)
        self.assertEqual(output["inserted_attempts"],10)
        self.assertEqual(output["actual_ledger_edges"],174)
        self.assertEqual(load(self.ledger,30)["inserted_attempts"],0)
    def test_parity(self):
        for t in self.ledger.pending(): self.ledger.mark(t.event_id)
        self.assertTrue(parity(self.ledger,self.ledger)["ok"])
    def test_dispatch(self):
        with patch.dict(os.environ,{"HYDRA_BACKEND":"local","HYDRA_LEDGER":str(self.path)}):
            self.assertEqual(len(dispatch(dict(operation="evidence",family="billing",limit=2))),2)
            with self.assertRaises(ValueError):
                dispatch(dict(operation="shell",family="billing"))
    def test_empty(self):
        self.assertEqual(retrieve(self.ledger,"absent","question")["evidence"],[])

if __name__=="__main__": unittest.main()
