# SPEC — Send a gift, Chessed registries, Baby & bris, product requests, deliver-after date (2026-12-05)

Owner request: "we need a lot more products available; also copy La'Bayit's features, like being able to send one
gift to a single address for a bris/simcha". La'Bayit (labayitgifts.com) is a store-registry for English speakers
in Israel: registries for Wedding • Baby • Aliyah • Chessed; a shop where anyone sends a single gift to any address
in Israel with a note; "deliver when you're ready"; "don't see a gift? ask us". OurBayis never takes money, so every
feature below ends at the STORE's own page (go_url / affiliate), exactly like registry gifts do today.

House rules (CLAUDE.md, PROJECT_KNOWLEDGE.md): every public string in BOTH T_EN and T_HE; "Shabbos" never "Shabbat";
never "safe/secure/safety", never ranking words (best/top/#1/leading); no new pip dependencies; CSP has no inline
scripts — JS goes in static/app.js; keep CRLF files CRLF (app.py, i18n.py, seed_catalog.json, base.html, items.html,
registry.html, catalog_item.html, compare_group.html, static/app.js, CHANGELOG_AI.md, PROJECT_KNOWLEDGE.md,
TODO_AI.md) and LF files LF (static/style.css, index.html, items_starter.html, guides.py, tests/test_redesign.py);
new files LF. Design: v5 store look (white, Heebo, pill buttons, soft-grey product boxes, pastel bands
--peach/--sky/--sage/--blush); never bring back serif italics, letter-spaced caps, paper props.

## 1. "Send a gift" — one gift to one address, no registry needed
Routes (all public, no login):
- `GET /send` — landing. H1 "Send a gift to a simcha". Lead: "A bris, a kiddush, a wedding, a new home: pick a gift,
  type the family's address, and order it from the store with delivery straight to them." Occasion chips
  (links `?for=<occ>`): bris (Bris / new baby), girl (Kiddush / new baby girl), bar (Bar mitzvah), wedding (Wedding /
  sheva brachos), home (New home / chanukas habayis), chessed (Chessed / hachnasas kallah), any (Just because).
  Below: a grid (store-style product cards, reuse the hx-pcard / gift card look) of up to 24 buyable catalog items
  (active, url, price_nis>0, image preferred) suited to the occasion, each card linking to `/send/<slug>?for=<occ>`,
  plus "See the whole catalog" → /catalog. Mapping occasion → categories (first matching items first, then fill
  from most-wanted): bris/girl → baby, then judaica; bar → judaica; wedding → dining, judaica, kitchen, appliances;
  home → home, kitchen, appliances; chessed → kitchen, bedding, home, appliances; any → most wanted. Order within:
  featured, starter_group set, price. Unknown `for` → any.
- `GET /send/<slug>` — the gift page for one catalog item (404 if inactive or no url). Left: picture, name, price
  line, store. Right: a form "Where should it go?":
  occasion (select, preselected from ?for=), recipient name(s) (required), street & number (required), city
  (required), apartment/floor/entrance (optional), phone for the courier (optional), "From" (your name, required),
  note (textarea, prefilled per occasion and language, e.g. EN bris: "Mazel tov on the bris! Wishing you much
  nachas. — {from}"; HE: "מזל טוב לרגל הברית! שתרוו הרבה נחת. — {from}"; one line per occasion in both languages).
  Submit button "Get the sending steps".
- On submit: NOTHING is stored and nothing is sent anywhere. With JS (static/app.js) the submit is intercepted and
  the steps panel below is filled in-page from the form values (so it works on the static GitHub Pages export too).
  Without JS the form POSTs to `/send/<slug>` (csrf, honeypot `website`, rate-limited like other public POSTs) and
  the server renders the same template with the panel filled. Never put the address in a URL or query string.
- Steps panel ("Your gift is ready to send"):
  1. "Order it at {store}" — button to go_url(item) with go_attrs (affiliate) target=_blank, rel nofollow sponsored.
  2. "At checkout, send it to:" — the formatted address block (name, street, apt, city, phone) + "Copy address"
     button (navigator.clipboard; same copy pattern as the guest gift page's Copy address if one exists).
  3. "Add your note" — the note text + "Copy note"; hint "Paste it in the store's gift-note box, or in the order
     comments."
  4. "Let them know it's coming" — WhatsApp link `https://wa.me/?text=<urlencoded message>` built client-side
     (message: "Mazel tov! A gift is on its way to you from {from}: {item name}.") + "Copy message".
  Under it: "OurBayis doesn't keep this address: it stays on this page in your browser." and "Check the store's
  delivery time against the date of the simcha."
- Entry points: a "Send a gift" link in the header nav (desktop + mobile menu) and in the black cat-bar (after Gift
  ideas); on every product page (/catalog/<slug>) a secondary link "Send it as a gift" → /send/<slug> under the
  main actions; a homepage tools-sec card or link ("Send one gift to a bris or simcha") — keep the homepage's tested
  invariants (5 link-arrow links in tools-sec in a fixed order: ADD a 6th only if test_redesign / other tests allow;
  otherwise put the link in the hx-close or hx-strip instead — read tests/test_home*.py / test_redesign.py first).
- SEO: titles "Send a gift to a simcha in Israel — OurBayis" / per item "Send {name} as a gift — OurBayis";
  meta descriptions in both languages; canonical; hreflang like other pages; add /send to the sitemap.
- Static export (tools/export_static.py): export /send, /send?for=<occ> is NOT exportable as a query — instead also
  serve the occasion pages at `/send/for/<occ>` (same view) and link the chips there; export /send/for/<occ> for the
  7 occasions and /send/<slug> for every active item with a url (EN + HE like other pages).
- Admin insight: count `view:send` / `view:send_item` like other page views (existing per-endpoint counters), and a
  "send_steps" event counter when the steps panel is produced server-side (JS path: fire a tiny POST beacon to
  `/send/<slug>/shown` that only increments a counter — no form data sent). If that is awkward, skip the beacon.

## 2. Chessed registries + clearer baby label
- i18n EVENT_TYPES += "chessed": EN "Chessed / hachnasas kallah", HE "חסד / הכנסת כלה". Registry form shows it; a
  hint under the select when chosen (JS toggle, or always-visible small hint): EN "For a kallah or a family you are
  helping: guests send gifts to the address you give, and you can keep the family's names off the page." HE
  equivalent. Everything else (registry page, og text, dashboard) just works via event_<type> keys — check every
  place that switches on event_type (grep "event_type") and add chessed where needed.
- event_baby label: EN "New baby / bris", HE "תינוק חדש / ברית".

## 3. Category "baby" (Baby & bris)
- i18n CATEGORIES += "baby": (icon "baby", "Baby & bris", "תינוקות וברית"), LAST in order.
- base.html sprite: add `<symbol id="i-baby">` (simple line pram icon in the same stroke style as the other i-*
  icons) and an item drawing `<symbol id="ill-baby">` (pram) matching the existing ill-* line drawings; the category
  drawing for "baby" items without a photo. Add illustration rules: stroller/pram/"עגלת" → ill-baby; crib/cot/
  "מיטת תינוק"/"עריסה" → "ill-crib" (draw it), anything else in baby falls back to the category drawing. In
  tests/test_p2.py `test_every_catalog_item_has_its_own_drawing`, "baby" is NOT in the generic set (its category
  drawing fits), so no change needed there beyond the sprite.
- Everywhere the six categories are listed or switched on, add baby: the cat-bar loop in base.html, catalog filters,
  registry chips, /gifts/<slug> landing (gift_category intro strings for baby, EN+HE), item_know_baby_1..3 (factual
  tips: check the Israeli standard number named on the page for cribs/car seats — never the banned words; strollers:
  fold size and weight vs. stairs and the building's lift; many stores deliver bulky items to the door only),
  room_of("baby") → "bedroom", ITEM_GUIDES (none is fine), list-check / quiz / setup-cost if they enumerate
  categories (keep them working; baby need not be added to the quiz).
- Starter packs: STARTER_GROUPS_ORDER += "baby" (label EN "Baby & bris", HE "תינוקות וברית"). Show the baby group
  on the starter page ONLY when the registry's event_type is "baby" (then FIRST); hide it otherwise.
- Homepage: nothing required beyond the cat-bar; the round "Shop by room" circles may gain baby if room_pics allows
  (optional).

## 4. "Can't find it? Ask us" — product requests
- Table `product_requests` (versioned migration in ob_db.py like the others): id, created_at, text (≤500), link
  (≤2000, optional), email (optional ≤200), lang, status ('new'/'done'), ip_hash or nothing (follow how other
  public forms store/limit). POST `/request-product` (csrf, honeypot, rate limit like contact), redirect back with a
  flash "Thanks, we'll look for it." / Hebrew.
- The form (one textarea "What are you looking for?", optional link, optional email) at the bottom of /catalog,
  /send and /gifts/<slug> pages, as a soft --sky band: "Can't find it? Tell us what you're looking for and we'll try
  to add it."
- /admin: a "Product requests" list (newest first, mark done) linked from the admin nav; manage.py insights shows
  the count of new requests.

## 5. Deliver after (couples not in Israel yet)
- Registry form, delivery section: optional date "Deliver gifts from" (stored in preferences_json as
  `deliver_from`, ISO date). If set and in the future, guests see one line in the claim dialog's buy step and on the
  guest's private gift page: EN "Please time the delivery for {date} or later — the couple is not in yet." HE
  equivalent (with the Hebrew date via the existing simcha_date/hebrew helpers if easy). Past or empty: nothing.
- Dashboard checklist unaffected.

## 6. Merge support for new products
- The merge tooling lives outside the repo; just make sure seed_sync accepts category "baby" (CATEGORIES-driven) and
  that `python manage.py seed-sync` (or whatever imports seed_catalog.json on startup) handles new items + new
  option groups without changes.

## Tests (new file tests/test_send_gift.py, LF; follow conftest helpers)
- /send renders in EN/HE with the 7 occasion chips linking to /send/for/<occ>; /send/for/bris lists baby or judaica
  items first (when present) and every card links to /send/<slug>.
- /send/<slug> 200 for an active item with url; 404 for an unknown slug; the form has csrf + honeypot and no field
  value appears in any href.
- POST /send/<slug> renders the steps with the store link (go url), the address block, the note, a wa.me link; and
  writes NOTHING to the DB (row counts of every table unchanged).
- Product page links to /send/<slug>; header/cat-bar link to /send.
- Chessed event type: create a registry with event_type=chessed; its public page shows the EN/HE label.
- Baby category: a seed item with category baby appears on /gifts/baby and the cat-bar has the link; the starter
  page shows the baby group only for a baby registry.
- Product request: POST stores one row; honeypot filled stores none; admin list shows it.
- deliver_from: set in the future → the line appears in the claim dialog markup; past → absent.
Run: the new test file plus test_redesign.py, test_p2.py, test_catalog_item.py, test_site_quality.py (and any test
file you touched). Do not run the whole suite (the reviewer will).

## Docs
Append to CHANGELOG_AI.md (new top entry "2026-12-05 (Send a gift, Chessed registries, Baby & bris, product
requests, deliver-after)"), a PROJECT_KNOWLEDGE.md paragraph, and TODO_AI.md lines for anything left. Do NOT commit.
