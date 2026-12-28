"""Deterministic offline alpha. No network, publication, scoring or live writes.

Inputs are explicitly reviewed aggregate public-interest records. This layer
does not infer eligibility from personal names, proximity, or shared actors.
"""
from collections import Counter, defaultdict
from datetime import date
import json

from .analysis import normalize_root
from .event_registry_v4 import digest, register, normalize_evidence
from .util import parse_time, canonical_url

SCOPES = {"public_policy", "public_infrastructure", "public_health", "economic_indicator",
          "environmental_event", "institutional_statement"}
STATES = {"CONFIRMED", "CREDIBLE REPORT", "REFUTED"}
SYMMETRIC = {"CROSS_DOMAIN_OVERLAP"}


def _label(value):
    return " ".join(str(value or "").casefold().split())


def event_key(record):
    """Exact authority/record reference + stage + event date; no fuzzy merges."""
    if record.get("scope") not in SCOPES or record.get("reviewed_aggregate") is not True:
        raise ValueError("aggregate review required")
    if record.get("state") not in STATES:
        raise ValueError("not eligible for reviewed shadow registry")
    fields = [_label(record.get(k)) for k in ("authority", "record_ref", "stage", "region")]
    if not all(fields):
        raise ValueError("insufficient identity anchors")
    day = date.fromisoformat(record["event_date"]).isoformat()
    return digest([record["scope"], *fields, day])


def anomaly_lineage(subject_kind, subject_key, domains, event_ids, roots):
    """Stable subject-level pattern ID, revision separate from membership.
    Recurrent episodes keep the same lineage, not a claim of continuous activity.
    """
    if subject_kind not in {"ACTOR", "REGION", "DOMAIN"} or not _label(subject_key):
        raise ValueError("typed subject needed")
    identity = "anomaly4-" + digest([subject_kind, _label(subject_key)])
    fields = [sorted(set(domains)), sorted(set(event_ids)),
              sorted({normalize_root(r) for r in roots} - {""})]
    return {"id": identity, "revision_id": "revision-" + digest([identity, fields]),
            "domains": fields[0], "event_ids": fields[1], "roots": fields[2]}


def deduplicate_edges(edges, aliases=None):
    """Group only equivalent endpoints/type/layer/stance/validity.
    Opposite directed edges and conflicting evidence remain distinct.
    """
    aliases = aliases or {}
    groups = {}
    for row in edges:
        source, target, relation, layer = (row[k] for k in ("source", "target", "relationship", "layer"))
        source, target = aliases.get(source, source), aliases.get(target, target)
        if relation in SYMMETRIC:
            source, target = sorted((source, target))
        if source == target:
            # Internal links retain raw IDs for audit, not a graph self-loop.
            relation = "INTERNAL:" + relation
        stance = row.get("stance") or row.get("evidence_state") or ""
        key = [source, target, relation, layer, stance,
               row.get("valid_from"), row.get("valid_to")]
        edge_id = "edge4-" + digest(key)
        group = groups.setdefault(edge_id, {"id": edge_id, "key": key, "raw_edge_ids": set(),
                                           "evidence": {}, "max_confidence": 0})
        group["raw_edge_ids"].add(row["id"])
        group["max_confidence"] = max(group["max_confidence"], int(row.get("confidence") or 0))
        for evidence in row.get("evidence", []):
            # Preserve distinct raw records with provenance and stance; de-duplicate
            # only equivalent canonical URLs and otherwise identical metadata.
            item = dict(evidence)
            if item.get("url"):
                item["url"] = canonical_url(item["url"])
            if "provenance_root" in item:
                item["provenance_root"] = normalize_root(item["provenance_root"])
            group["evidence"][digest(item)] = item
    return [{**g, "raw_edge_ids": sorted(g["raw_edge_ids"]),
             "evidence": [g["evidence"][k] for k in sorted(g["evidence"])]}
            for _, g in sorted(groups.items())]


def empty_state():
    return {"registry": {}, "claim_aliases": {}, "patterns": {}, "url_owners": {}, "prior": None}


