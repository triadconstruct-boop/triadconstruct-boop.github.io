(() => {
  "use strict";
  const R = window.Regional;
  const $ = (id) => document.getElementById(id);
  const esc = (value) =>
    String(value ?? "").replace(
      /[&<>"']/g,
      (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
    );
  const link = (url, label) =>
    R.canonical(url)
      ? '<a href="' +
        esc(R.canonical(url)) +
        '" target="_blank" rel="noopener noreferrer">' +
        esc(label) +
        "</a>"
      : esc(label);
  const opt = (value, label) => '<option value="' + esc(value) + '">' + esc(label) + "</option>";
  const format = (date) =>
    new Intl.DateTimeFormat("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      timeZone: "UTC",
    }).format(new Date(date.slice(0, 10) + "T12:00:00Z"));
  const isoToday = () => {
    const d = new Date();
    return [
      d.getFullYear(),
      String(d.getMonth() + 1).padStart(2, "0"),
      String(d.getDate()).padStart(2, "0"),
    ].join("-");
  };
  const casesKey = "worldwatch.east.records.v1",
    inboxKey = "worldwatch.east.inbox.v1";
  let catalog = window.caseRegister,
    selected = "",
    mapMode = "region",
    activePage = "desk",
    lastListFocus = "",
    busy = false;
  let feeds = {},
    candidates = [],
    cacheNotice = "",
    storageBlocked = false,
    nextInboxCheck = 0,
    inboxTimer;
  const hourMs = 60 * 60 * 1000;
  const form = $("recordForm"),
    field = (name) => form.elements.namedItem(name);
  const stateOptions = Object.entries(R.states)
    .sort((a, b) => a[1].localeCompare(b[1]))
    .map(([s, n]) => opt(s, n + " (" + s + ")"))
    .join("");
  $("state").innerHTML = opt("", "All states & DC") + stateOptions;
  field("venue").innerHTML = opt("", "Select if applicable") + stateOptions;
  $("region").innerHTML = Object.entries(R.regions)
    .map(([k, v]) => opt(k, v.name))
    .join("");
  field("caseTopic").innerHTML = R.topics.map((t) => opt(t, t)).join("");
  field("stage").innerHTML = R.stages.map((t) => opt(t, t)).join("");
  function read(key, fallback) {
    const raw = localStorage.getItem(key);
    return raw === null ? fallback : JSON.parse(raw);
  }
  function rebuild() {
    try {
      const ops = read(casesKey, []);
      if (!Array.isArray(ops)) throw Error("Invalid local record list");
      catalog = ops.reduce(R.applyAddition, window.caseRegister);
      storageBlocked = false;
      $("storageNote").textContent = "Your additions are saved in this browser.";
    } catch {
      storageBlocked = true;
      $("storageNote").textContent = "Local records could not be read. The published register is available.";
    }
  }
  rebuild();
  try {
    feeds = read(inboxKey, {}) || {};
  } catch {
    feeds = {};
  }
  const region = () => R.regions[$("region").value];
  const visible = () =>
    R.visible(catalog, {
      region: region().states,
      topic: $("topic").value,
      reach: $("reach").value,
      state: $("state").value,
      query: $("query").value,
    });
  const featured = () => catalog.find((c) => c.id === selected);
  const tagline = {
    east: "A regional register for public cases and their connections across state lines.",
    north: "Follow cases with a documented link to coastal New England.",
    middle: "Follow cases with a documented link to the Mid-Atlantic states or DC.",
    south: "Follow cases with a documented link from Virginia through Florida.",
    gafl: "Follow Georgia and Florida cases wherever the public record leads.",
  };
  function resetFilters() {
    ["query", "topic", "state", "reach"].forEach((k) => ($(k).value = ""));
    selected = "";
    render();
  }
  function shortFootprint(c) {
    const all = R.places(c),
      home = all.filter((s) => region().states.includes(s)),
      outside = all.filter((s) => !region().states.includes(s));
    return (
      '<span class="casegeo">' +
      esc(home.join(" · ")) +
      (outside.length ? ' <span class="inland">/ ' + esc(outside.join(" · ")) + "</span>" : "") +
      "</span>"
    );
  }
  function renderRows(rows) {
    $("resultCount").textContent = rows.length + " " + (rows.length === 1 ? "case" : "cases");
    $("caseList").innerHTML = rows.length
      ? rows
          .map((c) => {
            const r = R.lastSource(c),
              step = R.lastStep(c).stage;
            return (
              '<button class="caserow ' +
              (selected === c.id ? "selected" : "") +
              '" type="button" data-case="' +
              esc(c.id) +
              '" aria-controls="detail" aria-expanded="' +
              (selected === c.id) +
              '"><span class="rowmeta"><span>' +
              esc(c.topic) +
              '</span><time datetime="' +
              esc(r.date) +
              '">' +
              esc(format(r.date)) +
              '</time></span><span class="rowtitle">' +
              esc(c.title) +
              '</span><span class="rowfoot">' +
              shortFootprint(c) +
              '<span class="tag ' +
              (["Indicted", "Charged"].includes(step) ? "warn" : "") +
              '">' +
              esc(step) +
              "</span></span></button>"
            );
          })
          .join("")
      : '<div class="empty">No cases match this view.<button class="textbtn" data-clear type="button">Clear filters</button></div>';
  }
  const labelShift = {
    FL: [9, 2],
    NY: [5, 1],
    VA: [16, 0],
    NC: [7, 3],
    MD: [-2, 2],
    TX: [3, 9],
    MI: [13, 16],
    WI: [0, 7],
    LA: [-3, 1],
    ID: [1, 17],
    MN: [-3, 2],
    KY: [8, 4],
    NH: [-1, 10],
    ME: [4, -5],
    MA: [-10, -1],
  };
  function drawMap(rows) {
    const c = featured(),
      subjects = c ? [c] : rows,
      home = region().states;
    const evidence = new Map();
    subjects.forEach((file) =>
      file.records.forEach((r) =>
        r.places.forEach((p) =>
          p.states.forEach((s) => {
            if (!evidence.has(s)) evidence.set(s, []);
            evidence.get(s).push({ id: file.id, basis: p.basis });
          }),
        ),
      ),
    );
    const involved = [...evidence.keys()],
      shapes = window.stateShapes;
    const fitIds = (c ? involved : R.distinct([...home, ...involved])).filter((s) => shapes[s]);
    let box = "0 0 822 497";
    if (mapMode === "region" && fitIds.length) {
      const b = fitIds.map((s) => shapes[s].bounds);
      const x1 = Math.min(...b.map((v) => v[0])),
        y1 = Math.min(...b.map((v) => v[1])),
        x2 = Math.max(...b.map((v) => v[2])),
        y2 = Math.max(...b.map((v) => v[3]));
      const w = Math.max(x2 - x1 + 44, 154),
        h = Math.max(y2 - y1 + 44, 111);
      box = [(x1 + x2 - w) / 2, (y1 + y2 - h) / 2, w, h].join(" ");
    }
    $("atlasMap").setAttribute("viewBox", box);
    $("mapRegion").setAttribute("aria-pressed", String(mapMode === "region"));
    $("mapNation").setAttribute("aria-pressed", String(mapMode === "nation"));
    $("atlasTitle").textContent = c ? "Selected case footprint" : "Case footprint";
    const title = c ? c.title + " · case states" : "Cases in " + region().name;
    let svg =
      '<title id="mapLabel">' +
      esc(title) +
      '</title><defs><pattern id="hatch" patternUnits="userSpaceOnUse" width="5" height="5" patternTransform="rotate(38)"><path d="M0 0V5" fill="none" stroke="#ffe7d5" stroke-width="1.2"/></pattern></defs>';
    const labels = [];
    Object.entries(shapes).forEach(([s, g]) => {
      const links = evidence.get(s) || [],
        count = new Set(links.map((x) => x.id)).size;
      const cls = links.length ? (home.includes(s) ? "anchor" : "link") : home.includes(s) ? "home" : "";
      const tip = R.states[s] + " · " + count + " " + (count === 1 ? "case" : "cases") + " in view";
      svg +=
        '<path data-state="' +
        s +
        '" class="state-shape ' +
        cls +
        ($("state").value === s ? " pinned" : "") +
        '" d="' +
        g.path +
        '"><title>' +
        esc(tip) +
        "</title></path>";
      if (links.length && links.every((x) => x.basis === "Charging allegation"))
        svg += '<path pointer-events="none" fill="url(#hatch)" d="' + g.path + '"/>';
      if (!links.length) return;
      const [a, b, d, e] = g.bounds,
        [dx, dy] = labelShift[s] || [0, 0];
      if (d - a > 30 && e - b > 22 && !["MD", "NJ", "MA", "NH"].includes(s))
        labels.push(
          '<text aria-hidden="true" class="state-code" x="' +
            ((a + d) / 2 + dx) +
            '" y="' +
            ((b + e) / 2 + dy) +
            '">' +
            s +
            "</text>",
        );
    });
    $("atlasMap").innerHTML = svg + labels.join("");
    $("mapHover").textContent = $("state").value
      ? "Filter · " + R.states[$("state").value]
      : "Select a state to filter the register";
    $("nCases").textContent = subjects.length;
    $("nStates").textContent = involved.length;
    $("nOutside").textContent = involved.filter((s) => !home.includes(s)).length;
  }
  function renderDetail() {
    const c = featured();
    $("detail").hidden = !c;
    if (!c) return;
    const refs = [...c.records].sort((a, b) => b.date.localeCompare(a.date));
    const footprint = refs
      .flatMap((r) =>
        r.places.map((p) => {
          const states = p.states.map((s) => R.states[s]).join(", ");
          return (
            '<article class="entry"><div class="entrytop"><strong>' +
            esc(states) +
            '</strong><span class="tag ' +
            (p.basis === "Charging allegation" ? "warn" : "") +
            '">' +
            esc(p.basis) +
            "</span></div><p><b>" +
            esc(p.role) +
            ".</b> " +
            esc(p.note) +
            "</p>" +
            link(r.url, "Source · " + format(r.date)) +
            "</article>"
          );
        }),
      )
      .join("");
    const timeline = refs
      .map(
        (r) =>
          '<article class="entry"><div class="entrytop"><strong>' +
          esc(r.stage) +
          '</strong><span class="citeby">' +
          esc(format(r.eventDate || r.date)) +
          (r.eventDate ? " · event" : " · release") +
          "</span></div><p>" +
          esc(r.note) +
          "</p>" +
          (r.identity ? '<p class="citeby">Case match · ' + esc(r.identity) + "</p>" : "") +
          '<p class="citeby">' +
          esc(r.publisher) +
          (r.venue ? " · Venue: " + esc(R.states[r.venue]) : "") +
          "</p>" +
          link(r.url, r.title + " · " + format(r.date)) +
          "</article>",
      )
      .join("");
    $("detail").innerHTML =
      '<div class="detailhead"><div><div class="micro">' +
      esc(c.topic) +
      "</div><h2>" +
      esc(c.title) +
      '</h2><p class="folderref">' +
      esc(c.reference) +
      "</p><p>" +
      esc(c.summary) +
      '</p></div><div class="controls"><button class="action" data-extend type="button">Add follow-up</button><button class="close" data-close-detail type="button" aria-label="Close case">×</button></div></div><div class="detailbody"><div class="detailcol"><h3>State connections</h3>' +
      footprint +
      '</div><div class="detailcol"><h3>Source history</h3>' +
      timeline +
      "</div></div>";
  }
  function render() {
    const rows = visible();
    if (!rows.some((c) => c.id === selected)) selected = "";
    $("deskName").textContent = region().name;
    document.title = region().name + " · WorldWatch";
    $("subtitle").textContent = tagline[$("region").value];
    $("clear").hidden = !["query", "topic", "state", "reach"].some((k) => $(k).value);
    $("scopeText").textContent =
      region().name +
      " opens cases with sourced conduct in " +
      region()
        .states.map((s) => R.states[s])
        .join(", ") +
      ". Follow-ups can come from any U.S. jurisdiction.";
    renderRows(rows);
    drawMap(rows);
    renderDetail();
    if (activePage === "sources") renderInbox();
  }
  function selectCase(id, scroll = true) {
    selected = id;
    lastListFocus = id;
    render();
    if (scroll && featured()) $("detail").focus();
  }
  function toggleState(s) {
    $("state").value = $("state").value === s ? "" : s;
    selected = "";
    render();
  }
  $("atlasMap").addEventListener("click", (e) => {
    const s = e.target.closest("[data-state]")?.dataset.state;
    if (s) toggleState(s);
  });
  $("atlasMap").addEventListener("pointerover", (e) => {
    const p = e.target.closest("[data-state]");
    if (p) $("mapHover").textContent = p.querySelector("title").textContent;
  });
  $("atlasMap").addEventListener("pointerleave", () => {
    $("mapHover").textContent = $("state").value
      ? "Filter · " + R.states[$("state").value]
      : "Select a state to filter the register";
  });
  $("mapRegion").onclick = () => {
    mapMode = "region";
    drawMap(visible());
  };
  $("mapNation").onclick = () => {
    mapMode = "nation";
    drawMap(visible());
  };
  $("caseList").onclick = (e) => {
    const b = e.target.closest("[data-case]");
    if (b) selectCase(b.dataset.case);
    else if (e.target.closest("[data-clear]")) resetFilters();
  };
  $("detail").onclick = (e) => {
    if (e.target.closest("[data-extend]")) openEditor(selected);
    if (e.target.closest("[data-close-detail]")) {
      selected = "";
      render();
      document.querySelector('[data-case="' + CSS.escape(lastListFocus) + '"]')?.focus();
    }
  };
  ["region", "state", "reach", "topic"].forEach((k) =>
    $(k).addEventListener("change", () => {
      selected = "";
      render();
    }),
  );
  $("query").oninput = () => {
    selected = "";
    render();
  };
  $("clear").onclick = resetFilters;
  function page(name) {
    activePage = name;
    const desk = name === "desk";
    $("casePage").hidden = !desk;
    $("sourcePage").hidden = desk;
    for (const [id, on] of [
      ["deskTab", desk],
      ["sourcesTab", !desk],
    ]) {
      const b = $(id);
      b.classList.toggle("current", on);
      if (on) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    }
    render();
    checkInboxIfDue();
  }
  $("deskTab").onclick = () => page("desk");
  $("sourcesTab").onclick = () => page("sources");
  const startingLeads = [
    {
      title: "Jacksonville fentanyl sentencing",
      source: "U.S. Attorney · Middle District of Florida",
      published: "2026-12-09",
      topic: "Drug trafficking",
      states: ["FL", "GA"],
      cases: [],
      url: "https://www.justice.gov/usao-mdfl/pr/drug-trafficker-who-orchestrated-drug-deals-prison-sentenced-over-17-additional-years",
      summary:
        "The release identifies a Florida court, Georgia investigators and an earlier Texas conviction. Check which states the record ties to conduct in the current case.",
    },
    {
      title: "Brooklyn interstate trafficking indictment",
      source: "U.S. Attorney · Eastern District of New York",
      published: "2026-09-18",
      topic: "Sex trafficking",
      states: ["NY"],
      cases: [],
      url: "https://www.justice.gov/usao-edny/pr/brooklyn-man-charged-sex-trafficking-interstate-prostitution-and-promotion-0",
      summary:
        "The charging release names New York and leaves the other state unnamed. Pennsylvania Avenue is a Brooklyn street.",
    },
    {
      title: "Southern Georgia farm labor prosecution",
      source: "U.S. Attorney · Southern District of Georgia",
      published: "2026-06-12",
      topic: "Labor trafficking",
      states: ["GA", "FL", "TX"],
      cases: [],
      url: "https://www.justice.gov/usao-sdga/pr/three-defendants-associated-human-trafficking-operation-sentenced-federal-prison",
      summary:
        "The district lists conduct in multiple Georgia districts, Florida and Texas. The release identifies its own defendants and proceedings.",
    },
  ];
  const providers = [
    { id: "doj", label: "DOJ national releases", url: "../../data/regional-us-releases.json" },
    { id: "yy", label: "Y&Y observations", url: "../../data/live-events.json" },
  ];
  const plain = (value) =>
    String(value || "")
      .replace(/<[^>]*>/g, " ")
      .replace(/&(?:nbsp|#160);/gi, " ")
      .replace(/&amp;/g, "&")
      .replace(/&quot;/g, '"')
      .replace(/&#0?39;|&apos;/g, "'")
      .replace(/\s+/g, " ")
      .trim();
  function publicDate(value) {
    const str = String(value || "");
    if (R.validDate(str.slice(0, 10))) return str.slice(0, 10);
    if (!/^\d{9,11}$/.test(str)) return "";
    const d = new Date(Number(str) * 1000);
    return Number.isFinite(d.getTime()) ? d.toISOString().slice(0, 10) : "";
  }
  async function checkProvider(provider) {
    const control = new AbortController(),
      timeout = setTimeout(() => control.abort(), 14000);
    const now = new Date().toISOString(),
      old = feeds[provider.id] || {};
    try {
      const res = await fetch(provider.url, {
        signal: control.signal,
        cache: "no-store",
        credentials: "same-origin",
      });
      if (!res.ok) throw Error("HTTP " + res.status);
      const body = await res.json(),
        national = provider.id === "doj",
        list = body.events;
      if (!Array.isArray(list)) throw Error("Unexpected feed response");
      const byUrl = new Map((Array.isArray(old.items) ? old.items : []).map((i) => [R.canonical(i.url), i]));
      let matched = 0;
      for (const item of list) {
        const title = plain(item.title),
          url = R.canonical(item.url),
          date = publicDate(item.published);
        if (!url || !title || !date) continue;
        const full = plain(item.summary);
        const match = R.hints(
          { title, summary: full, case_refs: item.case_refs },
          catalog,
          R.regions.east.states,
        );
        if (!match) continue;
        matched++;
        byUrl.set(url, {
          url,
          title,
          published: date,
          source: String(item.source || provider.label),
          summary: full.slice(0, 430) + (full.length > 430 ? "…" : ""),
          ...match,
        });
      }
      const collected = national ? body.last_success : (Object.hasOwn(body, "last_live_poll") ? body.last_live_poll : body.generated_at);
      feeds[provider.id] = {
        checked: now,
        lastGood: collected || null,
        items: [...byUrl.values()],
        scanned: list.length,
        matched,
        edition: national ? body.latest_release : "",
        upstream: national ? body.status : "ok",
        attempt: body.last_attempt || "",
        lastNew: national ? body.last_new_release_at || "" : "",
        newUrls: national ? body.new_release_urls : null,
        overdueMinutes: national ? body.overdue_after_minutes || 120 : 75,
        channel: body.channel || "",
      };
    } catch (error) {
      const why =
        error.name === "AbortError"
          ? "timed out"
          : error.message.startsWith("HTTP ") || error.message === "Unexpected feed response"
            ? error.message
            : "unavailable from this browser";
      feeds[provider.id] = { ...old, checked: now, error: why };
    } finally {
      clearTimeout(timeout);
    }
  }
  const checkTime = (stamp) =>
    new Date(stamp).toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  function renderInbox() {
    const files = catalog.filter((c) => R.related(c, region().states)),
      fileIds = new Set(files.map((c) => c.id));
    const attached = new Set(catalog.flatMap((c) => c.records.map((r) => R.canonical(r.url))));
    const items = [
      ...startingLeads,
      ...providers.flatMap((p) => (Array.isArray(feeds[p.id]?.items) ? feeds[p.id].items : [])),
    ];
    const byUrl = new Map(
      items
        .filter(
          (i) =>
            i &&
            Array.isArray(i.states) &&
            Array.isArray(i.cases) &&
            !attached.has(R.canonical(i.url)) &&
            (i.states.some((s) => region().states.includes(s)) || i.cases.some((id) => fileIds.has(id))),
        )
        .map((i) => [R.canonical(i.url), i]),
    );
    candidates = [...byUrl.values()].sort((a, b) => b.published.localeCompare(a.published));
    $("refresh").disabled = busy;
    $("refresh").textContent = busy ? "Reading…" : "Refresh inbox";
    $("feedStatus").textContent =
      (busy ? "Checking public feeds. " : "") +
      candidates.length +
      " source " +
      (candidates.length === 1 ? "record" : "records") +
      " for review. State mentions enter the map after case review.";
    $("feedHealth").innerHTML =
      providers
        .map((p) => {
          const s = feeds[p.id];
          let status = "Waiting for a published snapshot";
          if (s?.error)
            status =
              s.error +
              " · read attempted " +
              checkTime(s.checked) +
              (s.lastGood ? " · last collection " + checkTime(s.lastGood) : "");
          else if (s?.upstream === "awaiting_first_poll") status = "Awaiting the first engine poll";
          else if (s?.upstream === "unavailable")
            status =
              "Publisher unavailable at " +
              (s.attempt ? checkTime(s.attempt) : "last poll") +
              (s.lastGood ? " · retained " + checkTime(s.lastGood) : " · no successful poll yet");
          else if (s?.lastGood)
            status =
              (s.upstream === "stale" ? "Stale publication dates · " : "") +
              s.scanned +
              " items checked · " +
              s.matched +
              " matches · collected " +
              checkTime(s.lastGood) +
              (s.edition ? " · newest release " + checkTime(s.edition) : "") +
              (s.channel ? " · " + s.channel : "");
          const minutes = s?.lastGood ? (Date.now() - new Date(s.lastGood).getTime()) / 60000 : NaN;
          const overdue = !Number.isFinite(minutes) || minutes < 0 || minutes > (s?.overdueMinutes || (p.id === "doj" ? 120 : 75));
          if (s?.attempt) status += " · attempted " + checkTime(s.attempt);
          if (s?.newUrls != null) status += " · new URLs: " + s.newUrls;
          if (s?.lastNew) status += " · last new URL " + checkTime(s.lastNew);
          if (overdue) status = "COLLECTION OVERDUE / UNVERIFIED · " + status;
          return '<div class="health"' + (overdue ? ' style="color:#ffc075"' : '') + '>' + esc(p.label) + " · " + esc(status) + "</div>";
        })
        .join("") + (cacheNotice ? '<div class="health">' + esc(cacheNotice) + "</div>" : "");
    $("leadList").innerHTML = candidates.length
      ? candidates
          .map((i, idx) => {
            const matches = i.cases.map((id) => catalog.find((c) => c.id === id)?.title).filter(Boolean);
            return (
              '<article class="sourcecard"><div class="rowmeta"><span>' +
              esc(i.topic) +
              "</span><time>" +
              esc(format(i.published)) +
              "</time></div><h3>" +
              esc(i.title) +
              '</h3><div class="citeby">' +
              esc(i.source) +
              "</div><p>" +
              esc(i.summary) +
              "</p>" +
              (matches.length
                ? '<p class="citeby">Possible case match · ' + esc(matches.join(", ")) + "</p>"
                : "") +
              '<div class="leadlinks">' +
              link(i.url, "Open source") +
              '<button type="button" class="textbtn" data-review="' +
              idx +
              '">Review record</button></div></article>'
            );
          })
          .join("")
      : '<p class="empty">No leads in this view. The source directory covers every federal district.</p>';
  }
  function checkInboxIfDue() {
    if (activePage === "sources" && !document.hidden && Date.now() >= nextInboxCheck) refreshInbox();
  }
  document.addEventListener("visibilitychange", checkInboxIfDue);
  async function refreshInbox() {
    if (busy) return;
    busy = true;
    nextInboxCheck = Date.now() + hourMs;
    clearTimeout(inboxTimer);
    inboxTimer = setTimeout(checkInboxIfDue, hourMs);
    renderInbox();
    try {
      await Promise.all(providers.map(checkProvider));
      try {
        localStorage.setItem(inboxKey, JSON.stringify(feeds));
        cacheNotice = "";
      } catch {
        cacheNotice = "Feed results are available for this session.";
      }
    } finally {
      busy = false;
      renderInbox();
    }
  }
  $("refresh").onclick = refreshInbox;
  $("leadList").onclick = (e) => {
    const button = e.target.closest("[data-review]");
    if (!button) return;
    const lead = candidates[Number(button.dataset.review)];
    openEditor(lead.cases.length === 1 ? lead.cases[0] : "", lead);
  };
  function addPlaceRow() {
    const node = document.createElement("div");
    node.className = "placerow";
    node.innerHTML =
      '<div class="pair"><label>States or DC<input class="placeStates" maxlength="500" placeholder="Georgia, Iowa"></label><label>Role in this case<input class="placeRole" maxlength="160" placeholder="e.g. Recruitment, supply, distribution"></label></div><label>Evidence basis<select class="placeBasis">' +
      R.bases.map((t) => opt(t, t)).join("") +
      '</select></label><label>Where does the source place this activity?<input class="placeNote" maxlength="1600" placeholder="Brief attributed detail or passage reference"></label><button type="button" class="textbtn removeRole">Remove role</button>';
    $("placeRows").appendChild(node);
  }
  function targetFields() {
    const fresh = !field("target").value;
    $("newFields").hidden = !fresh;
    $("identityField").hidden = fresh;
    field("caseTitle").required = fresh;
    field("reference").required = fresh;
    field("identity").required = !fresh;
    $("formTitle").textContent = fresh ? "Add a case" : "Add a follow-up";
  }
  function openEditor(id = "", lead = null) {
    form.reset();
    $("formError").textContent = "";
    $("placeRows").replaceChildren();
    field("target").innerHTML =
      opt("", "New regional case") + catalog.map((c) => opt(c.id, c.title)).join("");
    field("target").value = id;
    targetFields();
    field("date").value = isoToday();
    if (!id) addPlaceRow();
    if (lead) {
      field("url").value = lead.url;
      field("date").value = lead.published;
      field("sourceTitle").value = lead.title;
      field("publisher").value = lead.source;
      field("caseTopic").value = R.topics.includes(lead.topic) ? lead.topic : "Other";
    }
    $("editor").showModal();
  }
  $("newCase").onclick = () => openEditor();
  field("target").onchange = () => {
    targetFields();
    if (!field("target").value && !$("placeRows").children.length) addPlaceRow();
  };
  $("addRole").onclick = addPlaceRow;
  $("placeRows").onclick = (e) => {
    if (e.target.classList.contains("removeRole")) e.target.closest(".placerow").remove();
  };
  $("cancel").onclick = $("cancelX").onclick = () => $("editor").close();
  async function saveRecord(op) {
    const save = () => {
      if (storageBlocked) throw Error("Local storage is unavailable. Enable browser storage to save a case.");
      const current = read(casesKey, []);
      const base = current.reduce(R.applyAddition, window.caseRegister),
        next = R.applyAddition(base, op);
      localStorage.setItem(casesKey, JSON.stringify([...current, op]));
      catalog = next;
    };
    if (navigator.locks) await navigator.locks.request(casesKey, save);
    else save();
  }
  form.onsubmit = async (e) => {
    e.preventDefault();
    const submit = form.querySelector('[type="submit"]');
    if (submit.disabled) return;
    submit.disabled = true;
    try {
      const val = (n) => field(n).value.trim(),
        target = val("target");
      if (val("eventDate") && val("eventDate") > val("date"))
        throw Error("The recorded event must be on or before its publication date.");
      if (val("date") > isoToday()) throw Error("Use the publication date of an available source.");
      const groups = [...$("placeRows").children].flatMap((node) => {
        const v = (cls) => node.querySelector("." + cls).value.trim();
        if (!v("placeStates") && !v("placeRole") && !v("placeNote")) return [];
        return [
          {
            states: R.parseStates(v("placeStates")),
            role: v("placeRole"),
            basis: v("placeBasis"),
            note: v("placeNote"),
          },
        ];
      });
      const record = {
        title: val("sourceTitle"),
        publisher: val("publisher"),
        date: val("date"),
        eventDate: val("eventDate"),
        stage: val("stage"),
        url: val("url"),
        venue: val("venue"),
        note: val("note"),
        identity: val("identity"),
        places: groups,
      };
      const op = { caseId: target || "case-" + crypto.randomUUID(), record };
      if (!target)
        op.newCase = {
          title: val("caseTitle"),
          topic: val("caseTopic"),
          reference: val("reference"),
          summary: val("note"),
        };
      await saveRecord(op);
      $("editor").close();
      page("desk");
      $("region").value = "east";
      resetFilters();
      selectCase(op.caseId);
    } catch (error) {
      $("formError").textContent =
        error.name === "QuotaExceededError"
          ? "Browser storage is full. The record was not saved."
          : error.message;
    } finally {
      submit.disabled = false;
    }
  };
  window.addEventListener("storage", (event) => {
    if (event.key === casesKey || event.key === null) {
      rebuild();
      render();
    }
    if (event.key === inboxKey && !busy) {
      try {
        feeds = read(inboxKey, {}) || {};
        if (activePage === "sources") renderInbox();
      } catch {
        /* Keep the last readable inbox. */
      }
    }
  });
  render();
})();
