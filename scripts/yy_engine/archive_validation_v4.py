"""Read-only historical integrity replay of pinned production snapshots.

This scans all retained rows and compares evidence/assignment fingerprints.
It does not infer reviewed event identities, publish archive content, or run the
collector. Only aggregate counts are printed; raw files are temporary.
"""
import argparse
from collections import Counter, defaultdict
import gc
import gzip
import hashlib
import json
from pathlib import Path
import re
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from .analysis import normalize_root
from .event_registry_v4 import digest
from .shadow_v4 import deduplicate_edges
from .util import canonical_url, parse_time

REPO = "triadconstruct-boop/triadconstruct-boop.github.io"
FILES = ("claims.json.gz", "observations.json.gz", "historical-memory.json.gz",
         "audit-log.json.gz", "autonomy-status.json", "anomalies.json", "edges-live.json")
HEX = re.compile(r"^[0-9a-f]{40}$")


def _read(directory, name):
    path = directory / name
    opener = gzip.open if name.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as handle:
        return json.load(handle)


def verify_file(path, spec):
    if path.stat().st_size != spec["size"]:
        raise ValueError("archive byte count mismatch")
    sha = hashlib.sha1()
    sha.update(f"blob {spec['size']}\0".encode())
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            sha.update(chunk)
    if sha.hexdigest() != spec["sha"]:
        raise ValueError("git blob hash mismatch")


def fetch_snapshot(directory, entry):
    ref = entry["ref"]
    if not HEX.fullmatch(ref) or set(entry["files"]) != set(FILES):
        raise ValueError("invalid snapshot pin")
    def fetch(name):
        spec = entry["files"][name]
        if not HEX.fullmatch(spec["sha"]) or not 0 < spec["size"] <= 100 * 1024 * 1024:
            raise ValueError("invalid blob pin")
        url = f"https://raw.githubusercontent.com/{REPO}/{ref}/data/{name}"
        for attempt in range(3):
            try:
                request = urllib.request.Request(url, headers={"User-Agent":"Y-and-Y-archive-validator/4.0"})
                with urllib.request.urlopen(request, timeout=90) as response, (directory / name).open("wb") as dest:
                    remaining = spec["size"]
                    while chunk := response.read(1024 * 1024):
                        remaining -= len(chunk)
                        if remaining < 0:
                            raise ValueError("oversized blob")
                        dest.write(chunk)
                verify_file(directory / name, spec)
                return
            except (OSError, ValueError):
                if attempt == 2:
                    raise RuntimeError("pinned archive retrieval or hash verification failed") from None
                time.sleep(2 ** attempt)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch, FILES))


