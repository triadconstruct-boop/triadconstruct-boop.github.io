"""Experimental offline registry. Explicit reviewed event keys; no automatic matching."""
import hashlib
import json

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

def register(registry, event_key, evidence):
    """Return a new registry and change classification; never mutate input.
    event_key must be a reviewed aggregate event identity, not a person identifier.
    Evidence identity is a canonical source record plus stance and content digest.
    """
    import copy
    if not isinstance(event_key, str) or not event_key.strip():
        raise ValueError("reviewed event key required")
    required = ("canonical_url", "content_digest", "stance", "published_at", "collected_at")
    if any(not evidence.get(k) for k in required):
        raise ValueError("incomplete evidence")
    if evidence["stance"] not in ("support", "refutation", "uncertain"):
        raise ValueError("invalid stance")
    result = copy.deepcopy(registry)
    event_id = "event-" + digest(event_key.strip())
    new = event_id not in result
    event = result.setdefault(event_id, {"event_id": event_id, "event_key": event_key.strip(), "revisions": []})
    identity = digest([evidence[k] for k in ("canonical_url", "content_digest", "stance")])
    revisions = event["revisions"]
    if any(r["evidence_id"] == identity for r in revisions):
        return result, "REPEATED"
    roots = {r["evidence"].get("provenance_root") for r in revisions if r["evidence"]["stance"] == "support" and not r["evidence"].get("discovery_only")}
    root = evidence.get("provenance_root")
    change = "NEW" if new else "CONTRADICTED" if evidence["stance"] == "refutation" else "CORROBORATED" if evidence["stance"] == "support" and root and roots and root not in roots and not evidence.get("discovery_only") and all(r["evidence"]["canonical_url"] != evidence["canonical_url"] for r in revisions) else "UPDATED"
    revisions.append({"evidence_id": identity, "change": change, "evidence": copy.deepcopy(evidence)})
    return result, change
