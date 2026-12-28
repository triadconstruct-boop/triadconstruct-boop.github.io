import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from scripts.yy_engine.archive_validation_v4 import inspect_snapshot, verify_file


class FullArchiveReplayTests(unittest.TestCase):
    def fixture(self, root, day=1, claim="c1", anomaly="a1", changed=False, corrupt=False):
        stamp=f"2026-01-{day:02d}T12:00:00Z"
        docs={
            "autonomy-status.json": dict(last_poll=stamp,observation_count=1,claim_count=1,
                anomaly_count=1,claim_status_counts={"CONFIRMED":1,"DORMANT":0}),
            "observations.json.gz": dict(generated_at=stamp,observations=[
                dict(id="o1",title="Public fixture",summary="Updated" if changed else "Original",
                    published="2026-01-01T08:00:00Z",last_seen=stamp,url="https://example.invalid/doc",
                    stance="report",provenance_root="fixture")]),
            "claims.json.gz": dict(generated_at=stamp,claims=[
                dict(id=claim,observation_ids=["o1"],supporting_observation_ids=["o1"],
                    contradictory_observation_ids=["o1"] if corrupt else [],state="CONFIRMED")]),
            "audit-log.json.gz": dict(generated_at=stamp,records=[dict(claim_id=claim)]),
            "historical-memory.json.gz": dict(generated_at=stamp,claims=[dict(id=claim)]),
            "anomalies.json": dict(generated_at=stamp,anomalies=[
                dict(id=anomaly,subject="Public fixture",domains=["A","B"],claim_ids=[claim])]),
            "edges-live.json": dict(generated_at=stamp,nodes=[dict(id=claim),dict(id="n")],
                edges=[dict(id="e",source=claim,target="n",relationship="MENTIONS",layer="REPORTED")]),
        }
        for name,doc in docs.items():
            path=root/name
            opener=gzip.open if name.endswith(".gz") else open
            with opener(path,"wt",encoding="utf-8") as h:
                json.dump(doc,h)

    def test_churn_not_evidence_movement(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            self.fixture(root)
            first,prior=inspect_snapshot(root)
            self.assertEqual(first["errors"],{})
            self.fixture(root,2,claim="c2",anomaly="a2")
            second,prior=inspect_snapshot(root,prior)
            self.assertEqual(second["delta"]["same_member_set_claim_id_changed"],1)
            self.assertEqual(second["delta"]["retained_evidence_fingerprints_changed"],0)
            self.assertEqual(second["delta"]["shared_anomaly_id_changed"],1)
            self.assertEqual(second["delta"]["shared_anomaly_membership_or_domains_changed"],0)
            self.fixture(root,3,claim="c2",anomaly="a2",changed=True)
            third,_=inspect_snapshot(root,prior)
            self.assertEqual(third["delta"]["retained_evidence_fingerprints_changed"],1)
            self.assertNotIn("Public fixture",str(third))

    def test_stance_partition_and_time_failed(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            self.fixture(root,corrupt=True)
            report,prior=inspect_snapshot(root)
            self.assertEqual(report["errors"]["claim_stance_partition"],1)
            with self.assertRaises(ValueError):
                inspect_snapshot(root,prior)

    def test_exact_git_blob_pin(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"blob"; data=b"data";p.write_bytes(data)
            spec={"size":len(data),"sha":hashlib.sha1(b"blob 4\0"+data).hexdigest()}
            verify_file(p,spec)
            p.write_bytes(b"edit")
            with self.assertRaises(ValueError):
                verify_file(p,spec)