def inspect_snapshot(directory, prior=None):
    """Read every row, retaining only hashes and identity metadata between runs."""
    status = _read(directory, "autonomy-status.json")
    stamp = parse_time(status["last_poll"])
    if stamp.year == 1970 or prior and stamp <= prior["stamp"]:
        raise ValueError("invalid or non-increasing snapshot")
    errors = Counter()
    def aligned(doc):
        if parse_time(doc["generated_at"]) != stamp:
            errors["timestamp_mismatch"] += 1

    doc = _read(directory, "observations.json.gz")
    aligned(doc)
    observations = {}
    exact = set()
    comparable = 0
    for row in doc["observations"]:
        oid = row.get("id")
        if not oid or oid in observations:
            errors["duplicate_or_missing_observation_id"] += 1
            continue
        # Collection/last-seen changes alone are deliberately not evidence movement.
        content = digest([row.get("title"), row.get("summary"), row.get("published"),
                          row.get("stance"), bool(row.get("discovery_only"))])
        url = canonical_url(str(row.get("url") or ""))
        root = normalize_root(row.get("provenance_root"))
        observations[oid] = digest([url, root, content])
        if url:
            comparable += 1
            exact.add(digest([url, content]))
    obs_total = len(doc["observations"])
    repeated_url_content = comparable - len(exact)
    del doc, exact
    gc.collect()

    doc = _read(directory, "claims.json.gz")
    aligned(doc)
    claims, assignments, membership, states = {}, {}, {}, Counter()
    missing_obs = 0
    for row in doc["claims"]:
        cid = row.get("id")
        if not cid or cid in claims:
            errors["duplicate_or_missing_claim_id"] += 1
            continue
        ids = row.get("observation_ids", [])
        support = row.get("supporting_observation_ids", [])
        contradict = row.get("contradictory_observation_ids", [])
        if set(support) & set(contradict) or set(support) | set(contradict) != set(ids):
            errors["claim_stance_partition"] += 1
        for oid in ids:
            if oid not in observations:
                missing_obs += 1
            if oid in assignments:
                errors["duplicate_observation_assignment"] += 1
            assignments[oid] = cid
        if row.get("discovery_only") and row.get("state") in {"CONFIRMED","CREDIBLE REPORT"}:
            errors["discovery_in_hard_state"] += 1
        if row.get("state") == "REFUTED" and (row.get("threat_score") or row.get("watch_priority")):
            errors["refutation_affects_score"] += 1
        key = digest(sorted(ids))
        claims[cid] = key
        membership[key] = cid
        states[row.get("state")] += 1
    claim_total = len(doc["claims"])
    del doc
    gc.collect()
    if missing_obs:
        errors["dangling_observation_reference"] += missing_obs
    unassigned = len(observations.keys() - assignments.keys())
    if unassigned:
        errors["unassigned_observation"] += unassigned
    if status.get("observation_count") != obs_total or status.get("claim_count") != claim_total:
        errors["status_count_mismatch"] += 1
    if dict(states) != {k:v for k,v in status.get("claim_status_counts", {}).items() if v}:
        errors["state_count_mismatch"] += 1

    doc = _read(directory, "audit-log.json.gz")
    aligned(doc)
    audit_ids = {row.get("claim_id") for row in doc["records"]}
    audit_total = len(doc["records"])
    if audit_ids != claims.keys() or audit_total != len(audit_ids):
        errors["audit_claim_mismatch"] += 1
    del doc, audit_ids
    gc.collect()
    doc = _read(directory, "historical-memory.json.gz")
    aligned(doc)
    memory_ids = {row.get("id") for row in doc["claims"]}
    memory_total = len(doc["claims"])
    if not claims.keys() <= memory_ids or len(memory_ids) != memory_total:
        errors["memory_claim_mismatch"] += 1
    del doc, memory_ids
    gc.collect()

    doc = _read(directory, "anomalies.json")
    aligned(doc)
    anomalies = {}
    for row in doc["anomalies"]:
        subject = digest(row.get("subject"))
        if subject in anomalies or not row.get("subject"):
            errors["duplicate_or_missing_anomaly_subject"] += 1
        # Membership identity uses observation sets, not volatile claim IDs.
        ids = row.get("claim_ids", [])
        if any(cid not in claims for cid in ids):
            errors["dangling_anomaly_claim"] += 1
        anomalies[subject] = (row.get("id"), digest([sorted(row.get("domains", [])),
            sorted(claims[cid] for cid in ids if cid in claims)]))
    if status.get("anomaly_count") != len(doc["anomalies"]):
        errors["anomaly_count_mismatch"] += 1

    doc = _read(directory, "edges-live.json")
    aligned(doc)
    edges = doc["edges"]
    nodes = {row.get("id") for row in doc["nodes"]}
    if None in nodes or len(nodes) != len(doc["nodes"]):
        errors["duplicate_or_missing_graph_node"] += 1
    if len({row.get("id") for row in edges}) != len(edges) or any(not row.get("id") for row in edges):
        errors["duplicate_or_missing_graph_edge"] += 1
    if any(row.get("source") not in nodes or row.get("target") not in nodes for row in edges):
        errors["dangling_graph_edge"] += 1
    groups = deduplicate_edges(edges)
    report = dict(as_of=stamp.isoformat(), observations=obs_total, claims=claim_total,
                  audit_records=audit_total, memory_records=memory_total, anomalies=len(anomalies),
                  edges=len(edges), structural_edge_groups=len(groups),
                  rules_version=status.get("rules_version"), repeated_url_content_records=repeated_url_content, errors=dict(errors))
    if prior:
        common = observations.keys() & prior["observations"].keys()
        shared_membership = membership.keys() & prior["membership"].keys()
        shared_subjects = anomalies.keys() & prior["anomalies"].keys()
        old_to_new, new_to_old = defaultdict(set), defaultdict(set)
        for oid in assignments.keys() & prior["assignments"].keys():
            old, new = prior["assignments"][oid], assignments[oid]
            old_to_new[old].add(new)
            new_to_old[new].add(old)
        report["delta"] = {
            "observation_ids_added": len(observations.keys() - prior["observations"].keys()),
            "observation_ids_missing": len(prior["observations"].keys() - observations.keys()),
            "retained_evidence_fingerprints_changed": sum(observations[k] != prior["observations"][k] for k in common),
            "same_member_set_claim_id_changed": sum(membership[k] != prior["membership"][k] for k in shared_membership),
            "legacy_partitions_split": sum(len(v)>1 for v in old_to_new.values()),
            "legacy_partitions_merged": sum(len(v)>1 for v in new_to_old.values()),
            "anomaly_subjects_added": len(anomalies.keys() - prior["anomalies"].keys()),
            "anomaly_subjects_not_observed": len(prior["anomalies"].keys() - anomalies.keys()),
            "shared_anomaly_id_changed": sum(anomalies[k][0] != prior["anomalies"][k][0] for k in shared_subjects),
            "shared_anomaly_membership_or_domains_changed": sum(anomalies[k][1] != prior["anomalies"][k][1] for k in shared_subjects),
        }
    return report, dict(stamp=stamp, observations=observations, membership=membership,
                        assignments=assignments, anomalies=anomalies)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    pins = json.loads(args.manifest.read_text())
    if pins["repository"] != REPO:
        raise SystemExit("unexpected pinned repository")
    prior = None
    failed = 0
    scanned = 0
    for entry in pins["snapshots"]:
        ref = entry["ref"]
        if not HEX.fullmatch(ref):
            raise SystemExit("invalid commit pin")
        try:
            with tempfile.TemporaryDirectory(prefix="yy-archive-") as tmp:
                root = Path(tmp)
                fetch_snapshot(root, entry)
                report, prior = inspect_snapshot(root, prior)
            report["ref"] = ref
            failed += bool(report["errors"])
            scanned += 1
            print("ARCHIVE_REPLAY " + json.dumps(report, sort_keys=True), flush=True)
        except Exception as exc:
            # Public CI log never exposes row contents, URLs, or exception payloads.
            failed += 1
            prior = None  # do not compare across an inaccessible interval
            print("ARCHIVE_REPLAY " + json.dumps({"ref":ref,"failure_type":type(exc).__name__}),
                  flush=True)
    print("ARCHIVE_SUMMARY " + json.dumps({"requested":len(pins["snapshots"]),
        "scanned":scanned,"failed":failed,"release_gate":"reviewed semantic replay still required"}), flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
