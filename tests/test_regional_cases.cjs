const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const { join } = require("node:path");
const desk = join(__dirname, "../worldwatch/east-coast");
const R = require(join(desk, "model.js"));
const window = {};
vm.runInNewContext(fs.readFileSync(join(desk, "records.js"), "utf8"), { window });
const cases = JSON.parse(JSON.stringify(window.caseRegister));
const home = R.regions.east.states;
const seed = cases.find((c) => c.id === "cedar-rapids");
assert(R.visible(cases, { region: home, state: "IA" }).some((c) => c.id === seed.id));

const follow = {
  ...seed.records[0],
  url: "https://example.org/follow-up",
  stage: "Case update",
  venue: "CO",
  identity: seed.reference,
  places: [
    { states: ["NE"], role: "Reported activity", basis: "Court record", note: "Synthetic continuation." },
  ],
};
const updated = R.applyAddition(cases, { caseId: seed.id, record: follow });
const later = R.applyAddition(updated, {
  caseId: seed.id,
  record: {
    ...follow,
    url: "https://example.org/next",
    places: [{ ...follow.places[0], states: ["KS"] }],
  },
});
const same = R.visible(later, { region: ["GA"], state: "KS" })[0];
assert.equal(later.length, cases.length);
assert.deepEqual(R.places(same).sort(), ["GA", "IA", "KS", "NE"]);
assert(!R.places(seed).includes("NE"));
assert.equal(R.lastStep(same).stage, "Sentenced");
assert.throws(
  () =>
    R.applyAddition(updated, {
      caseId: seed.id,
      record: {
        ...follow,
        url: follow.url + "?utm_source=wire#copy",
      },
    }),
  /already attached/,
);
assert.throws(
  () => R.applyAddition(cases, { caseId: seed.id, record: { ...follow, identity: "" } }),
  /docket/,
);
assert.throws(
  () =>
    R.applyAddition(cases, {
      caseId: "separate",
      record: { ...follow, venue: "FL" },
      newCase: {
        title: "Another case",
        reference: "Separate docket",
        topic: "Other",
        summary: "Different proceeding.",
      },
    }),
  /East Coast/,
);
assert.equal(R.hints({ title: "West Virginia fentanyl distribution case" }, cases, home), null);
assert.equal(R.hints({ title: "Florida sexual exploitation indictment" }, cases, home), null);
assert.equal(R.hints({ title: "Virginia fentanyl possession case" }, cases, home).topic, "Other drug case");
assert.equal(
  R.canonical("https://justice.gov/news/record"),
  R.canonical("https://www.justice.gov/news/record/"),
);
assert(
  R.hints({ title: "Iowa court update", case_refs: ["1:24-cr-29"] }, cases, home).cases.includes(seed.id),
);
assert(
  R.visible(cases, { region: home, topic: "Human trafficking" }).some((c) => c.topic === "Labor trafficking"),
);
console.log(
  "Regional case tests passed: inland continuations, venue, allegations, canonical links and reviewed identity",
);
