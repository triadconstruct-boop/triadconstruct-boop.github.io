"""Read-only shadow comparison on recently committed 3.1 production exports.

Uses V4 evidence revision registration for document editions, not unreviewed
event matches. Never writes a production file, runs a collector, or publishes
records. An independent reviewed semantic challenge remains a separate gate.
"""
import argparse
from collections import Counter
import gc
import json
import os
from pathlib import Path
import tempfile
import time
import urllib.request

from .archive_validation_v4 import REPO, FILES, HEX, fetch_snapshot, inspect_snapshot, _read
from .event_registry_v4 import canonical_evidence_url, digest, register_owned
from .util import parse_time


def api_json(path):
    # The token is read-only and never sent to the public raw-download host.
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "Y-and-Y-shadow/4.0"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    request = urllib.request.Request("https://api.github.com/repos/" + REPO + "/" + path,
                                     headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def latest_pins(count):
    commits = api_json(f"commits?sha=main&path=data%2Fautonomy-status.json&per_page={count}")
    refs = [row["sha"] for row in reversed(commits)]
    if len(refs) != count or len(set(refs)) != count or not all(HEX.fullmatch(ref) for ref in refs):
        raise ValueError("incomplete chronological production snapshot pins")
    result = []
    for ref in refs:
        entries = api_json(f"contents/data?ref={ref}")
        files = {row["name"]: {"sha": row["sha"], "size": row["size"]}
                 for row in entries if row["name"] in FILES and row["type"] == "file"}
        if set(files) != set(FILES):
            raise ValueError("missing production snapshot products")
        result.append({"ref": ref, "files": files})
    return result


def replay_documents(rows, stamp, registry):
    """V4 revision semantics applied to exact URL + publication-time editions.

    Only structured report/refutation observations are admitted, and nothing
    here is classified as a verified event or independent event corroboration.
    Publication-time edition keys avoid merging rotating bulletin pages.
    """
    counts = Counter()
    for row in rows:
        if (row.get("discovery_only") or row.get("published_inferred")
                or row.get("stance") not in {"report", "refutation"}):
            counts["excluded_scope"] += 1
            continue
        try:
            published, collected = parse_time(row.get("published")), parse_time(row.get("first_seen"))
            if published.year == 1970 or collected.year == 1970 or collected > stamp:
                raise ValueError("incomplete timing")
            url = canonical_evidence_url(row["url"])
            key = digest(["document-edition", url, published.isoformat()])
            evidence = {"canonical_url": url, "content_digest": digest([row.get("title"), row.get("summary")]),
                        "stance": "support" if row["stance"] == "report" else "refutation",
                        "published_at": published.isoformat(), "collected_at": collected.isoformat(),
                        "provenance_root": row.get("provenance_root"), "discovery_only": False}
            change = register_owned(registry, key, evidence)
        except (ValueError, KeyError, TypeError, AttributeError):
            counts["excluded_invalid"] += 1
            continue
        counts[change] += 1
    return dict(sorted(counts.items()))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--count", type=int, default=3, choices=range(2, 7))
    p.add_argument("--manifest", type=Path, help="optional already pinned snapshot manifest")
    args = p.parse_args()
    start = time.monotonic()
    prior = None
    registry = {}
    scanned, failures = 0, 0
    try:
        if args.manifest:
            manifest = json.loads(args.manifest.read_text())
            if manifest["repository"] != REPO:
                raise ValueError("unexpected pinned repository")
            pins = manifest["snapshots"][-args.count:]
        else:
            pins = latest_pins(args.count)
        if len(pins) != args.count:
            raise ValueError("incomplete snapshot window")
        for pin in pins:
            with tempfile.TemporaryDirectory(prefix="yy-shadow-") as tmp:
                root = Path(tmp)
                fetch_snapshot(root, pin)
                report, prior = inspect_snapshot(root, prior)
                if report["errors"]:
                    raise ValueError("structural production integrity failed")
                observations = _read(root, "observations.json.gz")["observations"]
                counts = replay_documents(observations, prior["stamp"], registry)
                if sum(counts.values()) != len(observations):
                    raise ValueError("shadow observation accounting mismatch")
                del observations
            gc.collect()
            scanned += 1
            result = {"ref": pin["ref"], "as_of": report["as_of"],
                      "production_rules": report["rules_version"], "observations": report["observations"],
                      "legacy_claims": report["claims"], "legacy_anomalies": report["anomalies"],
                      "raw_edges": report["edges"], "structural_edge_groups": report["structural_edge_groups"],
                      "document_changes": counts, "document_editions": len(registry),
                      "document_revisions": sum(len(v["revisions"]) for v in registry.values()),
                      "legacy_delta": report.get("delta", {})}
            print("SHADOW_REPLAY " + json.dumps(result, sort_keys=True), flush=True)
    except Exception as exc:
        failures += 1
        print("SHADOW_FAILURE " + json.dumps({"failure_type": type(exc).__name__}), flush=True)
    print("SHADOW_SUMMARY " + json.dumps({"scanned": scanned, "requested": args.count,
          "failures": failures, "seconds": round(time.monotonic() - start, 2),
          "semantic_release_gate": "not evaluated", "writes": "none"}), flush=True)
    return 1 if failures or scanned != args.count else 0


if __name__ == "__main__":
    raise SystemExit(main())
