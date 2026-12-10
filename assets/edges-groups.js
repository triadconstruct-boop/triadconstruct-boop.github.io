((root, factory) => {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.EdgesGroups = api;
})(globalThis, () => {
  "use strict";

  function claimTags(edges) {
    const tags = new Map();
    for (const edge of edges) {
      if (edge.layer !== "REPORTED" || !["MENTIONS_ACTOR", "REPORTED_LOCATION"].includes(edge.relationship)) continue;
      if (!tags.has(edge.source)) tags.set(edge.source, new Set());
      tags.get(edge.source).add(edge.target);
    }
    return tags;
  }

  function compactOverlaps(edges, allTags) {
    const visibleTags = claimTags(edges);
    const byTags = new Map();
    for (const edge of edges) {
      if (edge.layer !== "ANALYTICAL" || edge.relationship !== "CROSS_DOMAIN_OVERLAP" || edge.evidence?.length) continue;
      const shared = [...(allTags.get(edge.source) || [])].filter(id => allTags.get(edge.target)?.has(id)).sort();
      // Keep the pair line if even one of its actor or place paths is filtered out.
      if (!shared.length || !shared.every(id => visibleTags.get(edge.source)?.has(id) && visibleTags.get(edge.target)?.has(id))) continue;
      const key = JSON.stringify(shared);
      if (!byTags.has(key)) byTags.set(key, {tags: shared, pairs: []});
      byTags.get(key).pairs.push(edge);
    }
    const folded = new Map();
    for (const {tags, pairs} of byTags.values()) {
      if (pairs.length > 1) pairs.forEach(edge => folded.set(edge.id, tags));
    }
    return {edges: edges.filter(edge => !folded.has(edge.id)), folded};
  }

  function roleKey(node) {
    return ["ACTOR", "REGION"].includes(node.kind) && node.label
      ? JSON.stringify(["subject", node.label.trim().toLowerCase()])
      : node.id;
  }

  function rankedBridges(nodes, edges, grouped) {
    const byId = new Map(nodes.map(node => [node.id, node]));
    const groups = new Map();
    for (const edge of edges) {
      const source = byId.get(edge.source), target = byId.get(edge.target);
      if (!source || !target) continue;
      const [claim, bridge] = source.kind === "CLAIM" ? [source, target] : [target, source];
      if (claim.kind !== "CLAIM" || ["CLAIM", "HISTORICAL"].includes(bridge.kind)) continue;
      const key = grouped ? roleKey(bridge) : bridge.id;
      if (!groups.has(key)) groups.set(key, {claims: new Set(), members: new Map()});
      const group = groups.get(key);
      group.claims.add(claim.id);
      if (!group.members.has(bridge.id)) group.members.set(bridge.id, {node: bridge, claims: new Set()});
      group.members.get(bridge.id).claims.add(claim.id);
    }
    return [...groups.values()].map(group => ({
      count: group.claims.size,
      members: [...group.members.values()].sort((a, b) => b.claims.size - a.claims.size || a.node.id.localeCompare(b.node.id)),
    })).sort((a, b) => b.count - a.count || a.members[0].node.id.localeCompare(b.members[0].node.id));
  }

  function evidenceGroups(rows) {
    const groups = new Map();
    const fields = ["title", "source", "source_class", "provenance_root", "stance", "published", "discovery_only"];
    for (const row of rows) {
      let url;
      try {
        const parsed = new URL(row.url);
        if (["https:", "http:"].includes(parsed.protocol)) {
          for (const key of [...parsed.searchParams.keys()]) {
            if (key.toLowerCase().startsWith("utm_")) parsed.searchParams.delete(key);
          }
          url = parsed.href;
        }
      } catch { /* A record without a usable URL stays in its own row. */ }
      const key = url || Symbol();
      if (!groups.has(key)) groups.set(key, {url, rows: []});
      const observations = groups.get(key).rows;
      if (!observations.some(seen => fields.every(field => seen[field] === row[field]))) observations.push(row);
    }
    return [...groups.values()];
  }

  return {claimTags, compactOverlaps, roleKey, rankedBridges, evidenceGroups};
});
