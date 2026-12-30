"""Offline, append-only evidence registry for reviewed aggregate events."""
import copy
import hashlib
import json
from urllib.parse import urlsplit, urlunsplit, unquote_plus

from .analysis import normalize_root
from .util import hostname, parse_time


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def canonical_evidence_url(value):
    """Strip only known tracking parameters; keep record selectors and anchors.

    Generic prefix stripping can collapse different official record references.
    Preserve query ordering, path spelling, and fragments conservatively.
    """
    parsed = urlsplit(value)
    query = "&".join(part for part in parsed.query.split("&") if part and
                     not (unquote_plus(part.partition("=")[0]).lower().startswith("utm_")
                          or unquote_plus(part.partition("=")[0]).lower() in {"fbclid", "gclid"}))
    return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), parsed.path,
                       query, parsed.fragment))


def normalize_evidence(evidence):
    required = ("canonical_url", "content_digest", "stance", "published_at", "collected_at")
    if any(not isinstance(evidence.get(k), str) or not evidence[k].strip() for k in required):
        raise ValueError("incomplete evidence")
    row = {k: evidence[k].strip() for k in required}
    row["canonical_url"] = canonical_evidence_url(row["canonical_url"])
    if not row["canonical_url"].startswith(("https://", "http://")) or not hostname(row["canonical_url"]):
        raise ValueError("invalid evidence URL")
    if row["stance"] not in ("support", "refutation", "uncertain"):
        raise ValueError("invalid stance")
    published, collected = (parse_time(row[k]) for k in ("published_at", "collected_at"))
    if published.year == 1970 or collected.year == 1970 or published > collected:
        raise ValueError("invalid evidence timestamps")
    row["provenance_root"] = normalize_root(evidence.get("provenance_root"))
    row["discovery_only"] = bool(evidence.get("discovery_only"))
    return row


def register(registry, event_key, evidence):
    """Return a new registry and change classification; never mutate input.

    A reviewed event key represents an aggregate event, never a person.
    Same content/URL/stance on another poll is repeated; new attribution is
    retained but cannot manufacture corroboration from the same URL.
    """
    result = copy.deepcopy(registry)
    return result, register_owned(result, event_key, evidence)


def register_owned(registry, event_key, evidence):
    """Mutate an exclusively owned replay state, avoiding whole-ledger copying."""
    if not isinstance(event_key, str) or not event_key.strip():
        raise ValueError("reviewed event key required")
    row = normalize_evidence(evidence)
    key = event_key.strip()
    event_id = "event-" + digest(key)
    new = event_id not in registry
    event = registry.setdefault(event_id, {"event_id": event_id, "event_key": key, "revisions": []})
    identity = digest([row[k] for k in ("canonical_url", "content_digest", "stance",
                                       "provenance_root", "discovery_only")])
    revisions = event["revisions"]
    if any(r["evidence_id"] == identity for r in revisions):
        return "REPEATED"
    eligible = [r["evidence"] for r in revisions if not r["evidence"]["discovery_only"]]
    supporting = [r for r in eligible if r["stance"] == "support" and r["provenance_root"]]
    roots = {r["provenance_root"] for r in eligible}
    # Reused URLs can never count as additional independent corroboration.
    root = row["provenance_root"]
    if new:
        change = "NEW"
    elif row["stance"] == "refutation" and not row["discovery_only"]:
        change = "CONTRADICTED"
    elif (row["stance"] == "support" and not row["discovery_only"] and supporting
          and root and root not in roots
          and all(r["evidence"]["canonical_url"] != row["canonical_url"] for r in revisions)
          and all(r["content_digest"] != row["content_digest"] for r in supporting)):
        change = "CORROBORATED"
    else:
        change = "UPDATED"
    revisions.append({"evidence_id": identity, "change": change, "evidence": row})
    return change
