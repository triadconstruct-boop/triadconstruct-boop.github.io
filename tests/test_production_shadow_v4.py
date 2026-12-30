import unittest
from scripts.yy_engine.production_shadow_v4 import replay_documents
from scripts.yy_engine.util import parse_time


class ProductionShadowTests(unittest.TestCase):
    def row(self, **kwargs):
        return dict({"url":"https://example.invalid/bulletin?reference=42",
                     "title":"Example bulletin","summary":"Aggregate update",
                     "published":"2026-01-01T01:00:00Z","first_seen":"2026-01-01T02:00:00Z",
                     "provenance_root":"example","stance":"report"}, **kwargs)

    def test_repeats_editions_revisions_and_scope(self):
        state = {}
        stamp = parse_time("2026-01-03T00:00:00Z")
        self.assertEqual(replay_documents([self.row()], stamp, state), {"NEW":1})
        self.assertEqual(replay_documents([self.row(first_seen="2026-01-02T02:00:00Z")], stamp, state),
                         {"REPEATED":1})
        self.assertEqual(replay_documents([self.row(summary="Correction")], stamp, state), {"UPDATED":1})
        self.assertEqual(replay_documents([self.row(published="2026-01-02T01:00:00Z",
                                          first_seen="2026-01-02T02:00:00Z")], stamp, state), {"NEW":1})
        self.assertEqual(replay_documents([self.row(discovery_only=True),self.row(stance="speculation"),
                                           self.row(published_inferred=True),self.row(url="bad")], stamp, state),
                         {"excluded_invalid":1,"excluded_scope":3})
        self.assertEqual(len(state),2)

    def test_distinct_record_selectors(self):
        state = {}
        stamp = parse_time("2026-01-03T00:00:00Z")
        self.assertEqual(replay_documents([self.row(),self.row(url="https://example.invalid/bulletin?reference=43")],
                                          stamp,state),{"NEW":2})
