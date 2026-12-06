# SPEC — Seasonal collections (2026-12-08)

Curated, bilingual product collections (after The Knot's "edits" and store "shop the season" pages), with the coming
Yom Tov featured on the homepage by the Hebrew calendar. Goal: timely, searchable landing pages that lead to products
(affiliate clicks), registries and Send a gift.

House rules (CLAUDE.md, PROJECT_KNOWLEDGE.md): all public text in BOTH T_EN and T_HE (or bilingual fields in the data
module, like guides.py); "Shabbos" never "Shabbat"; never safe/safety/secure, never best/top/#1/leading; never rule on
halacha ("ask your rav"); no inline scripts (CSP); no new dependencies; CRLF files stay CRLF (app.py, i18n.py,
base.html, catalog/registry templates, app.js, CHANGELOG/PROJECT_KNOWLEDGE/TODO), LF files LF (style.css, index.html,
guides.py, new files). v5 store look: white, Heebo, pill buttons, soft-grey product boxes, pastel bands
(--peach/--sky/--sage/--blush). Never bring back serif italics, letter-spaced caps or paper props.

## Data: ob_collections.py (new, LF — NOT "collections.py", that shadows the stdlib)
COLLECTIONS = list of dicts:
- slug, icon (an existing sprite symbol id), title/title_he, intro/intro_he (2–3 plain sentences: what the collection
  is for and what to check; no prices, no store claims), meta/meta_he (one sentence for the meta description).
- rules: {"keys": [seed_keys, shown first, in this order], "match": [lowercase words matched against name, name_he,
  seed_key], "starter_group": optional starter_group value, "categories": optional list (limits "match")}.
- season (optional): {"month": Hebrew month number as ob_hebcal numbers it, "day": day, "weeks_before": N, "days_after": M}
  = the Yom Tov's first day; the collection is "in season" from N weeks before to M days after it, in the current or
  next Hebrew year (use ob_hebcal.from_hebrew / to_hebrew; read ob_hebcal.py for the month numbering and leap years).
Initial collections (pick the explicit keys by reading seed_catalog.json; only active items):
1. pesach-kitchen — "A Pesach kitchen": Pesach pots/dinnerware, seder plate, seder covers, matzah cover, plus "pesach",
   "seder", "matz", "haggad" matches; intro: a couple kashers or keeps separate Pesach things (ask your rav what to
   kasher and what to buy new), pots, dishes, a seder plate. season: 15 Nisan, 10 weeks before, 8 days after.
2. shabbos-table — "The Shabbos table": candlesticks, kiddush cups/fountain, challah boards/covers/knives, urn, platta,
   tablecloths, havdalah, bentchers, candle trays, Shabbos lamp/timer. No season (always listed; never featured).
3. sukkos — "Sukkos": the sukkah, esrog boxes, folding table and chairs for guests, extension cords (lights), plus
   "sukk", "esrog". season: 15 Tishrei, 6 weeks before, 8 days after.
4. chanukah — "Chanukah": menorahs, the oil kit, plus "menorah", "chanukah". season: 25 Kislev, 5 weeks before, 7 days
   after.
5. first-week — "The first week in a new apartment": starter_group "first_week" items. No season.
Each collection shows at most 48 items: explicit keys first, then matches; buyable (url, price, not unavailable) before
the rest.

## Routes and pages
- GET /collections — index: a card per collection (title, intro's first sentence, 3 product pictures, item count);
  the in-season one(s) first with a "Coming up" tag.
- GET /collections/<slug> — pastel head band (title, intro), then the product grid using the SAME card macro and
  add-to-registry / signup behaviour as /gifts/<slug> (read gift_category.html and reuse it), then "Compare before you
  choose" links for any option_group with 2+ items in the collection (compare_url), a "Send one of these as a gift"
  link to /send, and the request band (_request.html). 404 for an unknown slug.
- SEO: <title> "<title> — gifts for a home in Israel | OurBayis" style like gift_category; meta description from
  `meta`; canonical + hreflang like other pages; BreadcrumbList JSON-LD (Gift ideas › Collections › <title>); add both
  routes to the sitemap; tools/export_static.py exports /collections and every /collections/<slug> (EN + HE).
- Links in: the /gift-ideas page (a "Collections" row of links), the footer's links list, the guides index (one line),
  and product pages: if an item belongs to an in-season collection, a small "Part of: <collection title>" link under
  the main actions (optional — only if it's cheap; compute membership without loading every collection per request).
- Homepage: when a collection is in season, a band right after the hero's start section (before "Most-wanted gifts")
  — "Coming up: <title>" (EN) / "בקרוב: <title_he>" + the date of the Yom Tov in the visitor's language (use the site's
  date helpers) + 4 product pictures from the collection + a button "See the collection". Nothing when none is in
  season. Use a pastel band in the v5 style. (The static export bakes the band in on the day it is built.)
- i18n keys for the fixed UI strings (EN+HE): collections_title, collections_intro, coll_coming_up, coll_see, coll_part_of,
  coll_compare_h, coll_send_link, coll_count, nav link label, etc.

## Tests: tests/test_collections.py (LF)
- every collection resolves to >= 3 active items in the real seed; every explicit key exists in seed_catalog.json;
- /collections and each /collections/<slug> render in EN and HE (200), unknown slug 404; title/meta are per-collection;
- grid cards link to /catalog/<slug> items; compare links only for groups with 2+ items present;
- season logic with fixed dates (monkeypatch "today"): e.g. 1 March 2027 -> pesach-kitchen in season (Pesach 5787 is
  22 April 2027 — verify with ob_hebcal), 1 June 2027 -> none of pesach/sukkos/chanukah; Chanukah window in December;
- homepage shows the "Coming up" band only when something is in season (monkeypatch today both ways);
- banned-word scan over every collection text (EN+HE), like the guides test does.
Run the new file plus tests for files you touched (gift ideas, home/redesign, guides, site quality, a11y, sitemap if
any). Do not run the whole suite.

## Docs
CHANGELOG_AI.md new top entry "2026-12-08, round 2 (seasonal collections)"; PROJECT_KNOWLEDGE.md paragraph; TODO_AI.md
line ("native Hebrew read of the collection texts"). Do NOT edit seed_catalog.json (another process adds products).
Do NOT commit. Do NOT use any browser tool.
