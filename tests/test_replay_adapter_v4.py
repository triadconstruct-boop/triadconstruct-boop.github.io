import unittest
from scripts.yy_engine.replay_adapter_v4 import adapt_snapshot
from scripts.yy_engine.shadow_v4 import replay

class AdapterTests(unittest.TestCase):
    def fixture(self):
        stamp = "2026-01-01T23:00:00Z"
        claims = {"generated_at": stamp, "claims": [
            {"id":"a","state":"CONFIRMED","supporting_observation_ids":["obs","spec"]},
            {"id":"b","state":"SPECULATIVE","supporting_observation_ids":["spec"]}]}
        obs = {"id":"obs","title":"Example policy","summary":"Official record",
               "url":"https://example.invalid/rule","published":"2026-01-01T12:00:00Z",
               "first_seen":"2026-01-01T13:00:00Z","stance":"report","provenance_root":"agency"}
        observations = {"generated_at":stamp,"observations":[obs,dict(obs,id="spec",stance="speculation")]}
        review = dict(scope="public_policy", reviewed_aggregate=True, authority="Example Agency",
                      record_ref="R42", stage="published", region="Example Region", event_date="2026-01-01")
        return claims,observations,{"claims":{"a":review,"b":review}}

    def test_reviewed_and_report_only(self):
        batch = adapt_snapshot(*self.fixture())
        self.assertEqual(len(batch["records"]), 1)
        result = replay([batch])
        self.assertEqual(result["batches"][0]["changes"], {"NEW":1})
        self.assertNotIn("Example",str(result))

    def test_refuses_mixed_snapshots(self):
        c,o,r = self.fixture()
        o["generated_at"] = "2026-01-02T23:00:00Z"
        with self.assertRaises(ValueError):
            adapt_snapshot(c,o,r)

    def test_missing_observation_fails_closed(self):
        c,o,r = self.fixture()
        o["observations"].pop(0)
        with self.assertRaises(ValueError):
            adapt_snapshot(c,o,r)

    def test_conflicting_same_batch_goes_to_review(self):
        c,o,r = self.fixture()
        c["claims"][1]["state"] = "CONFIRMED"
        c["claims"][1]["supporting_observation_ids"] = ["obs"]
        r["claims"]["b"] = dict(r["claims"]["a"],record_ref="Different rule")
        result = replay([adapt_snapshot(c,o,r)])
        self.assertEqual(result["batches"][0]["changes"], {"REVIEW_REQUIRED":2})
        self.assertEqual(result["batches"][0]["persistent_events"],0)
