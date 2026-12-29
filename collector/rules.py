"""Quality rules: what counts as a real deal, a real freebie, and a clean item name."""
import html
import re
from urllib.parse import urlparse

MIN_PERCENT = 40

# Offers that only look like discounts.
NOT_REAL = re.compile(
    r"\b(buy\s+(one|two|three|\d+)\b|bogo|b\dg\d|when you (buy|spend|subscribe|sign|order)|with (any )?purchase|"
    r"w/ purchase|purchase of \$|spend \$\d+|trade[- ]?in|new lines?|with (a )?(new )?(line|plan|contract|activation)|"
    r"port[- ]?in|installment|subscribe (&|and) save|subscribe to|auto[- ]?ship|free trial|"
    r"gift card (with|when)|up to \$?\d+%?|starting at|from \$\d|sale[: ]|\d+% off (sitewide|everything|select)|"
    r"refurb\w* plans?|sportsbook|casino|bet \$|credit card (bonus|offer))", re.I)

IN_STORE = re.compile(
    r"\b(in[- ]store|in stores|at participating|drive[- ]thru|dine[- ]in|restaurant|dunkin|starbucks|mcdonald'?s|"
    r"select ([\w']+ )?stores|b&m|wendy'?s|taco bell|chick-fil-a|burger king|krispy kreme|ihop|denny'?s|7-eleven|library event|kids workshop|"
    r"admission|museum day|at your local)\b", re.I)

SCAM = re.compile(
    r"\b(crypto|bitcoin|airdrop|nft|telegram|whatsapp|processing fee|claim fee|pay to (enter|claim)|"
    r"gift ?card generator|free v-?bucks|free robux|human verification|send (us )?money)\b", re.I)

HYPE = re.compile(
    r"\b(hot|wow|run|yay|woot woot|rare|awesome|amazing|best|top|huge|massive|insane|crazy|great|score|snag|grab|"
    r"possibly|possible|price drop|deal alert|today only|limited time|hurry|go now|stock up|new|highly rated|"
    r"premium quality|high quality)\b[!:]*", re.I)

CATEGORIES = [
    ("Accessories", r"\b(bag|tote|wallet|backpack|sunglasses|watch band|purse|clutch)\b"),
    ("Games", r"\b(game|steam|xbox|playstation|ps5|nintendo|dlc|epic games|gog)\b"),
    ("Tech", r"\b(tv|laptop|monitor|headphones?|earbuds?|speaker|phone|iphone|ipad|tablet|charger|usb|ssd|router|camera|"
             r"smart ?watch|keyboard|mouse|power bank|projector|drone|cable|computer|software|app)\b"),
    ("Food", r"\b(coffee|tea|snack|candy|chocolate|cereal|drink|protein|sauce|food|jerky|cookie|soda|pods?)\b"),
    ("Beauty", r"\b(makeup|lip|mascara|serum|lotion|shampoo|skincare|perfume|fragrance|cologne|sunscreen|nail|hair)\b"),
    ("Health", r"\b(vitamin|supplement|razor|toothbrush|deodorant|medic|massage|fitness|yoga|dumbbell)\b"),
    ("Shoes", r"\b(shoes?|sneakers?|boots?|sandals?|slippers?|loafers?|heels?|clogs?)\b"),
    ("Clothing", r"\b(shirt|tee|hoodie|jacket|coat|pants|jeans|shorts|dress|leggings?|sweater|socks?|hat|beanie|bra|"
                 r"underwear|pajamas?|apparel)\b"),
    ("Home", r"\b(vacuum|pan|cookware|knife|blender|air fryer|sheets?|towels?|mattress|pillow|blanket|furniture|chair|"
             r"desk|lamp|rug|storage|kitchen|cleaner|detergent|candle|decor)\b"),
    ("Tools & Auto", r"\b(drill|tool|wrench|saw|car|tire|jump starter|flashlight|mower)\b"),
    ("Toys & Kids", r"\b(toy|lego|doll|puzzle|kids?|baby|diaper|stroller)\b"),
    ("Pets", r"\b(dog|cat|pet|puppy|kitten)\b"),
    ("Outdoors", r"\b(tent|camping|cooler|bike|backpack|fishing|grill)\b"),
    ("Books & Media", r"\b(book|ebook|kindle|magazine|audiobook|movie|music)\b"),
]

