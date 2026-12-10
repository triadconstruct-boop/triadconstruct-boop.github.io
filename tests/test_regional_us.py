import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.yy_engine.regional import API, refresh_us_releases
from scripts.yy_engine.util import load_json
from scripts.yy_engine.pipeline import run


class RegionalIntakeTests(unittest.TestCase):
    now = dt.datetime(2026, 12, 9, 20, tzinfo=dt.timezone.utc)

    def test_existing_live_entry_point_polls_and_offline_reanalysis_retains_the_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "config").mkdir()
            (root / "config/source-catalog.json").write_text('{"sources":[]}')
            target = root / "data/regional-us-releases.json"
            with patch("scripts.yy_engine.pipeline.collect_sources", return_value=([], [])), \
                 patch("scripts.yy_engine.pipeline.refresh_us_releases") as poll:
                run(root, now=self.now)
                poll.assert_called_once_with(target, self.now)
                target.write_text('{"status":"ok","events":[]}')
                run(root, offline=True, now=self.now + dt.timedelta(days=1))
                self.assertEqual(poll.call_count, 1)
                self.assertEqual(target.read_text(), '{"status":"ok","events":[]}')

    def test_national_poll_keeps_inland_records_and_previous_data_through_failure(self):
        item = {"title": "Iowa court update", "url": "https://www.justice.gov/usao-ndia/pr/example",
                "date": str(int(self.now.timestamp())), "body": "<p>Ohio proceeding 1:24-CR-00029.</p>"}
        payload = json.dumps({"results": [item, item, {**item, "url": "https://example.org/story"}]}).encode()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "national.json"
            refresh_us_releases(path, self.now, lambda _, **kw: payload)
            first = load_json(path, {})
            self.assertEqual(first["status"], "ok")
            self.assertEqual(len(first["events"]), 1)
            self.assertEqual(first["events"][0]["case_refs"], ["1:24-CR-00029"])
            refresh_us_releases(path, self.now + dt.timedelta(days=1), lambda _, **kw: b"upstream HTML")
            failed = load_json(path, {})
            self.assertEqual(failed["events"], first["events"])
            self.assertEqual(failed["last_success"], first["last_success"])
            self.assertEqual(failed["status"], "unavailable")

    def test_rss_fallback_reports_stale_publication_dates_and_ignores_inferred_dates(self):
        data = b"""<rss><channel><item><title>Inland follow-up</title>
          <link>https://www.justice.gov/usao-ne/pr/example</link>
          <pubDate>Mon, 23 Nov 2026 12:00:00 GMT</pubDate><description>Case record</description></item>
          <item><title>Undated</title><link>https://www.justice.gov/undated</link></item></channel></rss>"""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "national.json"
            refresh_us_releases(path, self.now, lambda url, **kw: b"{}" if url == API else data)
            result = load_json(path, {})
            self.assertEqual(result["status"], "stale")
            self.assertEqual(result["channel"], "Justice news RSS")
            self.assertEqual(len(result["events"]), 1)
            self.assertEqual(len(result["errors"]), 1)
