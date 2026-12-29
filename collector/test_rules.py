import json
import unittest
from datetime import datetime, timedelta, timezone

import collect
import rules


class Deals(unittest.TestCase):
    def test_reg_price(self):
        d = rules.parse_deal("Anker Power Bank for $20 + free shipping", "Reg. $50.")
        self.assertEqual((d["price"], d["was"], d["percent"], d["saved"]), (20, 50, 60, 30))

    def test_dollars_off(self):
        d = rules.parse_deal("Sony Headphones for $100", "That's $100 off list.")
        self.assertEqual((d["was"], d["percent"]), (200, 50))

    def test_under_40_dropped(self):
        self.assertIsNone(rules.parse_deal("Thing for $70", "Reg. $100"))

    def test_fake_offers_dropped(self):
        for title in ["Buy 1, get 1 50% off shirts $10", "Free iPhone when you subscribe to Verizon $0.99",
                      "Up to 70% off sale from $5", "Galaxy S26 $99 w/ new line", "Shirt $5 w/ purchase of $50"]:
            self.assertIsNone(rules.parse_deal(title, "Reg. $100"), title)

    def test_off_amount_is_not_the_price(self):
        self.assertIsNone(rules.parse_deal("AirPods Max ($150 off)", "Reg. $249"))

    def test_no_original_price_means_no_deal(self):
        self.assertIsNone(rules.parse_deal("Nice Lamp for $15", "A lamp."))