# Things that show up on freebie blogs but are not free items you can order online.
NOT_A_FREEBIE = re.compile(
    r"\b(walgreens|cvs|michael'?s|jcpenney|sheetz|casey'?s|pilot|flying j|supercuts|great clips|potbelly|sonic|arby'?s|"
    r"dairy queen|panera|chipotle|subway|wawa|speedway|circle k|kroger|meijer|costco|sam'?s club|home depot|lowe'?s|"
    r"barnes|bass pro|cabela'?s|five below|workshop|craft event|kids club|donat\w+|santa|printable|checklist|how to|"
    r"free (& |and )(gentle|clear)|video games|scheels|ikea|macy'?s|wendy'?s|smoothie king|red robin|kids eat|pottery barn|event|national park|guide|ideas|coupons?|homemade|watch|"
    r"trial|\d[- ]months?|subscription|buy one|get one|weekend|freebies|deals|round[- ]?up|gift card with|buy .{0,15}gift card|"
    r"every (day|week)|rewards|refer|sweeps|win)\b", re.I)


def clean_free_name(title):
    """Name of the free thing itself. None when the headline doesn't yield a sensible one."""
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", "", strip_html(title))
    t = re.sub(r"^\s*(hot|wow|run|new|rare|possible)\s*[!:\-–—]*\s*", "", t, flags=re.I)
    t = re.sub(r"[\(\[{][^)\]}]*[\)\]}]", " ", t).replace("’", "'")
    t = re.sub(r"^[\w' .&]{2,20}:\s*", "", t)
    t = re.sub(r"^\s*((get|request|claim|score|order|snag|grab|sign up for|apply for|try)\b\s*)?((a|an|your)\b\s*)?"
               r"(possible\b\s*)?(free\b\s*)?((full[- ]size|sample)\s+of\s+)?", "", t, flags=re.I)
    t = re.split(r"\s+(?:for free|free\b|by mail|after\b|just pay|\+|\$\d|for \$|from\b|at (amazon|walmart|target)|"
                 r"w/|if you|when you)|\s[–—|-]\s|[!?]", t, maxsplit=1, flags=re.I)[0]
    t = re.sub(r"\s+", " ", t).strip(" -–—:,.*&")
    if len(t) > 70:
        t = t[:70].rsplit(" ", 1)[0]
    if len(t) < 8 or " " not in t or re.search(r"\b(a|an|the|for|with|on|of|to|at|and|by|your)$", t, re.I):
        return None
    return t[:1].upper() + t[1:]


def entry_limits(text):
    out = []
    if re.search(r"\b21\s*(\+|years|or older|and older)|legal drinking age", text, re.I):
        out.append("21+ only")
    if re.search(r"\bselect states|residents of [A-Z]{2}\b|open only to (legal )?residents of (?!the (50|united))", text, re.I):
        out.append("Some states only")
    return out


BRANDS = [
    "Apple", "Samsung", "Sony", "LG", "Anker", "Bose", "JBL", "Beats", "Google", "Amazon", "Microsoft", "Dell", "HP",
    "Lenovo", "Asus", "Acer", "Logitech", "Roku", "TCL", "Hisense", "Vizio", "Garmin", "Fitbit", "Canon", "Nikon",
    "GoPro", "DJI", "SanDisk", "Seagate", "Crucial", "Ugreen", "Baseus", "Soundcore", "Eufy", "Dyson", "Shark",
    "Ninja", "Bissell", "iRobot", "Keurig", "Nespresso", "KitchenAid", "Cuisinart", "Instant", "Lodge", "Stanley",
    "Yeti", "DeWalt", "Milwaukee", "Ryobi", "Craftsman", "Makita", "Nike", "Adidas", "Puma", "Reebok", "Crocs",
    "Skechers", "New Balance", "Under Armour", "Levi's", "Columbia", "The North Face", "Carhartt", "Hanes",
    "Champion", "Lego", "Barbie", "Nerf", "Hasbro", "Mattel", "Pokemon", "Olaplex", "CeraVe", "Maybelline", "e.l.f.",
    "Philips", "Insignia", "Edifier", "HexClad", "Baseus", "Lisen", "Otterbox", "Bialetti", "EcoFlow", "Oral-B", "Gillette", "Braun", "Waterpik", "Tide", "Bounty", "Charmin", "Purina", "Pampers",
]

BLOCKED_LINK_HOSTS = ("bit.ly", "tinyurl.com", "t.me", "cutt.ly", "rb.gy")


def strip_html(text):
    text = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", text or "", flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def money(s):
    return round(float(s.replace(",", "")), 2)


