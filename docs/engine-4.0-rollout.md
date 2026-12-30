# Engine 4.0 rollout and rollback runbook

## Phase A — parallel validation (current)

Production remains 3.1; do not touch the collector, scheduled jobs, scoring,
WWT, Threshold, TRFK or Pages. The draft PR has three separate read-only
checks: regression, pinned historical integrity, and production-shadow.
Production-shadow resolves the most recent three committed global collector
snapshots on main, pins blob hashes and verifies bytes before comparing 3.1
outputs with V4 document-edition evidence revisions. It exercises exact
evidence repeat, new edition, correction and exclusion accounting and structural
edge grouping, not semantic event truth. No raw records, SQLite files or
speculative content are published or uploaded. All raw downloads are temporary.
The shadow job operates on PR events; it is not an unattended hourly service.
No changes to main are needed for this phase.

Three recent real exports were privately reviewed at publication-record
level (a9f1852, 07552bc, a674622). Ten distinct aggregate report listings,
23 reviewed appearances, 13 repeats, 45 different-document pairs and no
false merges; SQLite integrity and restart/replay checks passed. This bounded
sample contains no independently labeled same-event/different-legacy-ID
pairs, representative reviewed anomaly transitions or broad event-level
ground truth. It does not satisfy the semantic release gate.

## Phase B — acceptance before activation

- Require latest hosted regression, full pinned archive and shadow checks
  to pass; inspect freshness, coverage, exclusion counts and evidence changes.
- Run private independent challenge using release_gate_v4; obtain at least
  30 positive and 30 negative identity pairs across three retained snapshots,
  with reviewed anomaly transitions/edges, no errors and reviewed coverage.
- Compare matched and abstained records across source families and time;
  review false merge/split risk and source coverage. No inferred claim of
  resolution from missing data. Do not classify private people or publish
  hypotheses. Review production-scale latency, storage and memory.
- Build explicit production integration separately, with 3.1 the default
  and candidate outputs isolated from public products. Preserve the original
  archives, all existing scoring/ranking, source configurations and schedules.
  Require schema compatibility and a fixture proving that disabling V4 yields
  the same public outputs as 3.1.
- Only after these gates, review a separate activation-only commit with
  user approval. Record its SHA, last verified production snapshot SHA,
  workflow/run IDs, source health and freshness. Maintain independent
  monitoring. Never activate from an unvalidated draft.

## Rollback

Current shadow rollback: stop/cancel only the draft PR shadow job, or revert
the development-only shadow commit. Nothing is writing to production; 3.1
continues without interruption. Never cancel the 3.1 collector or watchdog
as part of stopping shadow. No production restoration needed.

Future production switch rollback (requires implemented activation flag):
1. On any structural, freshness, privacy or semantic acceptance regression,
   disable the V4 activation flag; keep 3.1 collector, schedule and output
   paths intact. Preserve V4 state privately for forensic review.
2. If the flag is unavailable or ineffective, revert the activation-only
   commit with an ordinary reviewed forward revert on main. Do NOT force
   push, reset main, revert refresh commits, or overwrite historical archives.
3. Verify the next naturally scheduled collector run reports the 3.1 rules
   version; verify source health, last_live_poll, WWT/Threshold/TRFK output,
   uncapped ranks, regional refresh and Pages deployment. If unhealthy, stop
   further activation and obtain approval before any manual dispatch.
4. Record incident evidence and remediation in review; rerun acceptance
   before reactivation.

Baseline observed before shadow: main collector output a6746220ca3cbf010cdf942e627801f0cd91858b,
rules 3.1-provenance-normalized, poll 2026-12-30T01:58:18Z. This baseline is
an audit reference, not a reset target. The future production activation flag
and revert drill do not exist yet; do not claim they are tested.
