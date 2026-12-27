"use strict";
const TABS = { deal: "Deals", free: "Free", giveaway: "Giveaways", saved: "Saved" };
const SORTS = {
  deal: [["new", "Newest"], ["saved", "Most money saved"], ["percent", "Biggest %"], ["low", "Cheapest"], ["old", "Oldest"]],
  free: [["new", "Newest"], ["value", "Highest value"], ["ending", "Ending soon"], ["old", "Oldest"]],
  giveaway: [["new", "Newest"], ["value", "Highest value"], ["ending", "Ending soon"], ["old", "Oldest"]],
  saved: [["new", "Newest"], ["old", "Oldest"]],
};
// Each group picks one option at a time; toggles stack.
const FILTERS = {
  deal: {
    one: { min: [[40, "40%+"], [50, "50%+"], [60, "60%+"], [70, "70%+"], [80, "80%+"]] },
    toggle: {
      open: ["No code or membership", (i) => !i.needs.length],
      firm: ["No estimates", (i) => !i.basis.startsWith("estimated")],
      noStore: ["Hide brand-store sales", (i) => !i.source.endsWith(" store")],
    },
  },
  free: {
    one: { kind: [["", "All"], ["free", "Totally free"], ["shipping", "Just pay shipping"], ["cashback", "After cashback"]] },
    toggle: {
      open: ["No sign-up or app", (i) => !i.needs.length],
      noGames: ["Hide games", (i) => i.category !== "Games"],
    },
  },
  giveaway: {
    one: {},
    toggle: {
      legit: ["Verified sponsor", (i) => i.verified],
      rules: ["Has official rules", (i) => i.verified || i.rules],
      easy: ["Easy entry", (i) => i.easy],
      valued: ["Value listed", (i) => i.value != null],
    },
  },
  saved: { one: {}, toggle: {} },
};

// Storage can be blocked (private mode), so never let it break the app.
const load = (key, fallback) => { try { return JSON.parse(localStorage.getItem("snag." + key)) ?? fallback; } catch { return fallback; } };
const save = (key, value) => { try { localStorage.setItem("snag." + key, JSON.stringify(value)); } catch { /* fine */ } };

const state = { tab: "deal", sort: {}, one: { min: 40, kind: "" }, on: {}, q: "", cat: "", limit: 60, ...load("view", {}) };
state.q = "";
state.limit = 60;
const kept = load("saved", {});
const hidden = load("hidden", {});
const lastVisit = load("visit", null);
let data = { items: [], sources: [], updated: null };

const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text != null) node.textContent = text;
  return node;
};
const usd = (n) => "$" + Number(n).toLocaleString("en-US", { minimumFractionDigits: n % 1 ? 2 : 0, maximumFractionDigits: 2 });
const ago = (iso) => {
  const mins = Math.max(0, (Date.now() - new Date(iso)) / 60000);
  if (mins < 60) return Math.round(mins) + "m ago";
  if (mins < 1440) return Math.round(mins / 60) + "h ago";
  return Math.round(mins / 1440) + "d ago";
};

function chip(label, pressed, onClick) {
  const b = el("button", "chip", label);
  b.setAttribute("aria-pressed", pressed);
  b.onclick = () => { onClick(); state.limit = 60; save("view", state); render(); };
  return b;
}

function visible() {
  const tab = state.tab;
  let items = tab === "saved" ? Object.values(kept) : data.items.filter((i) => i.tab === tab && !hidden[i.id]);
  const f = FILTERS[tab];
  if (tab === "deal") items = items.filter((i) => i.percent >= state.one.min);
  if (tab === "free" && state.one.kind) items = items.filter((i) => i.freeType === state.one.kind);
  for (const [key, [, test]] of Object.entries(f.toggle)) if (state.on[tab + key]) items = items.filter(test);
  if (state.cat) items = items.filter((i) => i.category === state.cat);
  const words = state.q.toLowerCase().split(/\s+/).filter(Boolean);
  if (words.length) {
    items = items.filter((i) => {
      const hay = [i.name, i.brand, i.category, i.source].join(" ").toLowerCase();
      return words.every((w) => hay.includes(w));
    });
  }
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
  const meta = el("div", "meta");
  if (lastVisit && i.seen > lastVisit) meta.append(el("span", "new", "new"));
  if (i.brand) meta.append(el("b", "", i.brand));
  meta.append(el("span", "", [i.category, ago(i.seen)].join(" · ")));
  const link = /^https?:\/\//.test(i.url) ? i.url : "#";
  const name = el("a", "name", i.name);
  Object.assign(name, { href: link, target: "_blank", rel: "noopener noreferrer" });
  box.append(meta, name);

  if (i.tab === "deal") {
    const price = el("div", "price");
    price.append(el("strong", "", usd(i.price)), el("s", "", usd(i.was)), el("em", "", `${i.percent}% off · save ${usd(i.saved)}`));
    box.append(price, el("div", "sub", i.basis));
  } else {
    const price = el("div", "price");
    if (i.tab === "free") price.append(el("strong", "", "Free"));
    if (i.value != null) price.append(el("em", "", "Worth " + usd(i.value)));
    else if (i.tab === "giveaway") price.append(el("em", "", "Value not listed"));
    box.append(price);
  }

  const tags = el("div", "tags");
  if (i.tab === "giveaway") {
    tags.append(el("span", i.verified ? "tag ok" : "tag warn", i.verified ? "Verified sponsor" : "Not verified"));
    if (i.rules) tags.append(el("span", "tag ok", "Has official rules"));
    if (!i.direct) tags.append(el("span", "tag", "Link opens a listing page"));
    if (i.easy) tags.append(el("span", "tag ok", "Easy entry"));
  }
  for (const flag of i.flags || []) tags.append(el("span", "tag warn", flag));
  for (const need of i.needs) tags.append(el("span", "tag", need));
  if (i.tab === "giveaway" && !i.needs.length) tags.append(el("span", "tag", "Check the rules for entry steps"));
  if (i.ends) tags.append(el("span", "tag", "Ends " + new Date(i.ends).toLocaleDateString("en-US", { month: "short", day: "numeric" })));
  if (tags.children.length) box.append(tags);

  const actions = el("div", "actions");
  const go = el("a", "go", { deal: "Get deal", free: "Get it", giveaway: "Enter" }[i.tab]);
  Object.assign(go, { href: link, target: "_blank", rel: "noopener noreferrer" });
  const keep = el("button", "link", kept[i.id] ? "Unsave" : "Save");
  keep.onclick = () => { if (kept[i.id]) delete kept[i.id]; else kept[i.id] = i; save("saved", kept); render(); };
  const hide = el("button", "link", "Hide");
  hide.onclick = () => { hidden[i.id] = Date.now(); delete kept[i.id]; save("hidden", hidden); save("saved", kept); render(); };
  actions.append(go, el("span", "sub", "via " + i.source), keep);
  if (state.tab !== "saved") actions.append(hide);
  box.append(actions);
  return box;
}