def clean_name(title):
    """Turn a shouty headline into a plain item name."""
    t = strip_html(title)
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", "", t)
    # Drop shouted lead-ins like "Triple Savings!" then "Amazon · Thing".
    t = re.sub(r"^[^!]{0,30}!+\s*(?=\S{3})", "", t)
    t = re.sub(r"^[\w .'&]{2,25}\s*[·|]\s*", "", t)
    t = re.sub(r"^\s*(expired|hot|wow|run|rare|free after [\w ]+?)\s*[!:\-–—*]+\s*", "", t, flags=re.I)
    t = re.sub(r"^\s*(get\s+(a\s+|an\s+|your\s+)?)?(possible\s+)?free\s+(sample\s+(of\s+)?)?", "", t, flags=re.I)
    t = re.sub(r"^\s*(\d{1,2}% off|save \d+% on|score|snag|grab)\s+", "", t, flags=re.I)
    # Cut at the first price, seller or shipping phrase.
    t = re.split(
        r"\s+(?:(?:for|only|just|now|under|as low as)\s+(?:only\s+|just\s+)?\$|\$\d|\+\s*(?:free|\$|\d)|"
        r"(?:at|from|on)\s+(?:amazon|walmart|target|best buy|woot|ebay|lowe'?s|home depot|kohl'?s|macy'?s)\b|"
        r"(?:ships?|shipped)\b|w/\s|with (?:code|coupon|promo|free shipping)|after (?:rebate|cash ?back)|"
        r"by mail\b|free\b|just pay\b|\(reg|reg\.|\d{1,2}% off)", t, maxsplit=1, flags=re.I)[0]
    t = HYPE.sub("", t)
    t = re.sub(r"\b(buy this|shop|only|just)\b", "", t, flags=re.I)
    t = re.sub(r"\s*[\(\[][^)\]]{30,}[\)\]]", "", t)
    t = re.sub(r"\s+", " ", t).strip(" -–—:!,.*|+")
    if len(t) > 70:
        t = t[:70].rsplit(" ", 1)[0].rstrip(" ,-&")
    if t.isupper():
        t = t.title()
    return t[:1].upper() + t[1:]


def find_brand(name):
    subject = re.split(r"\b(?:for|compatible with)\b", name, maxsplit=1, flags=re.I)[0]
    found = []
    for b in BRANDS:
        m = re.search(r"(?<![\w.])" + re.escape(b) + r"(?![\w])", subject, re.I)
        if m:
            found.append((m.start(), b))
    return min(found)[1] if found else ""


def find_category(name, extra=""):
    for text in (name, extra):
        for cat, pattern in CATEGORIES:
            if re.search(pattern, text, re.I):
                return cat
    return "Other"


def find_requirements(text):
    """Things you must do or have before you get the price or the freebie."""
    needs = []
    for label, pattern in [
        ("Clip the coupon", r"\bclip\b.{0,25}coupon|\bon[- ]page coupon"),
        ("Prime members", r"\b(prime members?|w/ prime|with prime|prime exclusive)\b"),
        ("Walmart+ members", r"walmart\+"),
        ("Store membership", r"\b(plus|circle|insider|rewards) members?\b"),
        ("Sign in or create account", r"\b(sign in|log ?in|create (a free )?account|register for an account)\b"),
        ("Cashback app", r"\b(ibotta|rakuten|fetch rewards|topcashback|aisle|shopkick|checkout51)\b"),
        ("Submit a rebate", r"\b(rebate|mail-in)\b"),
    ]:
        if re.search(pattern, text, re.I):
            needs.append(label)
    return needs


def parse_deal(title, body):
    """Return price, original price and how we know it. None if it is not a provable 40%+ deal."""
    head = strip_html(title)
    text = head + ". " + strip_html(body)[:900]
    if NOT_REAL.search(head) or IN_STORE.search(head):
        return None
    m = re.search(r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)(?![\d,]|\.\d)(?!\s?(?:off|%|\+? ?shipping))", head, re.I)
    if not m:
        return None
    price = money(m.group(1))
    if price <= 0:
        return None

    was = basis = None
    num = r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)"
    for pattern, how in [
        (r"(?:reg(?:ularly|\.)?|list price(?: of)?|originally|orig\.|was|msrp(?: of)?|retail(?: price)?(?: of)?)[:\s]*" + num,
         "vs. listed regular price"),
        (r"(?:savings? of|save|that'?s|a low by)\s*" + num + r"(?=\s*(?:off|under|less|savings|\.|,|$))", "OFF"),
        (r"(?:a low by|savings? of)\s*" + num, "OFF"),
        (num + r"\s+(?:off(?: list)?|under|less than|below)\b", "OFF"),
    ]:
        found = re.search(pattern, text, re.I)
        if found:
            value = money(found.group(1))
            was, basis = (round(price + value, 2), "vs. price the source compared") if how == "OFF" else (value, how)
            break
    if was is None:
        found = re.search(r"\b([4-9]\d)% off\b", head, re.I)
        if found:
            pct = int(found.group(1))
            was, basis = round(price / (1 - pct / 100), 2), "estimated from the % off"
    if was is None or was <= price:
        return None
    percent = int((was - price) / was * 100 + 0.5)
    if percent < MIN_PERCENT or percent > 97:
        return None
    return {"price": price, "was": was, "percent": percent, "saved": round(was - price, 2), "basis": basis}


