#!/usr/bin/env python3
"""Pulls every source in sources.json and writes site/data.json. Standard library only."""
import gzip
import hashlib
import json
import re
import sys
import time
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse

import rules

HERE = Path(__file__).parent
OUT = HERE.parent / "site" / "data.json"
AGENT = "SnagPersonalDealReader/1.0 (+https://github.com/cask3u/snag)"
NOW = datetime.now(timezone.utc)
# How long an item stays after its source stops listing it.
KEEP_DAYS = {"deal": 3, "free": 10, "giveaway": 21}
_robots = {}


def allowed(url):
    """Skip anything a site's robots.txt asks automated readers not to fetch."""
    p = urlparse(url)
    root = f"{p.scheme}://{p.netloc}"
    if root not in _robots:
        parser = urllib.robotparser.RobotFileParser()
        try:
            parser.parse(download(root + "/robots.txt").decode("utf-8", "replace").splitlines())
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429):
                parser.parse(["User-agent: *", "Disallow: /"])
            else:
                parser.parse([])
        except Exception:
            parser.parse([])
        _robots[root] = parser
    return _robots[root].can_fetch(AGENT, url)


def download(url):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read(8_000_000)
        if resp.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
        return data


def fetch(url):
    if not allowed(url):
        raise RuntimeError("blocked by the site's robots.txt")
    time.sleep(0.5)
    return download(url)


def feed_items(raw):
    root = ET.fromstring(raw.lstrip())
    for node in root.iter():
        tag = node.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        got = {"title": "", "link": "", "body": "", "date": "", "tags": []}
        for child in node:
            name = child.tag.split("}")[-1]
            text = (child.text or "").strip()
            if name == "title":
                got["title"] = text
            elif name == "link":
                got["link"] = text or child.get("href", got["link"])
            elif name in ("description", "encoded", "content", "summary") and len(text) > len(got["body"]):
                got["body"] = text
            elif name in ("pubDate", "published", "updated", "date"):
                got["date"] = got["date"] or text
            elif name == "category":
                got["tags"].append(text or child.get("term", ""))
        if got["title"] and got["link"]:
            yield got


def iso(value):
    if not value:
        return None
    for parse in (parsedate_to_datetime, lambda v: datetime.fromisoformat(v.replace("Z", "+00:00"))):
        try:
            d = parse(value)
            d = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
            return min(d, NOW).astimezone(timezone.utc).isoformat(timespec="seconds")
        except (ValueError, TypeError):
            pass
    return None


def make(tab, name, url, source, **extra):
    key = f"{tab}|{re.sub(r'[^a-z0-9]', '', name.lower())}|{extra.get('price', '')}"
    item = {"id": hashlib.sha1(key.encode()).hexdigest()[:12], "tab": tab, "name": name, "url": url,
            "source": source, "brand": rules.find_brand(name), "needs": []}
    item.update(extra)
    item.setdefault("category", rules.find_category(name))
    return item


def article_of(page):
    """Only the post itself, so a site's menu links aren't read as entry rules."""
    m = re.search(r"<article[\s\S]*?</article>", page, re.I) or \
        re.search(r'class="[^"]*entry-content[^"]*"[\s\S]*?(?=<footer|id="comments"|class="[^"]*related)', page, re.I)
    return m.group(0) if m else ""


def entry_link(article, page_url, trusted):
    """The sponsor's own entry page, if the post links to it."""
    own = urlparse(page_url).netloc
    options = []
    for link, label in re.findall(r'<a[^>]+href=["\'](https?://[^"\']+)["\'][^>]*>([\s\S]*?)</a>', article, re.I):
        link = link.replace("&amp;", "&")
        host = urlparse(link).netloc
        if host == own or not rules.safe_link(link) or \
                re.search(r"(facebook|twitter|x|pinterest|instagram|google|whatsapp)\.com$", host):
            continue
        if rules.sponsor_trust(link, trusted):
            return link
        if re.search(r"enter|sweepstakes|giveaway|contest", rules.strip_html(label), re.I):
            options.append(link)
    return options[0] if options else None


def giveaway_details(item, summary, trusted):
    """Read the listing and the sponsor's page for rules, value, end date and entry steps."""
    text = summary
    try:
        article = article_of(fetch(item["url"]).decode("utf-8", "replace"))
    except Exception:
        article = ""
    text += " " + rules.strip_html(article)[:4000]
    official = entry_link(article, item["url"], trusted)
    rules_page = ""
    if official:
        item["url"] = official
        item["direct"] = True
        item["verified"] = rules.sponsor_trust(official, trusted)
        try:
            rules_page = rules.strip_html(fetch(official).decode("utf-8", "replace"))[:20000]
        except Exception:
            pass
    both = text + " " + rules_page
    if rules.SCAM.search(text):
        return None
    item["rules"] = bool(re.search(r"official rules", both, re.I) and re.search(r"no purchase (is )?necessary", both, re.I))
    item["flags"] += rules.entry_limits(both)
    item["needs"] = rules.entry_requirements(text)
    item["easy"] = rules.is_easy(item["needs"])
    item["value"] = item["value"] or rules.parse_value(both)
    item["ends"] = rules.parse_end(both, NOW)
    return item