function render() {
  const tab = state.tab;
  $("tabs").replaceChildren(...Object.entries(TABS).map(([key, label]) => {
    const b = el("button", "", label);
    if (key === tab) b.setAttribute("aria-current", "page");
    b.onclick = () => { state.tab = key; state.cat = ""; state.limit = 60; save("view", state); scrollTo(0, 0); render(); };
    return b;
  }));
  $("sorts").replaceChildren(...SORTS[tab].map(([key, label]) =>
    chip(label, (state.sort[tab] || "new") === key, () => { state.sort[tab] = key; })));
  const f = FILTERS[tab];
  $("filters").replaceChildren(
    ...Object.entries(f.one).flatMap(([group, options]) =>
      options.map(([value, label]) => chip(label, state.one[group] === value, () => { state.one[group] = value; }))),
    ...Object.entries(f.toggle).map(([key, [label]]) =>
      chip(label, !!state.on[tab + key], () => { state.on[tab + key] = !state.on[tab + key]; })));

  const cats = [...new Set(data.items.filter((i) => i.tab === tab).map((i) => i.category))].sort();
  $("category").hidden = !cats.length;
  $("category").replaceChildren(new Option("All categories", ""), ...cats.map((c) => new Option(c, c)));
  $("category").value = state.cat;

  const items = visible();
  $("list").replaceChildren(...items.slice(0, state.limit).map(card));
  if (!items.length) {
    const message = tab === "saved" ? "Nothing saved yet." :
      data.items.length ? "Nothing matches these filters." :
      "No items yet. The first collection run hasn't finished.";
    $("list").append(el("p", "empty", message));
  }
  $("more").hidden = items.length <= state.limit;
}

function showInfo() {
  const box = $("info");
  const close = el("button", "link", "Close");
  close.onclick = () => box.close();
  const list = el("ul");
  for (const s of data.sources) list.append(el("li", "", `${s.ok ? "✓" : "✗"} ${s.name}: ${s.ok ? s.count + " items" : s.error}`));
  const unhide = el("button", "link", `Bring back ${Object.keys(hidden).length} hidden items`);
  unhide.onclick = () => { for (const k of Object.keys(hidden)) delete hidden[k]; save("hidden", hidden); box.close(); render(); };
  const credit = el("p", "", "Deal data includes feeds from ");
  const links = [["DealNews", "https://www.dealnews.com"], ["GamerPower.com", "https://www.gamerpower.com"], ["CheapShark", "https://www.cheapshark.com"]];
  links.forEach(([label, href], n) => {
    const a = el("a", "", label);
    Object.assign(a, { href, target: "_blank", rel: "noopener" });
    credit.append(a, n < links.length - 1 ? ", " : ".");
  });
  box.replaceChildren(close,
    el("h2", "", "What the labels mean"),
    el("p", "", "Verified sponsor: the entry link goes to a company or government site on Snag's trusted list. It doesn't mean Snag checked the rules."),
    el("p", "", "Has official rules: the pages mention official rules and no purchase necessary. That's a good sign, not proof."),
    el("p", "", "The line under each price says what the crossed-out number is compared against. Always check the final price at checkout."),
    el("p", "", "Never pay a fee to claim a prize, and never give a bank or Social Security number to enter."),
    el("h2", "", "Sources in the last update"), list, credit, unhide);
  box.showModal();
}

$("search").oninput = (e) => { state.q = e.target.value; state.limit = 60; render(); };
$("category").onchange = (e) => { state.cat = e.target.value; state.limit = 60; render(); };
$("more").onclick = () => { state.limit += 60; render(); };
$("infoBtn").onclick = showInfo;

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
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
render();
refresh();