def parse_freebie(title, body):
    """Return the kind of free (free / shipping / cashback), or None if it is not really free online."""
    head = strip_html(title)
    text = head + ". " + strip_html(body)[:700]
    if re.search(r"(?i)\d+% off|guest pass|\bapply to try\b|\bfries\b|\bsandwich", head) or needs_visit(title) or IN_STORE.search(text) or SCAM.search(text) or NOT_A_FREEBIE.search(head):
        return None
    # Ignore "free shipping", "BPA-free" and so on before looking for the word "free".
    head = re.sub(r"[\w]+-free\b|\bfree\s+([\w-]+\s+)?(shipping|delivery|returns|s&h|s/h|store pickup|pickup)\b",
                  " ", head, flags=re.I)
    if re.search(r"(with|w/)( any| a)? purchase|when you (buy|spend)|buy \w+,? get|bogo|free trial|sweepstakes|giveaway|"
                 r"instant win", head, re.I):
        return None
    if re.search(r"free after (rebate|cash ?back|\$?\d|points)|free after", text, re.I) or \
            re.search(r"\b(free|money ?maker)\b.{0,40}\b(after|with) (ibotta|rakuten|fetch|aisle|cash ?back|rebate)", text, re.I):
        return "cashback"
    if re.search(r"just pay (for )?(shipping|s&h)|pay only (for )?shipping|free \+ (\$[\d.]+ )?shipping|"
                 r"plus \$[\d.]+ shipping", text, re.I):
        return "shipping"
    if re.search(r"\bfree\b", head, re.I):
        return "free"
    return None


def parse_value(text):
    """Prize value in dollars, only when the listing states one."""
    num = r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)"
    for pattern in (r"(?:arv|approximate retail value|total value|prize value|valued at|worth)\D{0,12}?" + num,
                    num + r"\s*(?:value|arv|prize|gift ?card|cash|shopping spree|in prizes)"):
        m = re.search(pattern, text, re.I)
        if m:
            return money(m.group(1))
    return None


def entry_requirements(text):
    needs = []
    for label, pattern in [
        ("Email", r"\be-?mail\b"),
        ("Phone number", r"\b(phone|mobile number|sms|text (to|message))\b"),
        ("Fill out a form", r"\b(enter(ing)? online|online entry|submit (an |your )?entry|your information|entry form|fill (out|in)|complete the form|registration form|enter your (name|info))\b"),
        ("Create an account", r"\b(create (an|a free) account|sign ?up for an account|log ?in|register)\b"),
        ("Follow on social", r"\bfollow\b"),
        ("Social media post", r"\b(comment|retweet|repost|share (a|the|your)|tag (a )?friend|hashtag|upload)\b"),
        ("Instagram / TikTok / Facebook / X", r"\b(instagram|tiktok|facebook|twitter)\b"),
        ("Play a game", r"\b(instant win game|play (the|to))\b"),
        ("Visit the website", r"\b(visit|go to) (the )?(website|site|page)\b"),
    ]:
        if re.search(pattern, text, re.I):
            needs.append(label)
    return needs


def is_easy(needs):
    hard = {"Create an account", "Follow on social", "Social media post", "Instagram / TikTok / Facebook / X"}
    return bool(needs) and not hard.intersection(needs)


def sponsor_trust(link, trusted):
    host = (urlparse(link).hostname or "").lower()
    if host.endswith(".gov") or any(host == d or host.endswith("." + d) for d in trusted):
        return True
    return False


def safe_link(link):
    p = urlparse(link or "")
    host = (p.hostname or "").lower()
    return p.scheme in ("http", "https") and bool(host) and host not in BLOCKED_LINK_HOSTS


