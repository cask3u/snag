# Snag

Real deals (40%+ off), online freebies and giveaways in one phone app.

## Put it on your phone (one time)

1. On github.com open this repo → **Settings** → scroll to the bottom → **Change visibility** → **Public**.
   (Free GitHub accounts can only host a website from a public repo. Nothing personal is stored here.)
2. **Settings** → **Pages** → under *Build and deployment*, set **Source** to **GitHub Actions**.
3. **Actions** tab → **Update Snag** → **Run workflow**. Wait a few minutes.
4. On your phone open **https://cask3u.github.io/snag/**
   - iPhone (Safari): Share → **Add to Home Screen**
   - Android (Chrome): ⋮ → **Add to Home screen**

It refreshes itself about every 2 hours. Saved and hidden items stay on your phone only.

## The tabs

- **Deals, Free, Giveaways** (includes Gleam), **In-person** (store freebies and Dollar General penny items)
- **Search**: everything at once, coupon codes, saved (heart), hidden (crossed-out eye) and your watchlist

## How it decides what gets in

- **Deals:** needs a price *and* something to compare it with, at least 40% apart. Buy-one-get-one, phone-plan
  "freebies", spend-X offers and "up to X% off" sales are thrown out.
- **Free:** online only. "Just pay shipping" and "free after cashback" are labelled.
- **Giveaways:** "Verified sponsor" only when the entry link lands on a trusted company or government site.
  Everything else says "Not verified".

## Changing things

Sources, stores and trusted sponsors are listed in `collector/sources.json`.

## Not included, on purpose or because it isn't possible

- Instagram, TikTok, Facebook, X: no free, permitted way to read them automatically.
- Reddit: closed anonymous feed access in late 2026.
- Hip2Save: its site says its content can't be reused without written permission.
- Any site whose robots.txt or block page says no automated reading.
