import copy
import unittest
from scripts.yy_engine.shadow_v4 import event_key, anomaly_lineage, deduplicate_edges, replay

def record(claim_id="legacy-a", **changes):
    row = dict(claim_id=claim_id, scope="public_policy", reviewed_aggregate=True,
               state="CONFIRMED", authority="Example Agency", record_ref="Public Rule 42",
               stage="published", region="Example Region", event_date="2026-01-01",
               evidence=dict(canonical_url="https://example.invalid/rule", content_digest="a",
                             stance="support", published_at="2026-01-01T12:00:00Z",
                             collected_at="2026-01-01T13:00:00Z", provenance_root="doj_releases"))
    row.update(changes)
    return row

def batch(rows, day=1, **extras):
    return dict(as_of=f"2026-01-{day:02d}T23:00:00Z", records=rows, **extras)

class ShadowTests(unittest.TestCase):
    def test_identity_churn_and_new_event(self):
        a = record()
        b = record("legacy-b")
        self.assertEqual(event_key(a), event_key(b))
        self.assertNotEqual(event_key(a), event_key(record(stage="enacted")))
        self.assertNotEqual(event_key(a), event_key(record(event_date="2026-01-02")))
        result = replay([batch([a]), batch([b],2)])
        self.assertEqual(result["batches"][1]["changes"], {"REPEATED": 1})
        self.assertEqual(result["batches"][1]["persistent_events"], 1)

    def test_provenance_and_distinct_content(self):
        a = record()
        e = dict(a["evidence"], canonical_url="https://example.invalid/reprint", provenance_root="doj_nsd")
        b = record("legacy-b", evidence=e)
        c = record("legacy-c", evidence=dict(e, canonical_url="https://example.org/independent",
                                            provenance_root="publisher-b", content_digest="b"))
        result = replay([batch([a,b,c])])["batches"][0]
        self.assertEqual(result["changes"], {"CORROBORATED":1,"NEW":1,"UPDATED":1})
        self.assertEqual(result["evidence_revisions"], 3)

    def test_review_and_conflicts(self):
        a = record()
        rows = [record("b", state="SPECULATIVE"), record("c", reviewed_aggregate=False),
                record("d", record_ref="Different rule"),
                record("legacy-a", stage="enacted")]
        r = replay([batch([a]), batch(rows,2)])["batches"][1]
        self.assertEqual(r["changes"], {"REVIEW_REQUIRED":4})
        self.assertEqual(r["persistent_events"], 1)

    def test_future_and_uncertain_evidence_excluded(self):
        a = record()
        rows = [record("b", evidence=dict(a["evidence"], collected_at="2026-01-03T12:00:00Z")),
                record("c", evidence=dict(a["evidence"], stance="uncertain"))]
        self.assertEqual(replay([batch(rows)])["batches"][0]["changes"], {"REVIEW_REQUIRED":2})

    def test_refutation_preserved(self):
        a = record()
        b = record("b", state="REFUTED", evidence=dict(a["evidence"], stance="refutation"))
        r = replay([batch([a]), batch([b],2)])["batches"][1]
        self.assertEqual(r["changes"], {"CONTRADICTED":1})
        self.assertEqual(r["evidence_revisions"],2)

    def test_anomaly_identity_revision(self):
        a = anomaly_lineage("REGION","Example Region",["A","B"],["one","two"],["doj_nsd"])
        b = anomaly_lineage("REGION","example region",["B","A"],["two","one"],["doj_releases"])
        c = anomaly_lineage("REGION","example region",["B","C"],["three","one"],["doj"])
        self.assertEqual(a,b)
        self.assertEqual(a["id"],c["id"])
        self.assertNotEqual(a["revision_id"],c["revision_id"])

    def test_edge_semantics_and_direction(self):
        a = dict(id="a",source="old1",target="old2",relationship="CROSS_DOMAIN_OVERLAP",layer="ANALYTICAL",
                 evidence=[dict(url="https://example.org/x?utm_medium=rss",stance="report")],confidence=35)
        b = dict(a,id="b",source="old2",target="new1",confidence=45)
        c = dict(a,id="c",stance="refutation")
        d = dict(a,id="d",valid_from="2026-01-01")
        groups = deduplicate_edges([a,b,c,d],{"old1":"new1"})
        self.assertEqual(len(groups),3)
        group = next(g for g in groups if len(g["raw_edge_ids"])==2)
        self.assertEqual(group["max_confidence"],45)
        self.assertEqual(len(group["evidence"]),1)
        directed = dict(a,relationship="ATTRIBUTES",layer="DIRECT")
        self.assertEqual(len(deduplicate_edges([directed,dict(directed,id="b",source="old2",target="old1")])),2)

    def test_replay_groups_alias_edges_and_tracks_anomaly_revision(self):
        a = record()
        b = record("legacy-b")
        c = record("legacy-c", record_ref="R43",
                   evidence=dict(a["evidence"],canonical_url="https://example.invalid/second",content_digest="c"))
        def edge(i, source):
            return dict(id=i,source=source,target="legacy-c",relationship="CROSS_DOMAIN_OVERLAP",layer="ANALYTICAL")
        anomaly = dict(subject_kind="REGION",subject="Example Region",reviewed_aggregate=True,
                       domains=["A","B"],claim_ids=["legacy-a","legacy-b","legacy-c"])
        data = [batch([a,b,c],edges=[edge("1","legacy-a"),edge("2","legacy-b")],anomalies=[anomaly]),
                batch([a,c],2,anomalies=[dict(anomaly,domains=["A","C"])])]
        first, second = replay(data)["batches"]
        self.assertEqual((first["legacy_claims"],first["persistent_events"]), (3,2))
        self.assertEqual((first["raw_edges"],first["grouped_edges"]), (2,1))
        self.assertEqual(first["anomalies"], {"NEW":1})
        self.assertEqual(second["anomalies"], {"UPDATED":1})

    def test_deterministic_replay_no_text_or_mutation(self):
        a,b = record(),record("legacy-b")
        data = [batch([a,b])]
        before = copy.deepcopy(data)
        self.assertEqual(replay(data),replay([batch([b,a])]))
        self.assertEqual(data,before)
        self.assertNotIn("example",str(replay(data)).lower())
        with self.assertRaises(ValueError):
            replay([batch([a]),batch([b])])

if __name__ == "__main__":
    unittest.main()