def condition_flags(title):
    for label, pattern in [("Open-box", r"open[- ]box"), ("Refurbished", r"\brefurb"), ("Used", r"\b(pre-owned|used)\b")]:
        if re.search(pattern, title, re.I):
            return [label]
    return []


def plain_title(title):
    """Giveaway titles: keep the whole prize, drop only the noise."""
    t = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", "", strip_html(title))
    t = re.sub(r"^\s*(enter to )?win\s+(a |an |the |1 of \d+ )?", "", t, flags=re.I).strip(" -–—:!")
    return (t[:1].upper() + t[1:])[:90]


def parse_end(text, today):
    """End date (ISO) if the text clearly states one."""
    months = "january february march april may june july august september october november december".split()
    lead = r"(?:ends?|ending|through|until|closes?|deadline|expires?|no later than)\b[^.\d]{0,30}?"
    m = re.search(lead + r"\b(" + "|".join(months) + r")\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s*(20\d\d))?", text, re.I)
    if m:
        month, day, year = months.index(m.group(1).lower()) + 1, int(m.group(2)), m.group(3)
    else:
        m = re.search(lead + r"\b(\d{1,2})/(\d{1,2})/(\d{2,4})", text, re.I)
        if not m:
            return None
        month, day, year = int(m.group(1)), int(m.group(2)), m.group(3)
    year = int(year) if year else today.year + (month < today.month - 1)
    year += 2000 if year < 100 else 0
    try:
        return today.replace(year=year, month=month, day=day, hour=23, minute=59, second=0, microsecond=0).isoformat()
    except ValueError:
        return None


# Codes meant for particular people. Using them without being one of those people isn't allowed.
PRIVATE_CODE = re.compile(r"\b(employee|staff (discount|code)|leaked|insider leak)\b", re.I)


def find_code(text):
    for m in re.finditer(r"(?i:\b(?:promo |coupon |discount )?code)\s*[\"“'‘:]*\s*([A-Z0-9]{4,20})\b", text):
        code = m.group(1)
        if re.search(r"[A-Z]", code) and code not in ("CODE", "HERE", "BELOW", "THIS", "WHEN", "REQUIRED", "NEEDED"):
            return code
    return None


STORES = re.compile(
    r"\b(walgreens|cvs|michael'?s|jcpenney|sheetz|casey'?s|pilot|flying j|supercuts|great clips|potbelly|sonic|arby'?s|"
    r"dairy queen|panera|chipotle|subway|wawa|speedway|circle k|kroger|meijer|costco|sam'?s club|home depot|lowe'?s|"
    r"barnes|bass pro|cabela'?s|five below|scheels|ikea|macy'?s|wendy'?s|smoothie king|red robin|pottery barn|dunkin|"
    r"starbucks|mcdonald'?s|taco bell|chick-fil-a|burger king|krispy kreme|ihop|denny'?s|7-eleven|target|walmart|"
    r"sephora|ulta|petco|petsmart|best buy|kohl'?s|aldi|dollar general)\b", re.I)


def parse_instore(title, body):
    """A free thing you get by going somewhere in person."""
    head = re.sub(r"[\w]+-free\b|\bfree\s+(shipping|delivery|returns|(store |in[- ]store |curbside )?pick[- ]?up)\b", " ", strip_html(title), flags=re.I)
    text = head + ". " + strip_html(body)[:400]
    if not re.search(r"\bfree\b", head, re.I) or SCAM.search(text):
        return False
    # "$30 + free pickup" or "gift card with $100 purchase" is paying, not free.
    if re.search(r"\$\d[\d.,]*\s*(\+|or more)|\bwith \$\d|\bpurchase\b|free (entrance|admission) days", head, re.I):
        return False
    if re.search(r"\b(trial|printable|guide|ideas|checklist|how to|round[- ]?up|freebies|deals|buy one|get one|bogo|"
                 r"after (ibotta|rakuten|fetch|cash ?back|rebate)|just pay|with (a |any )?purchase|w/ purchase|sweeps\w*|giveaway|win|by mail|online only|months?|app download)\b",
                 head, re.I):
        return False
    if re.search(r"(?i)\bb\dg\d\b|rebate|\$\d", head):
        return False
    return bool(needs_visit(title) or IN_STORE.search(text) or (STORES.search(head) and
                re.search(r"\b(today|event|in[- ]store|workshop|sample|at |on (january|february|march|april|may|june|july|"
                          r"august|september|october|november|december))", text, re.I)))


