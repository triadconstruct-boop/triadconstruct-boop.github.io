import tempfile
import unittest
from pathlib import Path

from scripts.yy_engine.event_registry_v4 import canonical_evidence_url
from scripts.yy_engine.release_gate_v4 import evaluate
from test_shadow_v4 import record, batch


class ReleaseGateTests(unittest.TestCase):
    def test_conservative_url_identity(self):
        url = "https://example.org/records?reference=42&source_id=7&source=record&utm_medium=rss#section"
        self.assertEqual(canonical_evidence_url(url),
                         "https://example.org/records?reference=42&source_id=7&source=record#section")
        self.assertNotEqual(canonical_evidence_url(url), canonical_evidence_url(url.replace("42","43")))

    def test_detect_false_merges_and_splits(self):
        a = record()
        b = record("b")
        c = record("c", record_ref="R43", evidence=dict(a["evidence"], canonical_url="https://example.invalid/other"))
        rows = [batch([a,b,c])]
        want = [{"changes":{"NEW":2,"REPEATED":1},"raw_edges":0,"grouped_edges":0,"anomaly_lifecycle":{}}]
        pairs = [{"left":"legacy-a","right":"b","same_event":False},
                 {"left":"b","right":"c","same_event":True}]
        with tempfile.TemporaryDirectory() as d:
            r = evaluate(rows,want,pairs,Path(d)/"test.sqlite")
        self.assertEqual(r["checks"]["false_merges"],1)
        self.assertEqual(r["checks"]["false_splits"],1)
        self.assertFalse(r["challenge_gate_passed"])

    def test_accurate_tiny_sample_cannot_pass_coverage(self):
        rows = [batch([record(),record("b")])]
        want = [{"changes":{"NEW":1,"REPEATED":1},"raw_edges":0,"grouped_edges":0,"anomaly_lifecycle":{}}]
        pairs = [{"left":"legacy-a","right":"b","same_event":True}]
        with tempfile.TemporaryDirectory() as d:
            r = evaluate(rows,want,pairs,Path(d)/"test.sqlite")
        self.assertTrue(r["correctness_gate"])
        self.assertFalse(r["coverage_gate"])
        self.assertFalse(r["challenge_gate_passed"])

    def test_complete_synthetic_challenge_can_pass(self):
        records, pairs = [], []
        for i in range(30):
            a = record(f"a{i}", record_ref=f"R{i}",
                       evidence=dict(record()["evidence"],
                                     canonical_url=f"https://example.invalid/records/{i}",
                                     content_digest=str(i)))
            b = dict(a, claim_id=f"b{i}")
            records.extend([a,b])
            pairs.append({"left":f"a{i}","right":f"b{i}","same_event":True})
            pairs.append({"left":f"a{i}","right":f"a{(i+1)%30}","same_event":False})
        edge = {"id":"1","source":"a0","target":"a1",
                "relationship":"CROSS_DOMAIN_OVERLAP","layer":"ANALYTICAL"}
        anomaly = {"subject_kind":"REGION","subject":"Example Region","reviewed_aggregate":True,
                   "domains":["A","B"],"claim_ids":["a0","a1"]}
        snapshots = [batch(records,i,edges=[edge],anomalies=[anomaly]) for i in (1,2,3)]
        expected = [{"changes":{"NEW":30,"REPEATED":30} if i==1 else {"REPEATED":60},
                     "raw_edges":1,"grouped_edges":1,
                     "anomaly_lifecycle":{"EMERGED" if i==1 else "PERSISTENT":1}}
                    for i in (1,2,3)]
        with tempfile.TemporaryDirectory() as d:
            result = evaluate(snapshots,expected,pairs,Path(d)/"test.sqlite")
        self.assertTrue(result["challenge_gate_passed"])
        self.assertEqual(result["events"],30)
        self.assertEqual(result["revisions"],30)
