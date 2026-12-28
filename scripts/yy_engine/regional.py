"""National public releases for the regional case inbox on static GitHub Pages."""
from __future__ import annotations

import datetime as dt
import http.client
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlencode

from .ingest import _fetch_bytes, parse_feed
from .util import canonical_url, clean, hostname, iso_z, load_json, parse_time, utcnow, write_json

API = "https://www.justice.gov/api/v1/press_releases.json?" + urlencode({
    "fields": "title,url,date,body,teaser", "sort": "date", "direction": "DESC", "pagesize": 50,
})
RSS = "https://www.justice.gov/feeds/justice-news.xml?type%5Bpress_release%5D=press_release"
SOURCE = {"id": "regional_us_doj", "name": "U.S. Department of Justice", "source_class": "primary"}
DOCKET = re.compile(r"\b(?:\d{1,2}:)?\d{2,4}[- ](?:cr|crim)[- ]?\d{1,7}(?:-[a-z]{2,5})?\b", re.I)


def _release(title, url, summary, published, now):
    url = canonical_url(str(url or ""))
    if not url.startswith("https://") or hostname(url) != "justice.gov":
        return None
    url = url.replace("https://justice.gov/", "https://www.justice.gov/", 1)
    if str(published).isdigit():
        published = int(published)
    stamp = parse_time(published)
    title = clean(title, 500)
    if not title or stamp.year < 1990 or stamp.date() > now.date():
        return None
    text = clean(summary)
    docket_text = re.sub(r"[\u2010-\u2015]", "-", text)
    return {"title": title, "url": url, "published": iso_z(stamp),
            "summary": text[:2000], "case_refs": sorted(set(DOCKET.findall(docket_text))),
            "source": SOURCE["name"]}


def refresh_us_releases(path: Path, now: dt.datetime, fetch=_fetch_bytes) -> None:
    """Keep the last usable collection through errors and retain a rolling 30-day inbox."""
    previous = load_json(path, {})
    problems = []
    for channel, url in (("National press-release API", API), ("Justice news RSS", RSS)):
        try:
            payload = fetch(url, retries=0)
            if url == API:
                source_rows = json.loads(payload)["results"]
                if not isinstance(source_rows, list):
                    raise ValueError("expected a list of national releases")
                rows = [_release(r.get("title"), r.get("url"), r.get("body") or r.get("teaser"),
                                 r.get("date"), now) for r in source_rows if isinstance(r, dict)]
            else:
                rows = [_release(r["title"], r["url"], r["summary"], r["published"], now)
                        for r in parse_feed(SOURCE, payload) if not r["published_inferred"]]
            fresh = [r for r in rows if r]
            if not fresh:
                raise ValueError("no dated official releases")
        except (OSError, ValueError, TypeError, KeyError, ET.ParseError, http.client.HTTPException) as exc:
            problems.append(f"{channel}: {exc.__class__.__name__} {str(exc)[:120]}")
            continue
        cutoff = now - dt.timedelta(days=30)
        records = {r["url"]: r for r in previous.get("events", []) if parse_time(r.get("published")) >= cutoff}
        retained_before = set(records)
        records.update((r["url"], r) for r in fresh if parse_time(r["published"]) >= cutoff)
        new_urls = len(set(records) - retained_before)
        newest = max(parse_time(r["published"]) for r in fresh)
        state = "stale" if now - newest > dt.timedelta(days=7) else "ok"
        write_json(path, {"status": state, "last_attempt": iso_z(now), "last_success": iso_z(now),
                          "latest_release": iso_z(newest), "channel": channel, "errors": problems,
                          "new_release_urls": new_urls,
                          "last_new_release_at": iso_z(now) if new_urls else previous.get("last_new_release_at"),
                          "overdue_after_minutes": 120,
                          "events": sorted(records.values(), key=lambda r: (r["published"], r["url"]), reverse=True)})
        return
    write_json(path, {**previous, "status": "unavailable", "last_attempt": iso_z(now),
                      "last_success": previous.get("last_success"), "errors": problems,
                       "new_release_urls": 0, "overdue_after_minutes": 120,
                      "events": previous.get("events", [])})


if __name__ == "__main__":
    target = Path(__file__).resolve().parents[2] / "data" / "regional-us-releases.json"
    refresh_us_releases(target, utcnow())
