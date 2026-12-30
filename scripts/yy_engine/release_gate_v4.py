"""Private, independently labeled release evaluation. Never publishes or collects.

The input paths are outside the repository. Labels are separate from matcher
annotations. Report only counts. A synthetic test is not release evidence.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import tempfile
import time

from .replay_adapter_v4 import _read, adapt_snapshot
from .storage_v4 import ReplayStore
from .util import parse_time

# Minimum challenge coverage, not statistical proof of population accuracy.
MIN_SNAPSHOTS = 3
MIN_SAME = 30
MIN_DIFFERENT = 30


def evaluate(batches, expected, pairs, database):
    if not batches or len(expected) != len(batches):
        raise ValueError("expected results required for every snapshot")
    if len({parse_time(b["as_of"]) for b in batches}) != len(batches):
        raise ValueError("duplicate snapshot")
    checks = Counter()
    seen = set()
    start = time.monotonic()
    for batch, want in zip(batches, expected):
        # Deliberately close and reopen each snapshot to exercise actual restart.
        with ReplayStore(database) as store:
            report = store.apply(batch)
            if set(want) != {"changes", "raw_edges", "grouped_edges", "anomaly_lifecycle"}:
                raise ValueError("incomplete expected outputs")
            for key, value in want.items():
                checks["output_checks"] += 1
                if report[key] != value:
                    checks["output_mismatches"] += 1
            before = store.metrics()
        with ReplayStore(database) as store:
            if store.apply(batch) != report or store.metrics() != before:
                checks["restart_or_idempotence_failures"] += 1
        seen.update(row["claim_id"] for row in batch["records"])
    with ReplayStore(database) as store:
        aliases = dict(store.db.execute("SELECT claim_id,event_id FROM aliases"))
        all_pairs = set()
        for pair in pairs:
            left, right, same = pair["left"], pair["right"], pair["same_event"]
            if (left == right or left not in seen or right not in seen or
                    type(same) is not bool or frozenset((left,right)) in all_pairs):
                raise ValueError("invalid or repeated independent pair")
            all_pairs.add(frozenset((left,right)))
            checks["same_pairs" if same else "different_pairs"] += 1
            if left not in aliases or right not in aliases:
                checks["abstained_pairs"] += 1
            elif aliases[left] == aliases[right] and not same:
                checks["false_merges"] += 1
            elif aliases[left] != aliases[right] and same:
                checks["false_splits"] += 1
            else:
                checks["correct_pairs"] += 1
        checks["unaccepted_claims"] = len(seen - aliases.keys())
        counts = store.metrics()
        integrity = (store.db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                     and not store.db.execute("PRAGMA foreign_key_check").fetchall())
    coverage = (len(batches) >= MIN_SNAPSHOTS and checks["same_pairs"] >= MIN_SAME
                and checks["different_pairs"] >= MIN_DIFFERENT
                and any(x["raw_edges"] > 0 for x in expected)
                and any(x["anomaly_lifecycle"] for x in expected))
    correct = integrity and not any(checks[k] for k in (
        "false_merges", "false_splits", "abstained_pairs", "output_mismatches",
        "restart_or_idempotence_failures"))
    return {"snapshots": len(batches), "checks": dict(checks), "coverage_gate": coverage,
            "correctness_gate": correct, "database_integrity": integrity,
            "events": counts["events"], "revisions": counts["revisions"],
            "seconds": round(time.monotonic()-start, 3),
            "challenge_gate_passed": bool(coverage and correct)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("labels", type=Path)
    args = p.parse_args()
    repo = Path(__file__).resolve().parents[2]
    try:
        manifest, labels = args.manifest.resolve(), args.labels.resolve()
        if any(x.is_relative_to(repo) for x in (manifest, labels)):
            raise ValueError("private review data must not be stored in repository")
        batches = []
        for entry in _read(manifest)["snapshots"]:
            def load(key):
                if key not in entry:
                    return None
                path = (manifest.parent / entry[key]).resolve()
                if path.is_relative_to(repo):
                    raise ValueError("private inputs must not be stored in repository")
                return _read(path)
            batches.append(adapt_snapshot(load("claims"), load("observations"), load("reviews"),
                                          load("edges"), load("anomalies")))
        gold = _read(labels)
        if gold.get("independent_review") is not True:
            raise ValueError("independent reviews required")
        with tempfile.TemporaryDirectory(prefix="yy-release-") as directory:
            report = evaluate(batches, gold["expected"], gold["pairs"],
                              Path(directory) / "replay.sqlite")
        print(json.dumps(report, sort_keys=True))
        return 0 if report["challenge_gate_passed"] else 1
    except Exception as exc:
        # Never expose paths, row contents, URLs or reviewed identifiers in logs.
        print(json.dumps({"challenge_gate_passed": False, "failure_type": type(exc).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