def from_rss(src, trusted, known):
    out = []
    lookups = 0
    for entry in feed_items(fetch(src["url"])):
        title, body, link = entry["title"], entry["body"], entry["link"]
        if not rules.safe_link(link):
            continue
        plain = rules.strip_html(body)
        giveaway = src["kind"] == "giveaways"
        name = rules.plain_title(title) if giveaway else rules.clean_name(title)
        if len(name) < 4 or rules.SCAM.search(title + " " + plain[:600]):
            continue
        common = {"posted": iso(entry["date"])}
        if giveaway:
            if not re.search(r"sweep|giveaway|contest|win\b|instant", title + " " + plain[:400], re.I) or \
                    re.search(r"\b(winners? (announced|list)|expired|how to|guide|round[- ]?up)\b", title, re.I):
                continue
            item = make("giveaway", name, link, src["name"], value=rules.parse_value(title + " " + plain),
                        verified=False, rules=False, easy=False, flags=[], **common)
            if re.search(r"instant win", title + plain, re.I):
                item["flags"].append("Instant win")
            if re.search(r"\bdaily\b", title + plain, re.I):
                item["flags"].append("Enter daily")
            old = known.get(item["id"])
            if old:
                item["flags"] = old.get("flags", item["flags"])
                for key in ("url", "direct", "verified", "rules", "needs", "easy", "value", "ends"):
                    if key in old:
                        item[key] = old[key]
            elif lookups < 40:
                lookups += 1
                item = giveaway_details(item, plain, trusted)
            if item:
                out.append(item)
            continue

        free = rules.parse_freebie(title, body)
        free_name = rules.clean_free_name(title) if free else None
        posted = common["posted"]
        # Old freebie posts are nearly always gone.
        if not free_name or (posted and datetime.fromisoformat(posted) < NOW - timedelta(days=21)):
            free = None
        # On deal sites, only trust a headline that leads with "free".
        if src["kind"] == "deals" and free and not re.search(r"^\W*(\w+ · )?free\b|free after", title, re.I):
            free = None
        if free:
            flags = {"shipping": ["Just pay shipping"], "cashback": ["Free after cashback"]}.get(free, [])
            out.append(make("free", free_name, link, src["name"], freeType=free, flags=flags,
                            needs=rules.find_requirements(title + " " + plain[:900]),
                            value=rules.parse_value(title + " " + plain[:700]), **common))
            continue
        deal = rules.parse_deal(title, body)
        if deal:
            out.append(make("deal", name, link, src["name"], needs=rules.find_requirements(title + " " + plain[:900]),
                            category=rules.find_category(name, " ".join(entry["tags"])),
                            flags=rules.condition_flags(title), **deal, **common))
    return out


def from_gamerpower():
    data = json.loads(fetch("https://www.gamerpower.com/api/giveaways"))
    out = []
    for g in data:
        if g.get("status") != "Active" or g.get("type") not in ("Game", "DLC"):
            continue
        worth = re.search(r"\d+(\.\d+)?", g.get("worth") or "")
        name = re.sub(r"\s*\((?!DLC)[^)]*\)|\s+(Giveaway|Key)\b", "", g.get("title", "")).strip()
        end = g.get("end_date")
        out.append(make("free", name, g.get("open_giveaway_url") or g.get("gamerpower_url"), "GamerPower",
                        category="Games", brand=(g.get("platforms") or "").split(",")[0], freeType="free",
                        value=float(worth.group()) if worth else None,
                        ends=end.replace(" ", "T") + "+00:00" if end and end != "N/A" else None,
                        needs=["Free store account"], posted=iso((g.get("published_date") or "").replace(" ", "T")),
                        flags=[]))
    return out


def from_cheapshark():
    out = []
    stores = {"1": "Steam", "7": "GOG", "25": "Epic Games", "11": "Humble"}
    url = "https://www.cheapshark.com/api/1.0/deals?storeID=1,7,11,25&sortBy=DealRating&pageSize=60&onSale=1"
    for d in json.loads(fetch(url)):
        price, was = float(d["salePrice"]), float(d["normalPrice"])
        if was < 5 or price >= was:
            continue
        percent = int((was - price) / was * 100 + 0.5)
        if percent < rules.MIN_PERCENT:
            continue
        link = "https://www.cheapshark.com/redirect?dealID=" + d["dealID"]
        common = dict(category="Games", brand=stores.get(d["storeID"], "PC"), posted=None,
                      needs=["Free store account"])
        if price == 0:
            out.append(make("free", d["title"], link, "CheapShark", freeType="free", value=was, flags=[], **common))
        else:
            out.append(make("deal", d["title"], link, "CheapShark", price=price, was=was, percent=percent,
                            saved=round(was - price, 2), basis="vs. store's normal price", **common))
    return out


