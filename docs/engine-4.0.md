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

## Alpha 0.2 — durable offline state and anomaly lifecycle

The optional SQLite backend stores normalized event IDs, immutable evidence
revisions, legacy claim aliases and URL ownership, snapshot receipts with input
digests, and anomaly lineage/history tables. Each batch is transactional:
a conflicting receipt, invalid absence review or malformed graph causes rollback.
A restart loads retained state and exact duplicate snapshot receipts are
idempotent. New evidence revisions are inserted without rewriting old revisions.
Database files must be outside the repository and owner-readable/writable only.
Do not commit databases, WAL/journal files, production extracts or review manifests.

```sh
python3 -m scripts.yy_engine.replay_adapter_v4 /private/replay/manifest.json \
  --database /private/replay/engine-v4.sqlite
```

The manifest remains chronological and references contemporaneous product
snapshots, not present-day claims retroactively classified. The command prints
aggregate counts only. A same-time snapshot with changed content is rejected
rather than silently overwriting prior results.

Lifecycle states and transitions:

- EMERGED: first observed reviewed lineage; opens episode 1.
- PERSISTENT / UPDATED: observed again, with unchanged/changed revision.
- COVERAGE_UNKNOWN: not observed and not explicitly reviewed absent; never means
  a resolved condition or safety.
- NOT_OBSERVED: absence explicitly reviewed for this lineage in this snapshot;
  does not establish resolution.
- RESUMED_AFTER_GAP: observed after unknown coverage, retaining episode.
- REAPPEARED: observed after reviewed absence, opening the next episode.

An optional review field `reviewed_absent_lineages` lists already registered
lineage IDs whose absence has been explicitly reviewed. Do not set it merely
because a lineage falls out of a bounded public export, or a collector failed.
Ambiguous or conflicting observations for one lineage fail closed. Actual
resolution requires separate evidence and is not inferred by the lifecycle.

The current implementation still loads the reviewed registry into memory and
is not yet benchmarked on the entire production archive. The public 3.1
pipeline, WWT/Threshold methodology, source schedules and uncapped TRFK ranking
are unchanged. The new modules remain offline-only. Full production replay,
labeled matching accuracy, representative anomaly and edge validation, and
performance testing remain release gates.

### Pinned full-archive integrity replay

The review workflow has an additional read-only job restricted to the
development/engine-4.0 pull request. The pinned weekly manifest identifies
32 retained global collection commits and exact Git blob hashes/byte lengths
for all four compressed archives plus status, anomaly and EDGES products.
The runner downloads one snapshot at a time, checks every byte against
the pinned Git blob ID, scans complete archives, and deletes temporary files.
Its logs contain aggregate metrics only, never records or speculative content.

The structural replay distinguishes content/provenance fingerprints from poll
timestamps, exact membership-set identity churn from partition changes, and
anomaly subject continuity from membership/domain changes. These comparisons
are diagnostics, not proof that a claim split or merge is semantically correct.
Review-based 4.0 event matching remains a separate gate; no archive-wide
individual event review is inferred from successful structural checks.

The reviewed registry now mutates an exclusively owned replay state rather
than copying the complete ledger for every insertion. The public immutable
registry API remains unchanged.

### Release-candidate semantic gate

The integrity replay completed with 32/32 pinned snapshots and zero structural
failures on workflow run 52405497288. That establishes archive readability and
integrity, not event-matching accuracy. The live 3.1 collector remains the
production engine.

Run the independent challenge against a private reviewed manifest and a second
private JSON file containing `independent_review: true`, a `pairs` array of
`left`, `right` (legacy claim IDs) and boolean `same_event` labels, and an
`expected` array in snapshot order. Each expected result contains the reviewed
`changes`, `raw_edges`, `grouped_edges`, and `anomaly_lifecycle` values.
Labels must be independently determined from authoritative records, never
generated from matcher outputs. The challenge checks false merges, false
splits, abstentions, expected evidence/edge/lifecycle changes, database integrity,
restart and identical-input idempotence. It requires at least three snapshots,
30 same-event and 30 different-event pairs, edge and anomaly coverage, and no
errors on the challenge. These are proposed conservative minimums, not a
statistical guarantee or a substitute for representative review.

```sh
python3 -m scripts.yy_engine.release_gate_v4 /private/replay/manifest.json /private/replay/labels.json
```

No production activation until the independently reviewed corpus passes,
coverage and throughput are measured against production volume, and a staged
shadow run demonstrates non-regression. Never publish the label set or the
SQLite database. The release gate intentionally fails on missing or undersized
inputs. A green synthetic regression suite does not authorize a merge.

V4 evidence URL handling now retains query record selectors and fragment
anchors, dropping only known tracking parameters. This deliberately favors
separation rather than conflating distinct official records. Rebuild earlier
private V4 test databases from immutable replay inputs before comparing new
identities; the existing production 3.1 archive and canonicalization are not
changed.
