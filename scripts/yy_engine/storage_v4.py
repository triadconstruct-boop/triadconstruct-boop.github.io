"""SQLite-backed offline evidence ledger and anomaly lifecycle.

Only explicitly reviewed aggregate data belongs here. Store the database outside
the repository. No network, live collection, publication, or production writes.
"""
import json
import os
import sqlite3
from collections import Counter
from pathlib import Path

from .event_registry_v4 import digest
from .shadow_v4 import empty_state, replay_batch
from .util import parse_time

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots (
    as_of TEXT PRIMARY KEY, input_digest TEXT NOT NULL, report TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY, event_key TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS revisions (
    event_id TEXT NOT NULL REFERENCES events(id), evidence_id TEXT NOT NULL,
    ordinal INTEGER NOT NULL, change TEXT NOT NULL, evidence TEXT NOT NULL,
    recorded_at TEXT NOT NULL REFERENCES snapshots(as_of),
    PRIMARY KEY(event_id, evidence_id), UNIQUE(event_id, ordinal)
);
CREATE TABLE IF NOT EXISTS aliases (
    claim_id TEXT PRIMARY KEY, event_id TEXT NOT NULL REFERENCES events(id)
);
CREATE TABLE IF NOT EXISTS url_owners (
    url TEXT PRIMARY KEY, event_id TEXT NOT NULL REFERENCES events(id)
);
CREATE TABLE IF NOT EXISTS anomaly_lineages (
    id TEXT PRIMARY KEY, revision_id TEXT NOT NULL, status TEXT NOT NULL,
    episode INTEGER NOT NULL, first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,
    episode_started TEXT NOT NULL, last_reviewed_presence TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS anomaly_history (
    lineage_id TEXT NOT NULL REFERENCES anomaly_lineages(id),
    as_of TEXT NOT NULL REFERENCES snapshots(as_of), transition TEXT NOT NULL,
    revision_id TEXT NOT NULL, episode INTEGER NOT NULL, status TEXT NOT NULL,
    PRIMARY KEY(lineage_id, as_of)
);
"""
VERSION = 1


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


class ReplayStore:
    """Transactional, resumable replay with immutable snapshot receipts."""

    def __init__(self, path):
        path = Path(path).resolve()
        if path.is_relative_to(Path(__file__).resolve().parents[2]):
            raise ValueError("private database must be outside the repository")
        if not path.exists():
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.close(fd)
        if not path.is_file() or path.stat().st_mode & 0o077:
            raise ValueError("private database must have owner-only permissions")
        self.db = sqlite3.connect(path, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, VERSION):
            self.db.close()
            raise ValueError("unsupported replay schema version")
        self.db.executescript(SCHEMA)
        self.db.execute(f"PRAGMA user_version={VERSION}")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.db.close()

    def _load(self):
        state = empty_state()
        row = self.db.execute("SELECT MAX(as_of) FROM snapshots").fetchone()
        state["prior"] = row[0]
        registry = state["registry"]
        for row in self.db.execute("SELECT * FROM events"):
            registry[row["id"]] = {"event_id": row["id"], "event_key": row["event_key"], "revisions": []}
        for row in self.db.execute("SELECT * FROM revisions ORDER BY event_id, ordinal"):
            registry[row["event_id"]]["revisions"].append({
                "evidence_id": row["evidence_id"], "change": row["change"],
                "evidence": json.loads(row["evidence"])})
        state["claim_aliases"] = dict(self.db.execute("SELECT claim_id,event_id FROM aliases"))
        state["url_owners"] = dict(self.db.execute("SELECT url,event_id FROM url_owners"))
        state["patterns"] = dict(self.db.execute("SELECT id,revision_id FROM anomaly_lineages"))
        return state

    def _lifecycle(self, observed, reviewed_absent, stamp):
        old = {r["id"]: dict(r) for r in self.db.execute("SELECT * FROM anomaly_lineages")}
        if reviewed_absent & set(observed) or reviewed_absent - set(old):
            raise ValueError("invalid or contradictory absence review")
        counts = Counter()
        for key in sorted(set(old) | set(observed)):
            row = old.get(key)
            revision = observed.get(key)
            if revision:
                if row is None:
                    row = dict(id=key, revision_id=revision, status="ACTIVE", episode=1,
                               first_seen=stamp, last_seen=stamp, episode_started=stamp,
                               last_reviewed_presence="PRESENT")
                    transition = "EMERGED"
                else:
                    if row["last_reviewed_presence"] == "ABSENT":
                        row["episode"] += 1
                        row["episode_started"] = stamp
                        transition = "REAPPEARED"
                    elif row["status"] == "UNKNOWN":
                        transition = "RESUMED_AFTER_GAP"
                    else:
                        transition = "UPDATED" if row["revision_id"] != revision else "PERSISTENT"
                    row.update(revision_id=revision, status="ACTIVE", last_seen=stamp,
                               last_reviewed_presence="PRESENT")
            elif key in reviewed_absent:
                transition = "NOT_OBSERVED" if row["status"] != "NOT_OBSERVED" else "STILL_NOT_OBSERVED"
                row.update(status="NOT_OBSERVED", last_reviewed_presence="ABSENT")
            else:
                transition = "COVERAGE_UNKNOWN" if row["status"] != "UNKNOWN" else "STILL_UNKNOWN"
                row["status"] = "UNKNOWN"
            counts[transition] += 1
            self.db.execute("""INSERT INTO anomaly_lineages VALUES
                (:id,:revision_id,:status,:episode,:first_seen,:last_seen,:episode_started,:last_reviewed_presence)
                ON CONFLICT(id) DO UPDATE SET revision_id=excluded.revision_id,
                status=excluded.status, episode=excluded.episode, last_seen=excluded.last_seen,
                episode_started=excluded.episode_started,last_reviewed_presence=excluded.last_reviewed_presence""", row)
            self.db.execute("INSERT INTO anomaly_history VALUES (?,?,?,?,?,?)",
                            (key, stamp, transition, row["revision_id"], row["episode"], row["status"]))
        return dict(sorted(counts.items()))

    def apply(self, batch):
        """Idempotent same-snapshot replay; changed input at same time fails closed."""
        stamp = parse_time(batch["as_of"])
        if stamp.year == 1970:
            raise ValueError("invalid snapshot timestamp")
        stamp = stamp.isoformat(timespec="microseconds")
        normalized = {**batch, "as_of": stamp}
        # Preserve ordering independence of evidence and graph records.
        for key in ("records", "edges", "anomalies", "reviewed_absent_lineages"):
            if key in normalized:
                normalized[key] = sorted(normalized[key], key=digest)
        fingerprint = digest(normalized)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            previous = self.db.execute("SELECT * FROM snapshots WHERE as_of=?", (stamp,)).fetchone()
            if previous:
                if previous["input_digest"] != fingerprint:
                    raise ValueError("snapshot timestamp already recorded with different inputs")
                report = json.loads(previous["report"])
                self.db.commit()
                return report
            state = self._load()
            old_counts = {eid: len(e["revisions"]) for eid, e in state["registry"].items()}
            known_claims, known_urls = set(state["claim_aliases"]), set(state["url_owners"])
            report, observed = replay_batch(normalized, state)
            # Reserve parent receipt inside the same transaction; rollback all on failure.
            self.db.execute("INSERT INTO snapshots VALUES (?,?,?)", (stamp, fingerprint, "{}"))
            for eid, event in state["registry"].items():
                if eid not in old_counts:
                    self.db.execute("INSERT INTO events VALUES (?,?)", (eid, event["event_key"]))
                start = old_counts.get(eid, 0)
                for ordinal, row in enumerate(event["revisions"][start:], start=start):
                    self.db.execute("INSERT INTO revisions VALUES (?,?,?,?,?,?)",
                                    (eid, row["evidence_id"], ordinal, row["change"],
                                     _json(row["evidence"]), stamp))
            self.db.executemany("INSERT INTO aliases VALUES (?,?)",
                                ((k,v) for k,v in state["claim_aliases"].items() if k not in known_claims))
            self.db.executemany("INSERT INTO url_owners VALUES (?,?)",
                                ((k,v) for k,v in state["url_owners"].items() if k not in known_urls))
            report["anomaly_lifecycle"] = self._lifecycle(
                observed, set(batch.get("reviewed_absent_lineages", [])), stamp)
            self.db.execute("UPDATE snapshots SET report=? WHERE as_of=?", (_json(report), stamp))
            self.db.commit()
            return report
        except BaseException:
            self.db.rollback()
            raise

    def metrics(self):
        """Aggregate-only receipt and storage counts, never source URLs or IDs."""
        result = {name: self.db.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
                  for name in ("snapshots", "events", "revisions", "aliases", "anomaly_lineages", "anomaly_history")}
        result["batches"] = [json.loads(row[0]) for row in self.db.execute("SELECT report FROM snapshots ORDER BY as_of")]
        return result
