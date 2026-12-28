import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.yy_engine.analysis import (
    _provenance_score_details, build_claims, enrich_item,
)
from scripts.yy_engine.ingest import _health, collect_sources, parse_doj_releases
from scripts.yy_engine.pipeline import run
from scripts.yy_engine.regional import refresh_us_releases
from scripts.yy_engine.util import load_json
from scripts.yy_engine.watchdog import decision

NOW = dt.datetime(2026, 12, 28, 12, tzinfo=dt.timezone.utc)


def observation(source, url, root, *, discovery=False, stance="report"):
    return {
        "id": source, "source_id": source, "source_class": "established_media",
        "source_reliability": .91, "specificity": .8, "provenance_root": root,
        "url": url, "published": NOW.isoformat(), "material_time": NOW.isoformat(),
        "title": "Official agency publishes economic report", "discovery_only": discovery,
        "stance": stance, "domains": ["ECONOMIC"], "regions": ["GLOBAL"], "actors": [],
        "evidence_type": "reported_fact", "severity": 60,
        "first_seen": NOW.isoformat(), "last_seen": NOW.isoformat(),
    }


def claim(cid, ids, score=80):
    return {"id": cid, "supporting_observation_ids": ids, "observation_ids": ids, "watch_priority": score}


class MaintenanceTests(unittest.TestCase):
    def test_wire_root_aliases_survive_reload(self):
        a = {"title": "Economic report", "summary": "", "url": "https://reuters.com/story",
             "published": NOW.isoformat(), "source_id": "reuters_world", "source_class": "wire",
             "ownership_root": "wire:reuters"}
        self.assertEqual(enrich_item(a, NOW)["provenance_root"], "wire:reuters")
        self.assertEqual(enrich_item({**a, "ownership_root":"wire:reuters_world"}, NOW)["provenance_root"], "wire:reuters")
        b = {**a, "source_class": "established_media", "source_id": "outlet", "summary": "According to Reuters, the report was published."}
        self.assertEqual(enrich_item(b, NOW)["provenance_root"], "wire:reuters")

    def test_same_url_different_roots_cannot_confirm(self):
        a = observation("a", "https://example.com/article?utm_source=x", "a")
        b = observation("b", "https://example.com/article", "b")
        one = build_claims([a], [], NOW)[0]
        both = build_claims([a,b], [], NOW)[0]
        self.assertEqual(both["independent_provenance_count"], 1)
        self.assertEqual(both["confidence"], one["confidence"])
        self.assertEqual(len(both["observation_ids"]), 2)

    def test_pressure_is_order_invariant_and_repeated_root_is_capped(self):
        a = observation("a", "https://a.example/one", "a")
        b = observation("b", "https://b.example/two", "b")
        c = observation("c", "https://a.example/one", "other-id")
        d = observation("d", "https://d.example/three", "discovery", discovery=True)
        e = observation("e", "https://e.example/four", "contradiction", stance="refutation")
        obs = {x["id"]: x for x in [a,b,c,d,e]}
        first = claim("one", ["a","b"])
        result = _provenance_score_details([first], "watch_priority", observations=obs)
        self.assertEqual(result["contributing_root_count"], 2)
        self.assertEqual(result, _provenance_score_details([claim("one",["b","a"])], "watch_priority", observations=obs))
        repeated = _provenance_score_details([claim("two",["c"]), claim("three",["d","e"]), claim("four",["a"])], "watch_priority", observations=obs)
        single = _provenance_score_details([claim("two",["c"])], "watch_priority", observations=obs)
        self.assertEqual(repeated["score"], single["score"])
        self.assertEqual(repeated["contributing_root_count"], 1)

    def test_official_doj_parser_filters_untrusted_and_undated_entries(self):
        source = {"id":"doj_releases","name":"DOJ","source_class":"primary_official","ownership_root":"doj"}
        row = {"title":"Human trafficking case update", "date":str(int(NOW.timestamp())),
               "url":"https://www.justice.gov/pr/example","body":"<p>Public update</p>"}
        data = json.dumps({"results":[row,{**row,"url":"https://example.org/pr/example"},{**row,"date":None}]}).encode()
        items = parse_doj_releases(source,data)
        self.assertEqual(len(items),1)
        self.assertFalse(items[0]["published_inferred"])
        self.assertEqual(items[0]["ownership_root"],"doj")

    def test_undated_feed_does_not_become_healthy(self):
        source = {"id":"a","name":"a","url":"https://example.org/feed","source_class":"expert"}
        state = _health(source,[{"published":NOW.isoformat(),"published_inferred":True}],None,{},NOW)
        self.assertEqual(state["status"],"undated")
        self.assertFalse(state["useful"])
        self.assertIsNone(state["newest_item"])

    def test_rate_limit_defer_preserves_failure_history(self):
        source = {"id":"a","name":"a","url":"https://example.org/feed","source_class":"expert"}
        state = _health(source, [], "HTTPError: HTTP Error 429: Too Many Requests", {}, NOW)
        with patch("scripts.yy_engine.ingest.fetch_source") as fetch:
            _, health = collect_sources({"sources":[source]},{"sources":[state]},NOW+dt.timedelta(minutes=30))
            fetch.assert_not_called()
        self.assertTrue(health[0]["poll_deferred"])
        self.assertEqual(health[0]["consecutive_failures"],1)
        self.assertEqual(health[0]["status"],"failed")
        _, disabled = collect_sources({"sources":[{**source,"enabled":False,"disabled_reason":"blocked"}]},{"sources":[state]},NOW)
        self.assertEqual(disabled[0]["consecutive_failures"],1)
        self.assertEqual(disabled[0]["status"],"disabled")

    def test_watchdog_dispatches_only_when_stale_and_idle(self):
        name = "autonomy-status.json"
        current = {"last_live_poll": NOW.isoformat()}
        self.assertEqual(decision(current,name,[],NOW,75,60)[0],"current")
        old = {"last_live_poll": (NOW-dt.timedelta(hours=5)).isoformat()}
        self.assertEqual(decision(old,name,[],NOW,75,60)[0],"dispatch")
        self.assertEqual(decision(old,name,[{"status":"in_progress"}],NOW,75,60)[0],"wait")
        self.assertEqual(decision(old,name,[{"status":"completed","created_at":NOW.isoformat()}],NOW,75,60)[0],"wait")
        self.assertEqual(decision({"poll_mode":"OFFLINE REANALYSIS","last_poll":NOW.isoformat()},name,[],NOW,75,60)[0],"dispatch")

    def test_offline_does_not_reset_live_poll(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/"config").mkdir()
            (root/"config/source-catalog.json").write_text('{"sources":[]}')
            with patch("scripts.yy_engine.pipeline.collect_sources",return_value=([],[])):
                before=run(root,now=NOW)
            after=run(root,offline=True,now=NOW+dt.timedelta(hours=3))
            self.assertEqual(after["last_live_poll"],before["last_live_poll"])
            self.assertNotEqual(after["last_poll"],before["last_poll"])

    def test_regional_no_new_urls_does_not_advance_new_record_time(self):
        row={"title":"Official court update","url":"https://www.justice.gov/pr/example","date":str(int(NOW.timestamp()))}
        payload=json.dumps({"results":[row]}).encode()
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"regional.json"
            refresh_us_releases(path,NOW,lambda *_args,**_kwargs:payload)
            first=load_json(path,{})
            refresh_us_releases(path,NOW+dt.timedelta(hours=2),lambda *_args,**_kwargs:payload)
            second=load_json(path,{})
            self.assertEqual(first["new_release_urls"],1)
            self.assertEqual(second["new_release_urls"],0)
            self.assertEqual(first["last_new_release_at"],second["last_new_release_at"])
            self.assertNotEqual(first["last_success"],second["last_success"])


if __name__ == "__main__":
    unittest.main()
