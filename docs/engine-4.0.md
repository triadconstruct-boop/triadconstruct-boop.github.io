# Y&Y Engine 4.0 — development contract

Status: experimental; not production. Preserve 3.1 outputs, schedules and archives. No automatic migration or deployment.

## Milestone 1
Persistent identities for aggregate public-interest events, append-only evidence revisions, explicit new/corroborated/repeated/contradicted states. Keep source publication time separate from collection time. Never equate shared actors or proximity with coordination. Do not build dossiers on private individuals or publish unverified allegations.

## Milestone 2
Canonical relationship keys with relation type, direction, temporal validity, evidence and stance. Preserve conflicting evidence. Review source coverage and authorized official feeds.

## Milestone 3
Offline replay with fixed timestamps, compare 3.1 and 4.0 on identical evidence, measure false merges/splits and duplicate inflation. Historical trend outputs must identify methodology version and missing coverage.

## Release gates
Synthetic tests; representative manually reviewed samples; deterministic replay; no loss of original evidence; no production schema break; no public speculative output; explicit approval before merge. TRFK remains ranked without a numerical display limit. Initial registry is a prototype, not a semantic event matcher.

## Alpha 0.1 — isolated shadow implementation

The alpha is deliberately separate from the 3.1 pipeline. It does not update
production datasets or schedules. No automatic publishing is introduced.

- `event_registry_v4.py`: deterministic event IDs and evidence revisions;
  polling repeats do not advance the revision ledger. Canonical URL and
  normalized provenance aliases help prevent duplicate corroboration.
- `shadow_v4.py`: conservative exact matching on reviewed aggregate scope,
  issuing authority, public record reference, stage, region and event date.
  Conflicting references or shared URLs across incompatible events are held
  for review. No automatic matching on names, fuzzy headlines or proximity.
- Stable anomaly lineage is keyed by typed subject; its revision changes
  with domains, event membership and supporting roots. It describes recurring
  analytical cues, not continuous episodes or causal linkage.
- Edge grouping uses canonical endpoints, relation, layer, stance and validity
  window. Only explicit symmetric overlap is direction-independent. Raw edge
  IDs and distinct evidence are kept; confidence is not summed.
- Replay emits aggregate metrics only; no claims, source URLs or event
  identifiers are printed. Speculative, allegation, warning and discovery
  records are excluded by the archive adapter.

### Offline replay

Run from repository root. Use private local directories outside the Pages
repository for real data and reviewed annotations. Never commit or publish
the manifest, reviewed production inputs or replay report.

```sh
python3 -m scripts.yy_engine.replay_adapter_v4 /private/replay/manifest.json
python3 -m unittest discover -s tests -v
```

Manifest: object with a `snapshots` array, oldest first. Each entry has
`claims`, `observations`, `reviews` paths and optional `edges`, `anomalies`
paths relative to the manifest. JSON or JSON.gz accepted. Use actual archived
snapshots taken at each point in time; do not use the current archive to
reconstruct earlier classifications. Product generation timestamps must match.

Review document: `claims` maps legacy claim IDs to explicitly reviewed
aggregate annotations with scope, reviewed_aggregate=true, public issuing
authority, stable public record_ref, stage, coarse region, event_date (ISO
date). Optional `anomalies` maps legacy anomaly IDs to a reviewed_aggregate
flag and subject_kind (ACTOR, REGION, DOMAIN). Only aggregate public subjects
are permitted. No private-person profiles, unverified allegations or names
as event identifiers. Refuted claims use retained contradictory observations.

Supported scope values: public_policy, public_infrastructure, public_health,
economic_indicator, environmental_event, institutional_statement.

### Validation and limits

The current alpha uses synthetic tests and does not yet run against a manually
reviewed production corpus. The shadow matcher intentionally favors false
splits over false merges; reference annotation is manual, no fuzzy matching.
The registry is an in-memory replay prototype (not a scalable persistent
database). The adapter compares only explicitly reviewed production records;
edge metrics cover links between accepted claims, not every EDGES graph edge.
Lineage does not detect episode boundaries or track resolved/recurring episodes
yet. Score methodology and existing public ranking remain unchanged. Before
production integration, benchmark replay on identical archived 3.1 snapshots
with a labeled corpus, test false merge/split rates, add persistence and
episode boundaries, and obtain release approval.