def replay_batch(batch, state):
    """Advance an isolated in-memory state; callers persist atomically."""
    registry = state["registry"]
    claim_aliases = state["claim_aliases"]
    patterns = state["patterns"]
    url_owners = state["url_owners"]
    prior = parse_time(state["prior"]) if state["prior"] else None
    stamp = parse_time(batch["as_of"])
    if stamp.year == 1970 or (prior is not None and stamp <= prior):
        raise ValueError("replay timestamps must be valid and strictly increasing")
    counts, accepted = Counter(), set()
    # Preflight conflicting candidate anchors within a batch. Do not let
    # lexical ordering decide which of two incompatible events wins.
    batch_urls, batch_claims = defaultdict(set), defaultdict(set)
    for row in batch["records"]:
        try:
            key = event_key(row)
            evidence = normalize_evidence(row["evidence"])
            batch_urls[evidence["canonical_url"]].add(key)
            batch_claims[row["claim_id"]].add(key)
        except (KeyError, ValueError, TypeError):
            continue
    for row in sorted(batch["records"], key=lambda r: (str(r.get("claim_id", "")), digest(r))):
        try:
            key = event_key(row)
            evidence = normalize_evidence(row["evidence"])
            if (parse_time(evidence["collected_at"]) > stamp or
                date.fromisoformat(row["event_date"]) > stamp.date() or
                evidence["discovery_only"] or evidence["stance"] == "uncertain" or
                (row["state"] == "REFUTED") != (evidence["stance"] == "refutation")):
                raise ValueError("outside reviewed replay scope")
            claim_id = row["claim_id"]
            eid = "event-" + digest(key)
            # The same legacy claim cannot silently move between event IDs.
            if not claim_id or (claim_id in claim_aliases and claim_aliases[claim_id] != eid):
                raise ValueError("conflicting legacy identity")
            # A shared article cannot independently anchor incompatible events.
            url = evidence["canonical_url"]
            if (len(batch_urls[url]) > 1 or len(batch_claims[claim_id]) > 1
                    or url in url_owners and url_owners[url] != eid):
                raise ValueError("shared URL or claim with incompatible event keys")
            registry, change = register(registry, key, evidence)
            state["registry"] = registry
        except (KeyError, ValueError, TypeError):
            counts["REVIEW_REQUIRED"] += 1
            continue
        accepted.add(claim_id)
        claim_aliases[claim_id] = eid
        url_owners[url] = eid
        counts[change] += 1
    current_aliases = {k: claim_aliases[k] for k in accepted}
    # Only edges between reviewed current claims, or explicitly typed aggregate
    # endpoints supplied by a reviewed fixture, are admitted.
    eligible_edges = [e for e in batch.get("edges", [])
                      if e.get("source") in accepted and e.get("target") in accepted]
    groups = deduplicate_edges(eligible_edges, current_aliases)
    anomaly_changes = Counter()
    observed_lineages = {}
    # Existing anomaly subjects are not trusted automatically: require a
    # reviewed typed public subject and at least two distinct accepted events.
    for a in batch.get("anomalies", []):
        ids = {current_aliases[c] for c in a.get("claim_ids", []) if c in accepted}
        if a.get("reviewed_aggregate") is not True or len(ids) < 2:
            anomaly_changes["REVIEW_REQUIRED"] += 1
            continue
        roots = {r["evidence"]["provenance_root"] for eid in ids for r in registry[eid]["revisions"]
                 if r["evidence"]["stance"] == "support" and not r["evidence"]["discovery_only"]}
        try:
            lineage = anomaly_lineage(a["subject_kind"], a["subject"], a["domains"], ids, roots)
        except (KeyError, ValueError, TypeError):
            anomaly_changes["REVIEW_REQUIRED"] += 1
            continue
        if lineage["id"] in observed_lineages:
            if observed_lineages[lineage["id"]] != lineage["revision_id"]:
                raise ValueError("conflicting revisions for one anomaly lineage in a snapshot")
            continue
        old = patterns.get(lineage["id"])
        anomaly_changes["NEW" if old is None else "REPEATED" if old == lineage["revision_id"] else "UPDATED"] += 1
        patterns[lineage["id"]] = lineage["revision_id"]
        observed_lineages[lineage["id"]] = lineage["revision_id"]
    report = {"as_of": batch["as_of"], "changes": dict(sorted(counts.items())),
                    "legacy_claims": len(accepted), "persistent_events": len(registry),
                    "evidence_revisions": sum(len(x["revisions"]) for x in registry.values()),
                    "raw_edges": len(eligible_edges), "grouped_edges": len(groups),
                    "anomalies": dict(sorted(anomaly_changes.items()))}
    state["prior"] = stamp.isoformat()
    return report, observed_lineages


def replay(batches):
    """Replay chronological batches; return aggregate metrics only."""
    state = empty_state()
    reports = [replay_batch(batch, state)[0] for batch in batches]
    return {"engine": "4.0-alpha-shadow", "publication": "private metrics only",
            "batches": reports}


def main():
    import argparse
    from pathlib import Path
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path, help="reviewed replay JSON (batches)")
    args = p.parse_args()
    with args.input.open(encoding="utf-8") as handle:
        batches = json.load(handle)["batches"]
    print(json.dumps(replay(batches), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
