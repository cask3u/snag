"use strict";
const TABS = { deal: "Deals", free: "Free", giveaway: "Giveaways", instore: "In-person", search: "Search" };
const SORTS = {
  deal: [["new", "Newest"], ["saved", "Most money saved"], ["percent", "Biggest %"], ["low", "Cheapest"], ["old", "Oldest"]],
  free: [["new", "Newest"], ["value", "Highest value"], ["ending", "Ending soon"], ["old", "Oldest"]],
  giveaway: [["new", "Newest"], ["value", "Highest value"], ["ending", "Ending soon"], ["old", "Oldest"]],
  instore: [["new", "Newest"], ["ending", "Ending soon"], ["old", "Oldest"]],
};
// [key, label, test]
const FILTERS = {
  deal: [
    ["coupon", "Has a coupon code", (i) => i.code],
    ["open", "No code or membership", (i) => !i.code && !i.needs.length],
    ["firm", "No estimated prices", (i) => !i.basis.startsWith("estimated")],
    ["abroad", "Include Canada sites", null],
  ],
  free: [
    ["full", "Totally free only", (i) => i.freeType === "free"],
    ["shipping", "Just pay shipping only", (i) => i.freeType === "shipping"],
    ["cashback", "Free after cashback only", (i) => i.freeType === "cashback"],
    ["open", "No sign-up or app", (i) => !i.needs.length],
    ["abroad", "Include UK and Canada sites", null],
  ],
  giveaway: [
    ["legit", "Verified sponsor", (i) => i.verified],
    ["rules", "Has official rules", (i) => i.verified || i.rules],
    ["easy", "Easy entry", (i) => i.easy],
    ["valued", "Value listed", (i) => i.value != null],
    ["gleam", "Gleam only", (i) => (i.flags || []).includes("Gleam")],
  ],
  instore: [["penny", "Penny items only", (i) => (i.flags || []).includes("Penny item")]],
};
const SEGMENTS = { all: "All", coupon: "Coupons", saved: "Saved", hidden: "Hidden", watch: "Watchlist" };
const KINDS = { deal: "Deals", coupon: "Coupons", free: "Free", giveaway: "Giveaways", instore: "In-person" };
const ICONS = {
  heart: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 20s-8-4.9-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 9c0 6.1-8 11-8 11z"/></svg>',
  hide: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 3l18 18M10.6 5.1A10 10 0 0 1 12 5c6 0 10 7 10 7a17 17 0 0 1-3.2 3.9M6.6 6.6A17 17 0 0 0 2 12s4 7 10 7a10 10 0 0 0 5.4-1.6M9.9 9.9a3 3 0 0 0 4.2 4.2"/></svg>',
  show: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7-10-7-10-7z"/><circle cx="12" cy="12" r="3"/></svg>',
};

// Storage can be blocked (private mode), so never let it break the app.
const load = (key, fallback) => { try { return JSON.parse(localStorage.getItem("snag." + key)) ?? fallback; } catch { return fallback; } };
const save = (key, value) => { try { localStorage.setItem("snag." + key, JSON.stringify(value)); } catch { /* fine */ } };

// Games start out excluded so they don't bury everything else.
const state = { tab: "deal", seg: "all", sort: {}, min: 40, on: {}, cats: { deal: { Games: "no" }, free: { Games: "no" } }, ...load("view2", {}) };
let query = "";
let limit = 60;
const kept = load("saved", {});
const hidden = load("hidden", {});
let watch = load("watch", []);
const lastVisit = load("visit", null);
let data = { items: [], sources: [], updated: null };