def from_shopify(store):
    out = []
    base = "https://" + store["domain"]
    for page in (1, 2):
        products = json.loads(fetch(f"{base}/products.json?limit=250&page={page}")).get("products", [])
        for p in products:
            live = [v for v in p.get("variants", []) if v.get("available") and v.get("compare_at_price")]
            best = None
            for v in live:
                price, was = float(v["price"]), float(v["compare_at_price"])
                if price > 0 and was > price and (not best or (was - price) / was > (best[1] - best[0]) / best[1]):
                    best = (price, was)
            if not best:
                continue
            price, was = best
            percent = int((was - price) / was * 100 + 0.5)
            if not rules.MIN_PERCENT <= percent <= 90 or was < 10:
                continue
            title = p.get("title", "")
            if re.search(r"gift ?card|sample|mystery|bundle|warranty|insurance", title, re.I):
                continue
            category = rules.find_category(title, p.get("product_type", ""))
            kind = (p.get("product_type") or "").strip()
            name = rules.clean_name(title) or title
            # "Tini Time" means nothing on its own, so say what it is.
            if 2 < len(kind) < 25 and re.search(r"[a-z]", kind) and kind.rstrip("s").lower() not in name.lower():
                name = f"{name} ({kind})"
            out.append(make("deal", name, f"{base}/products/{p['handle']}",
                            store["brand"] + " store", brand=store["brand"],
                            category=store["category"] if category == "Other" else category,
                            price=price, was=was, percent=percent, saved=round(was - price, 2),
                            basis="vs. store's own \"was\" price", posted=None,
                            flags=["Some sizes/colors"] if len(live) < len(p.get("variants", [])) else []))
        if len(products) < 250:
            break
    # One store should not drown out everything else.
    return sorted(out, key=lambda i: (-i["percent"], -i["saved"]))[:20]


def merge(old_items, fresh, now=NOW):
    """Keep first-seen dates, carry items briefly after a source drops them, and expire the rest."""
    old = {i["id"]: i for i in old_items}
    merged = {}
    sources = {i.get("source") for i in old_items}
    stamp = now.isoformat(timespec="seconds")
    for item in fresh:
        if item["id"] in merged:
            continue
        prev = old.get(item["id"], {})
        # A source read for the first time is existing stock, not news.
        fallback = stamp if item.get("source") in sources else (now - timedelta(days=2)).isoformat(timespec="seconds")
        item["seen"] = prev.get("seen") or item.get("posted") or fallback
        item["last"] = stamp
        item.pop("posted", None)
        merged[item["id"]] = item
    for key, item in old.items():
        if key not in merged and datetime.fromisoformat(item["last"]) > now - timedelta(days=KEEP_DAYS[item["tab"]]):
            merged[key] = item
    live = [i for i in merged.values()
            if not (i.get("ends") and datetime.fromisoformat(i["ends"]) < now)
            # A listing older than 90 days is almost always dead.
            and datetime.fromisoformat(i["seen"]) > now - timedelta(days=90)]
    return sorted(live, key=lambda i: i["seen"], reverse=True)


def main():
    cfg = json.loads((HERE / "sources.json").read_text())
    previous = json.loads(OUT.read_text()) if OUT.exists() else {"items": []}
    known = {i["id"]: i for i in previous["items"]}
    trusted = cfg["trusted_sponsor_domains"]

    jobs = [(f"{s['name']} ({s['kind']}) {urlparse(s['url']).query or urlparse(s['url']).path}",
             lambda s=s: from_rss(s, trusted, known)) for s in cfg["rss"] if s.get("on", True)]
    if cfg.get("gamerpower"):
        jobs.append(("GamerPower", from_gamerpower))
    if cfg.get("cheapshark"):
        jobs.append(("CheapShark", from_cheapshark))
    jobs += [(s["brand"] + " store", lambda s=s: from_shopify(s)) for s in cfg["shopify"]]

    fresh, report = [], []
    for label, job in jobs:
        try:
            got = job()
            fresh += got
            report.append({"name": label, "ok": True, "count": len(got)})
        except Exception as e:  # one broken source must not stop the rest
            report.append({"name": label, "ok": False, "error": f"{type(e).__name__}: {e}"[:160]})
        print(report[-1], flush=True)

    items = merge(previous["items"], fresh)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"updated": NOW.isoformat(timespec="seconds"), "sources": report, "items": items},
                              ensure_ascii=False, separators=(",", ":")))
    print(f"{len(items)} items written")
    if not fresh:
        sys.exit("Every source failed")


if __name__ == "__main__":
    main()
