const assert = require("node:assert/strict");
const {claimTags, compactOverlaps, evidenceGroups, rankedBridges} = require("../assets/edges-groups.js");

const nodes = [
  ...["a", "b", "c", "d"].map(id => ({id, kind: "CLAIM"})),
  {id: "actor", kind: "ACTOR", label: "Example"},
  {id: "area", kind: "REGION", label: "Example"},
  {id: "source", kind: "SOURCE", label: "Example"},
  {id: "pattern", kind: "ANOMALY", label: "Example"},
];
function edge(source, target, relationship, layer) {
  return {id: [source, target, relationship].join(":"), source, target, relationship, layer};
}
const overlaps = [edge("a", "b", "CROSS_DOMAIN_OVERLAP", "ANALYTICAL"), edge("c", "a", "CROSS_DOMAIN_OVERLAP", "ANALYTICAL")];
const single = edge("a", "d", "CROSS_DOMAIN_OVERLAP", "ANALYTICAL");
const sourced = {...edge("b", "c", "CROSS_DOMAIN_OVERLAP", "ANALYTICAL"), evidence: [{title: "Specific record"}]};
const direct = [edge("a", "source", "ATTRIBUTES", "DIRECT"), edge("a", "source", "CONTRADICTS", "DIRECT")];
const other = [edge("a", "b", "HISTORICAL_RESEMBLANCE", "HISTORICAL"), edge("c", "pattern", "CONVERGENCE_MEMBER", "ANALYTICAL")];
const actorTags = ["a", "b", "c", "d"].map(id => edge(id, "actor", "MENTIONS_ACTOR", "REPORTED"));
const placeTags = ["a", "b", "c"].map(id => edge(id, "area", "REPORTED_LOCATION", "REPORTED"));
const all = [...overlaps, single, sourced, ...direct, ...other, ...actorTags, ...placeTags];
const tags = claimTags(all);
const snapshot = JSON.stringify(all);
const view = compactOverlaps(all, tags);
assert.deepEqual([...view.folded.keys()].sort(), overlaps.map(e => e.id).sort());
assert.deepEqual(view.folded.get(overlaps[0].id), ["actor", "area"]);
assert.deepEqual(view.edges, all.filter(e => !overlaps.includes(e)));
assert.deepEqual(compactOverlaps([...overlaps, ...actorTags], tags).edges, [...overlaps, ...actorTags]);
assert.deepEqual(compactOverlaps(overlaps, tags).edges, overlaps);
assert.equal(compactOverlaps([overlaps[0], ...actorTags, ...placeTags], tags).folded.size, 0);
assert.equal(compactOverlaps(overlaps, new Map()).folded.size, 0);
assert.equal(JSON.stringify(all), snapshot);

const bridges = rankedBridges(nodes, all, true);
const roles = bridges.find(row => row.members.length === 2);
assert.equal(roles.count, 4);
assert.deepEqual(roles.members.map(m => [m.node.id, m.claims.size]), [["actor", 4], ["area", 3]]);
assert.equal(bridges.find(row => row.members[0].node.kind === "SOURCE").count, 1);
assert.equal(rankedBridges(nodes, all, false).length, 4);
assert.equal(rankedBridges(nodes, direct, true)[0].count, 1);

const report = {url: "https://example.org/report?id=1", title: "Report", published: "2026-12-03", stance: "report", provenance_root: "wire"};
const reply = {...report, published: "2026-12-04", stance: "refutation"};
const separate = {...report, url: "https://example.org/report?id=2"};
const fragment = {...report, url: report.url + "#court-order"};
const missing = {...report, url: null};
const articles = evidenceGroups([report, {...report, url: report.url + "&utm_source=feed"}, reply, separate, fragment, missing, missing]);
assert.equal(articles.length, 5);
assert.deepEqual(articles[0].rows, [report, reply]);
assert.equal(articles[2].url, fragment.url);
assert.equal(articles[3].url, undefined);
console.log("EDGES grouping passed for overlaps, filtered paths, distinct bridge roles and source observations.");