def parse_penny_list(page):
    """Name and barcode pairs from a weekly penny list."""
    text = re.sub(r"(?i)<(br|/p|/li|/h\d|/tr|/div)[^>]*>", "\n", page)
    lines = [strip_html(x) for x in text.split("\n")]
    out, seen, previous = [], set(), ""
    for line in lines:
        if out and re.search(r"new markdowns|previous (week|list)", line, re.I):
            break
        m = re.search(r"(?<!\d)(\d{12,13})(?!\d)", line)
        if m and m.group(1) not in seen:
            name = re.sub(r"(?i)\b(upc|sku)\b.*$", "", line[:m.start()]).strip(" -–—:,(|#")
            name = name or previous
            if 6 <= len(name) <= 120:
                seen.add(m.group(1))
                out.append((name, m.group(1)))
        elif line:
            previous = line.strip(" -–—:")
    return out[:150]


def _image_ok(url):
    return url.startswith("https://") and not re.search(
        r"pixel|gravatar|emoji|smilies|feedburner|logo|avatar|default|placeholder|\.gif|\.svg|1x1", url, re.I)


def first_image(markup):
    for url in re.findall(r'<img\b[^>]*?\s(?:data-src|src)=["\']([^"\']+)', markup or "", re.I):
        url = html.unescape(url)
        if _image_ok(url):
            return url
    return None


def page_image(page):
    for pattern in (r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\'][^>]+content=["\']([^"\']+)',
                    r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']og:image["\']'):
        m = re.search(pattern, page, re.I)
        if m and _image_ok(html.unescape(m.group(1))):
            return html.unescape(m.group(1))
    return None


def parse_gleam_links(page):
    """A Gleam-only listing page: each card has its own title link and an Enter link to the sponsor."""
    cards, current = {}, None
    for m in re.finditer(r'<a\b[^>]*?\shref=["\']([^"\']+)["\'][^>]*>([\s\S]*?)</a>', page):
        link, inner = html.unescape(m.group(1)), m.group(2)
        own = re.match(r"(?:https://(?:www\.)?gleamgiveaways\.com)?/giveaways/([\w-]+)/?$", link)
        if own:
            current = cards.setdefault(own.group(1), {"page": "https://gleamgiveaways.com/giveaways/%s/" % own.group(1),
                                                      "title": "", "url": None, "img": None, "value": None})
            alt = re.search(r'<img[^>]+alt=["\']([^"\']+)', inner)
            text = strip_html(inner) or (html.unescape(alt.group(1)) if alt else "")
            if len(text) >= 6 and not re.match(r"(?i)(view|enter|details|read more)", text):
                current["title"] = current["title"] or text[:90]
            current["img"] = current["img"] or first_image(inner)
        elif current and not current["url"] and link.startswith("https://") and \
                (re.match(r"(?i)\W*enter\b", strip_html(inner)) or re.match(r"https://(gleam\.io|wn\.nr)/", link)):
            current["url"] = link
            value = re.search(r"\$(\d[\d,]*(?:\.\d\d)?)", strip_html(page[max(0, m.start() - 600):m.start()]))
            current["value"] = money(value.group(1)) if value else None
    return [dict(c, url=c["url"] or c["page"]) for c in cards.values() if c["title"]]


def coupon_name(title):
    """The item the code is for, without price and code chatter."""
    t = re.sub(r"^\s*\$[\d.,]+\s*(ac\b\s*)?(amazon\b\s*)?", "", strip_html(title), flags=re.I)
    t = re.split(r"\s+(?:w/|with)\s+(?:promo|coupon)?\s*code\b", t, maxsplit=1, flags=re.I)[0]
    name = clean_name(t)
    # A cut-off name is worse than a long one.
    if len(name) < 12 or re.search(r"(?i)\b(for|this|an?|the|with|save)$", name):
        return plain_title(title)
    return name


def instore_name(title):
    return plain_title(re.sub(r"^\W*free\s+", "", strip_html(title), flags=re.I))


def needs_visit(title):
    """Birthday treats and "X at Store" offers are picked up in person, not ordered online."""
    head = strip_html(title)
    if re.search(r"(?i)cash ?back|rebate|ibotta|just pay|by mail|online", head):
        return False
    return bool(re.search(r"(?i)\bbirthday\b|welcome gift", head) or
                re.search(r"\bat (?!Amazon|Home\b|Sugar)[A-Z]", head))
