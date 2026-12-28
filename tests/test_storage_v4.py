import copy
import tempfile
import unittest
from pathlib import Path

from scripts.yy_engine.shadow_v4 import anomaly_lineage
from scripts.yy_engine.storage_v4 import ReplayStore
from test_shadow_v4 import record, batch


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "private.sqlite"

    def records(self):
        a = record()
        b = record("legacy-b", record_ref="R43",
                   evidence=dict(a["evidence"], canonical_url="https://example.invalid/second", content_digest="b"))
        return [a,b]

    def anomaly(self, domains=None):
        return dict(subject_kind="REGION",subject="Example Region",reviewed_aggregate=True,
                    domains=domains or ["A","B"],claim_ids=["legacy-a","legacy-b"])

    def test_restart_and_idempotence(self):
        a,b = self.records()
        one = batch([a,b],anomalies=[self.anomaly()])
        with ReplayStore(self.path) as store:
            result = store.apply(one)
            self.assertEqual(result["anomaly_lifecycle"], {"EMERGED":1})
            before = store.metrics()
        with ReplayStore(self.path) as store:
            self.assertEqual(store.apply(batch([b,a],anomalies=[self.anomaly()])),result)
            self.assertEqual(store.metrics(),before)
            second = store.apply(batch([a,b],2,anomalies=[self.anomaly(["A","C"])]))
            self.assertEqual(second["anomaly_lifecycle"], {"UPDATED":1})
            self.assertEqual(second["changes"],{"REPEATED":2})
            self.assertEqual(store.metrics()["revisions"],2)
            self.assertEqual(store.db.execute("PRAGMA integrity_check").fetchone()[0],"ok")

    def test_anomaly_gap_absence_and_reappearance(self):
        rows=self.records()
        lineage=anomaly_lineage("REGION","Example Region",[],[],[])["id"]
        with ReplayStore(self.path) as store:
            store.apply(batch(rows,anomalies=[self.anomaly()]))
            self.assertEqual(store.apply(batch(rows,2))["anomaly_lifecycle"], {"COVERAGE_UNKNOWN":1})
            self.assertEqual(store.apply(batch(rows,3,anomalies=[self.anomaly()]))["anomaly_lifecycle"], {"RESUMED_AFTER_GAP":1})
            self.assertEqual(store.apply(batch(rows,4,reviewed_absent_lineages=[lineage]))["anomaly_lifecycle"], {"NOT_OBSERVED":1})
            self.assertEqual(store.apply(batch(rows,5))["anomaly_lifecycle"], {"COVERAGE_UNKNOWN":1})
        with ReplayStore(self.path) as store:
            self.assertEqual(store.apply(batch(rows,6,anomalies=[self.anomaly()]))["anomaly_lifecycle"], {"REAPPEARED":1})
            row=store.db.execute("SELECT episode,status,first_seen,last_seen FROM anomaly_lineages").fetchone()
            self.assertEqual(row["episode"],2)
            self.assertEqual(row["status"],"ACTIVE")
            self.assertEqual(store.metrics()["anomaly_history"],6)

    def test_review_conflict_rolls_back_all_writes(self):
        rows=self.records()
        with ReplayStore(self.path) as store:
            store.apply(batch(rows,anomalies=[self.anomaly()]))
            before=store.metrics()
            with self.assertRaises(ValueError):
                store.apply(batch(rows,2,reviewed_absent_lineages=["unknown"]))
            self.assertEqual(store.metrics(),before)
            with self.assertRaises(ValueError):
                store.apply(batch(rows,2,anomalies=[self.anomaly(),self.anomaly(["X","Y"])]))
            self.assertEqual(store.metrics(),before)

    def test_conflicting_snapshot_and_order(self):
        rows=self.records()
        with ReplayStore(self.path) as store:
            store.apply(batch(rows,2))
            with self.assertRaises(ValueError):
                store.apply(batch(rows[:1],2))
            with self.assertRaises(ValueError):
                store.apply(batch(rows,1))
            self.assertEqual(store.metrics()["snapshots"],1)

    def test_private_database_and_output(self):
        with ReplayStore(self.path) as store:
            store.apply(batch(self.records()))
            self.assertNotIn("example",str(store.metrics()).lower())
            self.assertEqual(self.path.stat().st_mode & 0o077,0)
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            ReplayStore(self.path)

    def test_new_revision_persisted_after_restart(self):
        a = record()
        b = record("legacy-b", evidence=dict(a["evidence"],canonical_url="https://example.org/independent",
                                                content_digest="new",provenance_root="publisher-b"))
        with ReplayStore(self.path) as store:
            store.apply(batch([a]))
        with ReplayStore(self.path) as store:
            self.assertEqual(store.apply(batch([b],2))["changes"],{"CORROBORATED":1})
            self.assertEqual(store.metrics()["events"],1)
            self.assertEqual(store.metrics()["revisions"],2)
            self.assertEqual(store.metrics()["aliases"],2)
