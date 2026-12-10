# Y&Y Intelligence Engine

Y&Y is a public-source, layered early-warning system. Version 3 preserves the original hard-evidence stream and adds explicit handling for credible reports, weak signals, speculation, unverified claims, refutations, and dormant history.

> **Collect broadly. Classify aggressively. Believe cautiously. Preserve everything useful.**

The system never equates collection with truth. Every visible claim is labeled as one of:

- `CONFIRMED`
- `CREDIBLE REPORT`
- `EARLY WARNING`
- `SPECULATIVE`
- `UNVERIFIED CLAIM`
- `REFUTED`
- `DORMANT`

## What changed in v3

- Sixty enabled public feeds across official, wire, established-media, specialist, regional/local, OSINT, expert, state-media, low-confidence, and discovery classes.
- Stable observations are clustered into lifecycle claims instead of scored as unrelated articles.
- Syndicated coverage is traced to a provenance root, so ten rewrites of one wire report count as one source.
- Supporting and contradictory observations remain attached to the claim.
- Confidence can rise, fall, or decay and is separate from impact severity.
- Weak signals can raise watch priority without materially inflating hard threat scores.
- Refuted and dormant records remain available for pattern analysis.
- Cross-domain convergence, anomaly cues, retained historical memory, and branch/falsifier generation are included.
- EDGES turns the same retained claims into a live, evidence-layered relationship map with named, stably masked, and edges-only views.
- WORLDWATCH accepts immediate speculative reporting but labels it at every presentation point.
- THRESHOLD separates `Confirmed Homeland Signal` from `Precursor / Speculative Signal`.
- WWT separates `Verified Pressure` from `Early-Warning Pressure`.
- A dedicated [system console](https://yyrv.net/system/) distinguishes quiet-with-coverage from collection failure.

## Run locally

```bash
python3 scripts/y_and_y_autonomous.py           # collect and analyze
python3 scripts/y_and_y_autonomous.py --offline # re-score preserved evidence only
python3 -m unittest discover -s tests -v
python3 scripts/validate_generated.py
python3 scripts/validate_site.py
node --check assets/y-and-y-live.js
node --check assets/edges.js
```

The scheduled GitHub workflow runs every 30 minutes, validates the engine and interface, executes the regression suite, collects sources, validates every generated product, and commits only `data/`.

The complete observation, current-claim, historical-memory, and current-audit stores are committed as deterministic `.json.gz` archives. The engine transparently reads the previous `.json` files during migration, then removes them after writing the compressed replacements. Browser-facing `*-live.json` products stay ordinary JSON. All observations remain preserved, and historical memory retains prior claim IDs and peak scores as event groups are recalculated. Validation stops a run if any generated blob approaches GitHub's 100 MiB per-file limit. The last poll and source gaps are visible in the system console.

## Repository map

| Path | Purpose |
|---|---|
| `config/source-catalog.json` | Source classes, reliability priors, evidence types, endpoints, and enabled state |
| `scripts/yy_engine/ingest.py` | Concurrent collection, parsing, publisher resolution, and source health |
| `scripts/yy_engine/rules.py` | Domain, actor, geography, stance, and impact rules |
| `scripts/yy_engine/analysis.py` | Clustering, lifecycle, confidence, scores, anomalies, branches, and memory |
| `scripts/yy_engine/pipeline.py` | Persistent state and public products |
| `tests/` | Historical replay and regression cases |
| `data/` | Machine-generated observations, claims, audits, diagnostics, and interfaces |
| `assets/y-and-y-live.js` | Shared red/black terminal intelligence layer |
| `scripts/yy_engine/relationships.py` | Bounded relationship graph with explicit direct, reported, analytical, and historical edge layers |
| `edges/` and `data/edges-live.json` | Interactive structural map and its autonomous data product |
| `system/` | Source, ingestion, state, confidence, anomaly, and blind-spot console |
| `docs/` | Architecture, scoring, source policy, operations, and audit record |

## Regional WorldWatch

Open **World Watch · U.S. East Coast** from the portal or the regional desk link on WorldWatch. The starting region covers the 14 Atlantic-coast states, Pennsylvania and DC. Smaller presets include Georgia and Florida. Select a state, topic or geographic reach to filter the register. Each case retains its complete sourced footprint.

The source inbox reads the Y&Y observation feed and a national DOJ release index. The **WorldWatch East Coast hourly refresh** workflow polls DOJ at 23 minutes past each hour UTC and publishes the result to the site. It checks the newest 50 national releases, falls back to the official news feed, and keeps a rolling 30-day index. It reports stale publication dates and preserves the last usable snapshot during outages. An open source inbox reloads hourly and checks again when you return to an overdue tab.

Incoming state mentions, case names and docket matches are leads for review. Use **Add follow-up** to attach a dated source to the same proceeding, including a procedural update with no new conduct state. A filing venue is stored separately. The seven starting cases are shared with the site. Additions made through the interface are saved in the current browser. Shared editorial case histories are in `worldwatch/east-coast/records.js`.

To run the desk locally, collect the national index with `python3 -m scripts.yy_engine.regional`, serve the checkout with `python3 -m http.server 8000` and open `http://localhost:8000/worldwatch/east-coast/`.

## Boundaries

Y&Y uses public sources and deterministic rules. It is not an intelligence service, emergency authority, calibrated probability model, or substitute for expert review. No public-source system can literally ingest every source: private channels, paywalled/licensed feeds, access-controlled platforms, deleted material, and collection outages remain blind spots. Version 3 makes those gaps visible instead of treating absent data as evidence that nothing is happening.

EDGES is a discovery surface, not a conspiracy generator. A line means direct attribution, reported association, machine-detected overlap, or historical resemblance exactly as labeled; shared structure does not by itself establish coordination, control, intent, partnership, or guilt.