const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text != null) node.textContent = text;
  return node;
};
const button = (cls, text, onClick) => { const b = el("button", cls, text); b.type = "button"; b.onclick = onClick; return b; };
const outLink = (cls, text, href) => {
  const a = el("a", cls, text);
  Object.assign(a, { href: /^https?:\/\//.test(href) ? href : "#", target: "_blank", rel: "noopener noreferrer" });
  return a;
};
const usd = (n) => "$" + Number(n).toLocaleString("en-US", { minimumFractionDigits: n % 1 ? 2 : 0, maximumFractionDigits: 2 });
const ago = (iso) => {
  const mins = Math.max(0, (Date.now() - new Date(iso)) / 60000);
  if (mins < 60) return Math.round(mins) + "m ago";
  if (mins < 1440) return Math.round(mins / 60) + "h ago";
  return Math.round(mins / 1440) + "d ago";
};
const changed = () => { limit = 60; save("view2", state); render(); };
const haystack = (i) => [i.name, i.brand, i.category, i.source, i.code].join(" ").toLowerCase();
const matches = (i, text) => text.toLowerCase().split(/\s+/).filter(Boolean).every((w) => haystack(i).includes(w));
const shown = () => data.items.filter((i) => !hidden[i.id]);
const watched = () => shown().filter((i) => watch.some((term) => matches(i, term)));

function icon(kind, label, pressed, onClick) {
  const b = button("icon " + kind, null, onClick);
  b.innerHTML = ICONS[kind]; // fixed markup from ICONS above, never source data
  b.setAttribute("aria-label", label);
  b.setAttribute("aria-pressed", pressed);
  return b;
}

function tabItems() {
  const tab = state.tab;
  let items = shown().filter((i) => i.tab === tab);
  if (tab === "deal") items = items.filter((i) => i.percent >= state.min);
  for (const [key, , test] of FILTERS[tab]) if (test && state.on[tab + key]) items = items.filter(test);
  if (!state.on[tab + "abroad"]) items = items.filter((i) => !i.region);
  const picks = Object.entries(state.cats[tab] || {});
  const only = picks.filter(([, v]) => v === "only").map(([k]) => k);
  const no = new Set(picks.filter(([, v]) => v === "no").map(([k]) => k));
  items = items.filter((i) => (!only.length || only.includes(i.category)) && !no.has(i.category));
  if (query) items = items.filter((i) => matches(i, query));
  const newest = (a, b) => b.seen.localeCompare(a.seen);
  const by = {
    new: newest,
    old: (a, b) => -newest(a, b),
    saved: (a, b) => b.saved - a.saved,
    percent: (a, b) => b.percent - a.percent || b.saved - a.saved,
    low: (a, b) => a.price - b.price,
    value: (a, b) => (b.value ?? -1) - (a.value ?? -1) || newest(a, b),
    ending: (a, b) => (a.ends || "9999").localeCompare(b.ends || "9999") || newest(a, b),
  };
  return items.sort(by[state.sort[tab] || "new"]);
}

function card(i) {
  const box = el("article", "item");
  const body = el("div", "body");
  const meta = el("div", "meta");
  if (lastVisit && i.seen > lastVisit) meta.append(el("span", "new", "new"));
  if (i.brand) meta.append(el("b", "", i.brand));
  meta.append(el("span", "", [i.category, ago(i.seen)].join(" · ")));
  body.append(meta, outLink("name", i.name, i.url));

  const price = el("div", "price");
  if (i.tab === "deal") {
    price.append(el("strong", "", usd(i.price)), el("s", "", usd(i.was)), el("em", "", `${i.percent}% off · save ${usd(i.saved)}`));
    body.append(price, el("div", "sub", i.basis));
  } else {
    if (i.tab === "free") price.append(el("strong", "", "Free"));
    if (i.price != null) price.append(el("strong", "", usd(i.price)));
    if (i.value != null) price.append(el("em", "", "Worth " + usd(i.value)));
    else if (i.tab === "giveaway") price.append(el("em", "", "Value not listed"));
    body.append(price);
  }
  if (i.upc) body.append(el("div", "sub", "Barcode " + i.upc + " · penny prices are unofficial and vary by store"));

  if (i.code) {
    const row = el("div", "code");
    const copy = button("", "Copy", async () => {
      try { await navigator.clipboard.writeText(i.code); copy.textContent = "Copied"; } catch { copy.textContent = "Press and hold code"; }
    });
    row.append(el("span", "sub", "Coupon"), el("b", "", i.code), copy);
    body.append(row);
  }

  const tags = el("div", "tags");
  if (i.tab === "giveaway") {
    tags.append(el("span", i.verified ? "tag ok" : "tag warn", i.verified ? "Verified sponsor" : "Not verified"));
    if (i.rules) tags.append(el("span", "tag ok", "Has official rules"));
    if (i.easy) tags.append(el("span", "tag ok", "Easy entry"));
    if (!i.direct) tags.append(el("span", "tag", "Link opens a listing page"));
  }
  for (const flag of i.flags || []) tags.append(el("span", "tag warn", flag));
  for (const need of i.needs) if (!need.startsWith("Code ")) tags.append(el("span", "tag", need));
  if (i.tab === "giveaway" && !i.needs.length) tags.append(el("span", "tag", "Check the rules for entry steps"));
  if (i.ends) tags.append(el("span", "tag", "Ends " + new Date(i.ends).toLocaleDateString("en-US", { month: "short", day: "numeric" })));
  if (tags.children.length) body.append(tags);

  const actions = el("div", "actions");
  const go = outLink("go", { deal: "Get deal", free: "Get it", giveaway: "Enter", instore: "Details", coupon: "Open" }[i.tab], i.url);
  const isHidden = !!hidden[i.id];
  actions.append(el("span", "sub", "via " + i.source),
    icon("heart", kept[i.id] ? "Remove from saved" : "Save", !!kept[i.id], () => {
      if (kept[i.id]) delete kept[i.id]; else kept[i.id] = i;
      save("saved", kept); render();
    }),
    icon(isHidden ? "show" : "hide", isHidden ? "Unhide" : "Hide", false, () => {
      if (isHidden) delete hidden[i.id]; else { hidden[i.id] = i; delete kept[i.id]; }
      save("hidden", hidden); save("saved", kept); render();
    }),
    go);
  const top = el("div", "top");
  top.append(body);
  box.append(top, actions);

  if (i.img && /^https:\/\//.test(i.img)) {
    const img = el("img", "pic");
    Object.assign(img, { src: i.img, alt: "", loading: "lazy", referrerPolicy: "no-referrer" });
    img.onerror = () => img.remove();
    top.append(img);
  }
  return box;
}

function openSheet(title, rows, onClear) {
  const sheet = $("sheet");
  const draw = () => {
    const bar = el("div", "sheetBar");
    bar.append(button("link", "Clear all", () => { onClear(); changed(); draw(); }), button("go", "Done", () => sheet.close()));
    sheet.replaceChildren(el("h2", "", title), ...rows(draw), bar);
  };
  draw();
  sheet.showModal();
}

function openCategories() {
  const tab = state.tab;
  state.cats[tab] ||= {};
  const picks = state.cats[tab];
  const names = [...new Set(data.items.filter((i) => i.tab === tab).map((i) => i.category))].sort();
  openSheet("Genres", (draw) => [el("p", "", "\"Only\" shows just those. \"Hide\" removes them. Pick as many as you like."),
    ...names.map((name) => {
      const row = el("div", "option");
      row.append(el("span", "", name));
      for (const [value, label] of [["only", "Only"], ["no", "Hide"]]) {
        const b = button(value, label, () => {
          if (picks[name] === value) delete picks[name]; else picks[name] = value;
          changed(); draw();
        });
        b.setAttribute("aria-pressed", picks[name] === value);
        row.append(b);
      }
      return row;
    })], () => { state.cats[tab] = {}; });
}

function openFilters() {
  const tab = state.tab;
  openSheet("Filters", () => FILTERS[tab].map(([key, label]) => {
    const row = el("label", "option");
    const box = el("input");
    box.type = "checkbox";
    box.checked = !!state.on[tab + key];
    box.onchange = () => { state.on[tab + key] = box.checked; changed(); };
    row.append(el("span", "", label), box);
    return row;
  }), () => { for (const [key] of FILTERS[tab]) delete state.on[tab + key]; });
}

function menu(label, options, value, onPick) {
  const select = el("select");
  select.setAttribute("aria-label", label);
  select.append(...options.map(([v, text]) => new Option(text, v)));
  select.value = value;
  select.onchange = () => { onPick(select.value); changed(); };
  return select;
}

function renderMenus() {
  const tab = state.tab;
  const box = $("menus");
  box.hidden = tab === "search";
  if (box.hidden) return;
  const current = state.cats[tab] || {};
  const catCount = Object.keys(current).filter((c) => data.items.some((i) => i.tab === tab && i.category === c)).length;
  const onCount = FILTERS[tab].filter(([key]) => state.on[tab + key]).length;
  const nodes = [menu("Sort", SORTS[tab], state.sort[tab] || "new", (v) => { state.sort[tab] = v; })];
  if (tab === "deal") nodes.push(menu("Discount", [40, 50, 60, 70, 80, 90].map((n) => [String(n), n + "%+"]), String(state.min), (v) => { state.min = Number(v); }));
  if (tab !== "instore") nodes.push(button(catCount ? "active" : "", "Genres" + (catCount ? ` (${catCount})` : ""), openCategories));
  nodes.push(button(onCount ? "active" : "", "Filters" + (onCount ? ` (${onCount})` : ""), openFilters));
  box.replaceChildren(...nodes);
}

function grouped(list, items) {
  let any = false;
  for (const [kind, label] of Object.entries(KINDS)) {
    const some = items.filter((i) => i.tab === kind);
    if (!some.length) continue;
    any = true;
    list.append(el("h2", "group", `${label} (${some.length})`), ...some.slice(0, limit).map(card));
  }
  return any;
}

function renderSearch(list) {
  const seg = state.seg;
  const empty = (text) => list.append(el("p", "empty", text));
  if (query) {
    const links = el("div", "outside");
    const q = encodeURIComponent(query);
    links.append(el("span", "sub", "Look for more codes:"),
      outLink("", "Google", `https://www.google.com/search?q=${q}+promo+code`),
      outLink("", "Slickdeals", `https://slickdeals.net/newsearch.php?q=${q}+code&searcharea=deals&searchin=first`));
    list.append(links);
  }
  let items;
  if (seg === "saved") items = Object.values(kept);
  else if (seg === "hidden") {
    // Items hidden before this version were stored as a time only.
    items = Object.entries(hidden).map(([id, v]) => (typeof v === "object" ? v : data.items.find((i) => i.id === id))).filter(Boolean);
  } else if (seg === "coupon") items = shown().filter((i) => i.code);
  else if (seg === "watch") {
    const form = el("form", "add");
    const input = el("input");
    input.placeholder = "Add a word, like nike or headphones";
    form.append(input, el("button", "go", "Add"));
    form.onsubmit = (e) => {
      e.preventDefault();
      const term = input.value.trim().toLowerCase();
      if (term && !watch.includes(term)) watch.push(term);
      save("watch", watch); render();
    };
    list.append(form);
    for (const term of watch) list.append(button("chip pill", term + "  ✕", () => { watch = watch.filter((t) => t !== term); save("watch", watch); render(); }));
    items = watched();
  } else {
    if (!query) return empty("Type a brand, store or item. It searches everything, coupons included.");
    items = shown();
  }
  if (query) items = items.filter((i) => matches(i, query));
  items = [...items].sort((a, b) => b.seen.localeCompare(a.seen));

  if (seg === "coupon") {
    // Coupon view lists every item that carries a code, whichever tab it lives on.
    if (items.length) list.append(...items.slice(0, limit).map(card));
    $("more").hidden = items.length <= limit;
  } else if (grouped(list, items)) {
    $("more").hidden = !Object.keys(KINDS).some((k) => items.filter((i) => i.tab === k).length > limit);
  }
  if (!items.length) empty({ saved: "Tap the heart on anything to keep it here.", hidden: "Nothing hidden.", watch: "Nothing on your watchlist matches yet.", coupon: "No coupon codes match.", all: "Nothing matches." }[seg]);
}

function render() {
  const tab = state.tab;
  const news = lastVisit ? watched().filter((i) => i.seen > lastVisit).length : 0;
  $("tabs").replaceChildren(...Object.entries(TABS).map(([key, label]) => {
    const b = button("", label, () => { state.tab = key; query = ""; $("search").value = ""; scrollTo(0, 0); changed(); });
    if (key === tab) b.setAttribute("aria-current", "page");
    if (key === "search" && news) b.append(el("span", "badge", news));
    return b;
  }));
  $("search").placeholder = tab === "search" ? "Search everything, e.g. nike" : "Search " + TABS[tab].toLowerCase();
  $("segments").hidden = tab !== "search";
  $("segments").replaceChildren(...Object.entries(SEGMENTS).map(([key, label]) => {
    const b = button("chip", label, () => { state.seg = key; scrollTo(0, 0); changed(); });
    b.setAttribute("aria-pressed", state.seg === key);
    return b;
  }));
  renderMenus();

  const list = $("list");
  list.replaceChildren();
  $("more").hidden = true;
  if (tab === "search") return renderSearch(list);
  const items = tabItems();
  if (tab === "free") list.append(button("chip pill", "Sample programs and other sites", showPrograms));
  list.append(...items.slice(0, limit).map(card));
  if (!items.length) list.append(el("p", "empty", data.items.length ? "Nothing matches these filters." : "No items yet. The first collection run hasn't finished."));
  $("more").hidden = items.length <= limit;
}

// Places the app can't pull from: sign-up programs have no list to read, the rest wouldn't serve the app.
const PROGRAMS = [["Home Tester Club", "https://www.hometesterclub.com"], ["Influenster", "https://www.influenster.com"],
  ["BzzAgent", "https://www.bzzagent.com"], ["SampleSource", "https://www.samplesource.com"], ["PINCHme", "https://www.pinchme.com"]];
const UNREAD = [["Hip2Save", "https://hip2save.com"], ["GottaDEAL", "https://www.gottadeal.com"], ["cDeals", "https://www.cdeals.com"],
  ["Brad's Deals", "https://www.bradsdeals.com"], ["Contestgirl", "https://www.contestgirl.com"],
  ["Giveaway Frenzy", "https://www.giveawayfrenzy.com"], ["Sweepstakes Lovers", "https://www.sweepstakeslovers.com"]];
const linkRow = (links) => { const row = el("div", "outside"); row.append(...links.map(([label, href]) => outLink("", label, href))); return row; };

function showPrograms() {
  const sheet = $("sheet");
  sheet.replaceChildren(button("link", "Close", () => sheet.close()),
    el("h2", "", "Free sample programs"),
    el("p", "", "Make an account once and they pick who gets samples. Use your freebie email. Nothing is guaranteed."),
    linkRow(PROGRAMS),
    el("h2", "", "Check these yourself"),
    el("p", "", "Snag can't pull from these."),
    linkRow(UNREAD));
  sheet.showModal();
}

function showSources() {
  const sheet = $("sheet");
  const list = el("ul");
  for (const s of data.sources) list.append(el("li", "", `${s.ok ? "✓" : "✗"} ${s.name}: ${s.ok ? s.count + " items" : s.error}`));
  const credit = el("p", "", "Includes data from ");
  const links = [["DealNews", "https://www.dealnews.com"], ["GamerPower.com", "https://www.gamerpower.com"], ["CheapShark", "https://www.cheapshark.com"], ["Gleam", "https://gleam.io/giveaways"], ["The Freebie Guy", "https://thefreebieguy.com"]];
  links.forEach(([label, href], n) => credit.append(outLink("", label, href), n < links.length - 1 ? ", " : "."));
  sheet.replaceChildren(button("link", "Close", () => sheet.close()),
    el("h2", "", "What the labels mean"),
    el("p", "", "Verified sponsor: the entry link goes to a company or government site on Snag's trusted list. It doesn't mean Snag checked the rules."),
    el("p", "", "Has official rules: the pages mention official rules and no purchase necessary. That's a good sign, not proof."),
    el("p", "", "Coupons are public codes picked up from deal posts and store pages. They aren't tested, so some will have expired."),
    el("p", "", "The line under each price says what the crossed-out number is compared against."),
    el("p", "", "Never pay a fee to claim a prize, and never give a bank or Social Security number to enter."),
    el("h2", "", "Sources in the last update"), list, credit);
  sheet.showModal();
}

$("search").oninput = (e) => { query = e.target.value.trim(); limit = 60; render(); };
$("more").onclick = () => { limit += 60; render(); };
$("infoBtn").onclick = showSources;

async function refresh() {
  try {
    const res = await fetch("data.json", { cache: "no-store" });
    if (!res.ok) throw new Error(res.status);
    data = await res.json();
    $("updated").textContent = "updated " + ago(data.updated);
    save("visit", new Date().toISOString());
  } catch {
    $("updated").textContent = data.updated ? "offline, showing earlier list" : "couldn't load the list";
  }
  render();
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && !$("sheet").open) refresh(); });
render();
refresh();
