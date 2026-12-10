/* Case membership is reviewed. Geographic matching in the source inbox only suggests leads. */
((root, factory) => {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Regional = api;
})(globalThis, () => {
  "use strict";
  const states = {
    AL: "Alabama",
    AK: "Alaska",
    AZ: "Arizona",
    AR: "Arkansas",
    CA: "California",
    CO: "Colorado",
    CT: "Connecticut",
    DE: "Delaware",
    DC: "District of Columbia",
    FL: "Florida",
    GA: "Georgia",
    HI: "Hawaii",
    ID: "Idaho",
    IL: "Illinois",
    IN: "Indiana",
    IA: "Iowa",
    KS: "Kansas",
    KY: "Kentucky",
    LA: "Louisiana",
    ME: "Maine",
    MD: "Maryland",
    MA: "Massachusetts",
    MI: "Michigan",
    MN: "Minnesota",
    MS: "Mississippi",
    MO: "Missouri",
    MT: "Montana",
    NE: "Nebraska",
    NV: "Nevada",
    NH: "New Hampshire",
    NJ: "New Jersey",
    NM: "New Mexico",
    NY: "New York",
    NC: "North Carolina",
    ND: "North Dakota",
    OH: "Ohio",
    OK: "Oklahoma",
    OR: "Oregon",
    PA: "Pennsylvania",
    RI: "Rhode Island",
    SC: "South Carolina",
    SD: "South Dakota",
    TN: "Tennessee",
    TX: "Texas",
    UT: "Utah",
    VT: "Vermont",
    VA: "Virginia",
    WA: "Washington",
    WV: "West Virginia",
    WI: "Wisconsin",
    WY: "Wyoming",
  };
  const regions = {
    east: { name: "East Coast", states: "ME NH MA RI CT NY NJ PA DE MD DC VA NC SC GA FL".split(" ") },
    north: { name: "Coastal New England", states: "ME NH MA RI CT".split(" ") },
    middle: { name: "Mid-Atlantic", states: "NY NJ PA DE MD DC".split(" ") },
    south: { name: "South Atlantic", states: "VA NC SC GA FL".split(" ") },
    gafl: { name: "Georgia & Florida", states: ["GA", "FL"] },
  };
  const topics = [
    "Drug trafficking",
    "Other drug case",
    "Human trafficking",
    "Labor trafficking",
    "Sex trafficking",
    "Other",
  ];
  const topicGroups = {
    "All drug cases": ["Drug trafficking", "Other drug case"],
    "Human trafficking": ["Human trafficking", "Labor trafficking", "Sex trafficking"],
  };
  const stages = [
    "Case update",
    "Investigated",
    "Charged",
    "Indicted",
    "Guilty plea",
    "Convicted",
    "Sentenced",
    "Dismissed",
    "Acquitted",
    "Appeal",
  ];
  const bases = [
    "Court record",
    "Plea record",
    "Trial evidence",
    "Charging allegation",
    "Official report",
    "Reported",
  ];
  const text = (value, max = 1000) =>
    typeof value === "string" && value.trim().length > 0 && value.length <= max;
  const distinct = (values) => [...new Set(values)];
  const canonical = (value) => {
    try {
      const url = new URL(value);
      if (url.protocol !== "https:" || url.username || url.password) return "";
      if (url.hostname === "justice.gov") url.hostname = "www.justice.gov";
      url.hash = "";
      [...url.searchParams.keys()]
        .filter((k) => /^(utm_|fbclid$|gclid$)/i.test(k))
        .forEach((k) => url.searchParams.delete(k));
      url.searchParams.sort();
      return url.href.replace(/\/$/, "");
    } catch {
      return "";
    }
  };
  const validDate = (value) => {
    if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
    const time = new Date(value + "T12:00:00Z");
    return Number.isFinite(time.getTime()) && time.toISOString().slice(0, 10) === value;
  };
  const stateKeys = new Map(
    Object.entries(states).flatMap(([code, name]) => [
      [code.toLowerCase(), code],
      [name.toLowerCase(), code],
    ]),
  );
  function parseStates(input) {
    return distinct(
      input
        .split(/[,;\n]+/)
        .map((s) => s.trim())
        .filter(Boolean)
        .map((s) => {
          const key = stateKeys.get(s.toLowerCase());
          if (!key)
            throw Error(
              "Unknown state or district: " + s + ". Use names or postal codes separated by commas.",
            );
          return key;
        }),
    );
  }
  const places = (c) => distinct(c.records.flatMap((r) => r.places.flatMap((p) => p.states)));
  const lastSource = (c) => c.records.reduce((a, b) => (a.date > b.date ? a : b));
  const lastStep = (c) =>
    c.records
      .filter((r) => r.stage !== "Case update")
      .sort((a, b) => (b.eventDate || b.date).localeCompare(a.eventDate || a.date))[0] || lastSource(c);
  const related = (c, region) => places(c).some((s) => region.includes(s));
  function visible(cases, { region, topic = "", state = "", reach = "", query = "" }) {
    const term = query.trim().toLowerCase();
    return cases
      .filter((c) => {
        const all = places(c);
        return (
          all.some((s) => region.includes(s)) &&
          (!state || all.includes(state)) &&
          (!topic || (topicGroups[topic] || [topic]).includes(c.topic)) &&
          (!reach ||
            (reach === "outside"
              ? all.some((s) => !region.includes(s))
              : reach === "multi"
                ? all.length > 1
                : all.length === 1)) &&
          (!term ||
            [c.title, c.topic, c.reference, c.summary, ...c.aliases, ...all.flatMap((s) => [s, states[s]])]
              .join(" ")
              .toLowerCase()
              .includes(term))
        );
      })
      .sort((a, b) => lastSource(b).date.localeCompare(lastSource(a).date) || a.title.localeCompare(b.title));
  }
  function applyAddition(catalog, op) {
    if (!op || !text(op.caseId, 120) || !/^[\w-]+$/.test(op.caseId))
      throw Error("A case identifier is required.");
    const r = op.record;
    if (
      !r ||
      !text(r.title, 220) ||
      !text(r.publisher, 180) ||
      !text(r.note, 1600) ||
      !canonical(r.url) ||
      !validDate(r.date) ||
      (r.eventDate && !validDate(r.eventDate)) ||
      !stages.includes(r.stage)
    )
      throw Error("Supply a dated public HTTPS source, publisher, title, case note and valid stage.");
    if (r.venue && !Object.hasOwn(states, r.venue)) throw Error("Choose a valid court venue.");
    if (
      !Array.isArray(r.places) ||
      r.places.some(
        (p) =>
          !p ||
          !Array.isArray(p.states) ||
          !p.states.length ||
          p.states.some((s) => !Object.hasOwn(states, s)) ||
          !bases.includes(p.basis) ||
          !text(p.role, 160) ||
          !text(p.note, 1600),
      )
    ) {
      throw Error("Each mapped state needs a supported role and evidence basis.");
    }
    const prior = catalog.find((c) => c.id === op.caseId);
    if (op.newCase) {
      const n = op.newCase;
      if (
        prior ||
        !text(n.title, 160) ||
        !text(n.reference, 240) ||
        !topics.includes(n.topic) ||
        !text(n.summary, 1600)
      )
        throw Error("A new case needs a distinct title, case reference, topic and description.");
      if (!r.places.some((p) => p.states.some((s) => regions.east.states.includes(s))))
        throw Error("A new case needs at least one East Coast state tied to the reported conduct.");
      if (catalog.some((c) => c.reference.toLowerCase() === n.reference.toLowerCase()))
        throw Error("That case reference already exists. Attach the source to the existing case.");
      return [
        ...catalog,
        {
          id: op.caseId,
          title: n.title,
          reference: n.reference,
          topic: n.topic,
          summary: n.summary,
          aliases: [n.reference],
          records: [r],
        },
      ];
    }
    if (!prior) throw Error("The existing case could not be found.");
    if (!text(r.identity, 700))
      throw Error(
        "Identify the docket, filing or explicit cross-reference linking this record to the existing case.",
      );
    if (prior.records.some((e) => canonical(e.url) === canonical(r.url)))
      throw Error("This source is already attached to this case.");
    return catalog.map((c) => (c === prior ? { ...c, records: [...c.records, r] } : c));
  }
  const tags = [
    [
      "Labor trafficking",
      /\b(forced labo[u]?r|labor trafficking|labour trafficking|involuntary servitude)\b/i,
    ],
    ["Sex trafficking", /\b(sex traffick(?:ing|ers?|ed)|forced prostitution)\b/i],
    ["Human trafficking", /\b(human traffick(?:ing|ers?|ed)|trafficking in persons)\b/i],
  ];
  function drugTopic(text) {
    if (
      !/\b(drugs?|narcotics|cocaine|fentanyl|methamphetamine|heroin|opioids?|controlled substances?)\b/i.test(
        text,
      )
    )
      return "";
    if (/\b(traffick(?:ing|ers?|ed)|distribut(?:e|ed|ion|ing)|dealer|supply conspiracy)\b/i.test(text))
      return "Drug trafficking";
    return /\b(possess(?:ion|ed)|divert(?:ing|ed)|diversion|tampering)\b/i.test(text)
      ? "Other drug case"
      : "";
  }
  const statePatterns = Object.fromEntries(
    Object.entries(states).map(([k, v]) => [k, new RegExp("\\b" + v + "\\b", "i")]),
  );
  function dockets(value) {
    const plain = String(value || "")
      .toLowerCase()
      .replace(/[\u2010-\u2015]/g, "-");
    return [
      ...plain.matchAll(/\b(?:\d{1,2}:)?(\d{2,4})[- ](?:cr|crim)[- ]?(\d{1,7})(?:-[a-z]{2,5})?\b/g),
    ].map((m) => m[1].slice(-2) + "-cr-" + Number(m[2]));
  }
  function hints(item, cases, region) {
    const title = String(item.title || ""),
      hay = title + " " + String(item.summary || "");
    const lower = hay.toLowerCase(),
      numbers = new Set(dockets(hay + " " + (item.case_refs || []).join(" ")));
    const aliases = cases.filter(
      (c) =>
        c.aliases.some((a) => a.length >= 7 && lower.includes(a.toLowerCase())) ||
        dockets(c.reference).some((k) => numbers.has(k)),
    );
    // These are reading suggestions. A byline, residence or agency address never maps a case.
    const cleanHay = hay.replace(/\bWest Virginia\b/gi, "West_Virginia");
    const named = Object.keys(states).filter((k) => {
      if (k === "WV") return /\bWest Virginia\b/i.test(hay);
      if (k === "WA") return /\bWashington (state|State)\b/.test(hay);
      if (k === "DC") return /\bDistrict of Columbia\b|\bWashington,? D\.?C\.?\b/i.test(hay);
      if (k === "GA" && /\b(Tbilisi|Georgian Dream|South Ossetia|Republic of Georgia)\b/i.test(hay))
        return false;
      return statePatterns[k].test(cleanHay);
    });
    const topic = tags.find(([, p]) => p.test(hay))?.[0] || drugTopic(hay);
    if (!aliases.length && (!topic || !named.some((s) => region.includes(s)))) return null;
    return { topic: topic || "Case follow-up", states: named, cases: aliases.map((c) => c.id) };
  }
  return {
    states,
    regions,
    topics,
    stages,
    bases,
    distinct,
    canonical,
    validDate,
    parseStates,
    places,
    lastSource,
    lastStep,
    related,
    visible,
    applyAddition,
    hints,
  };
});