class Freebies(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(rules.parse_freebie("FREE Dove Sample by Mail", ""), "free")
        self.assertEqual(rules.parse_freebie("Free Bracelet, just pay shipping", ""), "shipping")
        self.assertEqual(rules.parse_freebie("FREE Snack Bar after Ibotta cashback", ""), "cashback")

    def test_not_free(self):
        for title in ["FREE Donut at Dunkin", "Lamp $10 + free shipping", "Free gift with purchase",
                      "Win a TV Sweepstakes - free to enter", "Free Robux", "Charger $9 + Free Shipping w/ Prime or on $35+",
                      "BPA-Free Bottle", "60% Off Canvas + Free Print", "Tide PODS Free & Gentle", "Free Ornament at Michael's", "Select Walmart Stores: Free Cereal"]:
            self.assertIsNone(rules.parse_freebie(title, ""), title)


class Names(unittest.TestCase):
    def test_slop_removed(self):
        self.assertEqual(rules.clean_name("HOT! Amazon Basics 4-Pack T-Shirts ONLY $8 (Reg. $20)"),
                         "Amazon Basics 4-Pack T-Shirts")
        self.assertEqual(rules.clean_name("Triple Savings! Presto Paper Towels for $16"), "Presto Paper Towels")
        self.assertEqual(rules.clean_name("Amazon · Sony WH-1000XM5 Headphones for $199 + free shipping"),
                         "Sony WH-1000XM5 Headphones")
        self.assertEqual(rules.clean_name("Get a FREE Dove Body Wash Sample by Mail!"), "Dove Body Wash Sample")


class FreeNames(unittest.TestCase):
    def test_names(self):
        self.assertEqual(rules.clean_free_name("Request a FREE Bioderma Skincare Sample by Mail"), "Bioderma Skincare Sample")
        self.assertIsNone(rules.clean_free_name("Request a FREE"))
        self.assertIsNone(rules.parse_freebie("FREE 8x10 Photo Print at Walgreens", ""))
        self.assertIsNone(rules.parse_freebie("FREE Audible 4-Month Subscription", ""))


class Giveaways(unittest.TestCase):
    def test_value_and_requirements(self):
        self.assertEqual(rules.parse_value("Grand prize ARV: $5,000"), 5000)
        needs = rules.entry_requirements("Enter your email and phone number.")
        self.assertTrue(rules.is_easy(needs))
        self.assertFalse(rules.is_easy(rules.entry_requirements("Follow us on Instagram and tag a friend")))

    def test_trust(self):
        self.assertTrue(rules.sponsor_trust("https://win.pepsi.com/x", ["pepsi.com"]))
        self.assertFalse(rules.sponsor_trust("https://pepsi.com.evil.io/x", ["pepsi.com"]))


class Dates(unittest.TestCase):
    def test_end_date(self):
        today = datetime(2026, 12, 26, tzinfo=timezone.utc)
        self.assertTrue(rules.parse_end("Sweepstakes ends January 5.", today).startswith("2027-01-05"))
        self.assertTrue(rules.parse_end("Enter through 12/31/26", today).startswith("2026-12-31"))
        self.assertIsNone(rules.parse_end("No date here", today))


class Extras(unittest.TestCase):
    def test_codes(self):
        self.assertEqual(rules.find_code("Apply coupon code SAVE20NOW at checkout"), "SAVE20NOW")
        self.assertIsNone(rules.find_code("Get the code here"))
        self.assertTrue(rules.PRIVATE_CODE.search("Leaked employee code"))

    def test_instore(self):
        self.assertTrue(rules.parse_instore("FREE Donut at Dunkin Today", ""))
        self.assertFalse(rules.parse_instore("Free Burger with purchase at Wendy's", ""))
        self.assertFalse(rules.parse_instore("FREE Dove Sample by Mail", ""))

    def test_penny_list(self):
        page = "<h3>Snacks</h3><ul><li>Hot Fries, 2 oz – UPC 028400778558</li></ul><h2>New Markdowns</h2><li>X 999999999999</li>"
        self.assertEqual(rules.parse_penny_list(page), [("Hot Fries, 2 oz", "028400778558")])

    def test_gleam_links(self):
        page = ('<a href="/giveaways/vr/"><img src="https://x.io/a.jpg" alt="Win VR Glasses"></a><p>$500</p>'
                '<a href="https://wn.nr/abc">Enter</a>')
        got = rules.parse_gleam_links(page)[0]
        self.assertEqual((got["title"], got["value"], got["url"]), ("Win VR Glasses", 500, "https://wn.nr/abc"))

    def test_store_pickup_is_not_free(self):
        self.assertFalse(rules.parse_instore("Santa Hats $5 + Free Store Pickup at Kohl's", ""))


class Sources(unittest.TestCase):
    """Run whole sources on made-up pages, so a coding slip can't silently empty the app."""

    def setUp(self):
        self.real = collect.fetch

    def tearDown(self):
        collect.fetch = self.real

    def test_feed(self):
        feed = ("<rss><channel><item><title>Anker Power Bank for $20 w/ code SAVE20NOW</title>"
                "<link>https://a.example/1</link><description>Reg. $50.</description></item></channel></rss>")
        collect.fetch = lambda url: feed.encode()
        got = collect.from_rss({"name": "x", "kind": "deals", "url": "https://a.example/f"}, [], {})
        self.assertEqual(sorted(i["tab"] for i in got), ["coupon", "deal"])

    def test_store(self):
        product = {"title": "Desk Lamp", "handle": "lamp", "product_type": "Lamps", "images": [{"src": "https://a.example/l.jpg"}],
                   "variants": [{"available": True, "price": "20", "compare_at_price": "50"}]}
        collect.fetch = lambda url: json.dumps({"products": [product]}).encode()
        got = collect.from_shopify({"brand": "B", "domain": "a.example", "category": "Home"})
        self.assertEqual(got[0]["img"], "https://a.example/l.jpg?width=240")


class BrokenFeeds(unittest.TestCase):
    def test_bad_character(self):
        raw = b"<rss><channel></wrong><item><title>Tea & Cake</title><link>https://a.example/1</link></item></channel></rss>"
        self.assertEqual([p["title"] for p in collect.feed_items(raw)], ["Tea & Cake"])


class InPersonOnly(unittest.TestCase):
    def test_store_and_birthday(self):
        for title in ["FREE Cookie at Great American Cookies", "FREE Birthday Frozen Custard Shake"]:
            self.assertIsNone(rules.parse_freebie(title, ""), title)
            self.assertTrue(rules.parse_instore(title, ""), title)
        self.assertEqual(rules.parse_freebie("FREE Snack at Walmart after cash back", ""), "cashback")
        self.assertFalse(rules.parse_instore("MCoBeauty is B1G1 FREE at Kroger", ""))


class Merge(unittest.TestCase):
    def test_first_seen_kept_and_stale_dropped(self):
        now = datetime.now(timezone.utc)
        old_day = (now - timedelta(days=2)).isoformat()
        stale = (now - timedelta(days=30)).isoformat()
        old = [{"id": "a", "tab": "deal", "seen": old_day, "last": old_day},
               {"id": "b", "tab": "deal", "seen": stale, "last": stale}]
        got = collect.merge(old, [{"id": "a", "tab": "deal"}], now)
        self.assertEqual([(i["id"], i["seen"]) for i in got], [("a", old_day)])


if __name__ == "__main__":
    unittest.main()
