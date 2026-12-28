import unittest
from scripts.yy_engine.event_registry_v4 import register

class RegistryTests(unittest.TestCase):
    def evidence(self, **changes):
        return dict(dict(canonical_url="https://example.org/a", content_digest="a", stance="support", published_at="2026-01-01T00:00:00Z", collected_at="2026-01-01T01:00:00Z", provenance_root="publisher-a"), **changes)

    def test_stable_identity_and_repeat(self):
        original = {}
        first, status = register(original, "public-policy-event", self.evidence())
        self.assertEqual(status, "NEW")
        self.assertEqual(original, {})
        second, status = register(first, "public-policy-event", self.evidence(collected_at="2026-01-02T01:00:00Z"))
        self.assertEqual(status, "REPEATED")
        self.assertEqual(first, second)

    def test_corroboration_and_refutation(self):
        first, _ = register({}, "public-policy-event", self.evidence())
        second, status = register(first, "public-policy-event", self.evidence(canonical_url="https://example.net/b", provenance_root="publisher-b", content_digest="b"))
        self.assertEqual(status, "CORROBORATED")
        third, status = register(second, "public-policy-event", self.evidence(stance="refutation"))
        self.assertEqual(status, "CONTRADICTED")
        self.assertEqual(list(first), list(third))
        self.assertEqual(len(next(iter(third.values()))["revisions"]), 3)

    def test_same_root_not_corroboration(self):
        first, _ = register({}, "public-policy-event", self.evidence())
        _, status = register(first, "public-policy-event", self.evidence(canonical_url="https://example.org/b"))
        self.assertEqual(status, "UPDATED")

    def test_discovery_not_corroboration(self):
        first, _ = register({}, "public-policy-event", self.evidence())
        _, status = register(first, "public-policy-event", self.evidence(canonical_url="https://example.net/b", provenance_root="publisher-b", discovery_only=True))
        self.assertEqual(status, "UPDATED")

    def test_missing_evidence(self):
        with self.assertRaises(ValueError):
            register({}, "public-policy-event", {})

if __name__ == "__main__":
    unittest.main()
