"""Adapt retained 3.1 snapshot exports to reviewed 4.0 shadow replay inputs.

Never run the live pipeline; never synthesize historic snapshots from today's
classification state. Each manifest entry references one actually retained
snapshot and explicit review annotations. Outputs contain counts only.
"""
import gzip
import json
from pathlib import Path

from .event_registry_v4 import digest
from .shadow_v4 import replay
from .util import parse_time


def _read(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as stream:
        return json.load(stream)


def adapt_snapshot(claims_doc, observations_doc, reviews, edges_doc=None, anomaly_doc=None):
    stamp = claims_doc["generated_at"]
    if parse_time(stamp) != parse_time(observations_doc["generated_at"]):
        raise ValueError("claims/observations must come from the same snapshot")
    for doc in (edges_doc, anomaly_doc):
        if doc is not None and parse_time(doc["generated_at"]) != parse_time(stamp):
            raise ValueError("mixed snapshot products")
    claims = {c["id"]: c for c in claims_doc["claims"]}
    observations = {o["id"]: o for o in observations_doc["observations"]}
    records = []
    required = ("scope", "reviewed_aggregate", "authority", "record_ref", "stage", "region", "event_date")
    for claim_id, review in sorted(reviews.get("claims", {}).items()):
        if claim_id not in claims:
            raise ValueError("reviewed claim not found in snapshot")
        claim = claims[claim_id]
        state = claim.get("state")
        if state not in {"CONFIRMED", "CREDIBLE REPORT", "REFUTED"}:
            continue
        metadata = {k: review[k] for k in required}
        ids = claim.get("contradictory_observation_ids" if state == "REFUTED" else "supporting_observation_ids", [])
        for oid in sorted(set(ids)):
            if oid not in observations:
                raise ValueError("reviewed evidence missing from archive")
            row = observations[oid]
            if (row.get("published_inferred") or row.get("discovery_only")
                    or row.get("stance") not in {"report", "refutation"}):
                continue
            stance = "refutation" if row.get("stance") == "refutation" else "support"
            if (state == "REFUTED") != (stance == "refutation"):
                continue
            evidence = {"canonical_url": row.get("url"), "content_digest": digest([row.get("title"), row.get("summary")]),
                        "stance": stance, "published_at": row.get("published"), "collected_at": row.get("first_seen"),
                        "provenance_root": row.get("provenance_root"), "discovery_only": False}
            records.append({**metadata, "claim_id": claim_id, "state": state, "evidence": evidence})
    anomaly_reviews = reviews.get("anomalies", {})
    anomalies = [{**a, "subject_kind": anomaly_reviews[a["id"]]["subject_kind"],
                  "reviewed_aggregate": anomaly_reviews[a["id"]].get("reviewed_aggregate") is True}
                 for a in (anomaly_doc or {}).get("anomalies", []) if a["id"] in anomaly_reviews]
    return {"as_of": stamp, "records": records, "edges": (edges_doc or {}).get("edges", []), "anomalies": anomalies,
            "reviewed_absent_lineages": reviews.get("reviewed_absent_lineages", [])}


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--database", type=Path, help="private SQLite file outside the repository")
    args = parser.parse_args()
    directory = args.manifest.resolve().parent
    batches = []
    for entry in _read(args.manifest)["snapshots"]:
        def load(key):
            return _read(directory / entry[key]) if key in entry else None
        batches.append(adapt_snapshot(load("claims"), load("observations"), load("reviews"),
                                      load("edges"), load("anomalies")))
    if args.database:
        from .storage_v4 import ReplayStore
        with ReplayStore(args.database) as store:
            for batch in batches:
                store.apply(batch)
            result = store.metrics()
    else:
        result = replay(batches)
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
