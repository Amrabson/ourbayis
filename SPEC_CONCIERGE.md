# SPEC — "We'll order it for you": concierge requests for guests abroad (2026-12-07)

Why: Israeli store checkouts are hard for family abroad (Israeli ID number fields, Hebrew pages, foreign cards turned
down). The owner wants to test whether those guests will pay a clear service fee to have the gift ordered for them.
This batch builds ONLY the request side: the site still never takes payment. A guest asks; the owner (or a registered
business partner) emails a payment link by hand, then places the order. If guests use it, payment can come later.

House rules (CLAUDE.md, PROJECT_KNOWLEDGE.md): every public string in BOTH T_EN and T_HE (natural Hebrew); "Shabbos",
never "Shabbat"; never safe/safety/secure, never best/top/#1/leading; the site never processes payments and never
shows a card field; CSP: no inline scripts (JS in static/app.js); no new dependencies; CRLF files stay CRLF (app.py,
i18n.py, base.html, registry.html, catalog_item.html, app.js, privacy.html? — check each file's endings), LF files LF
(style.css, index.html, send*.html, new files). v5 store look (white, Heebo, pill buttons, soft-grey product boxes,
pastel bands). Reuse existing helpers: csrf, honeypot `website`, is_spam, DB rate limits, send_mail / the mail outbox,
fmt_money / currency estimates, gift_media, price_line, simcha_date, ext_url, versioned migrations in ob_db.py.

## Settings (env, with defaults; read once like other OB_* settings)
- OB_CONCIERGE (default "1"): "0" hides every concierge button and makes the routes 404.
- OB_CONCIERGE_FEE_PCT (default 8) and OB_CONCIERGE_FEE_MIN (default 35, shekels): fee = max(MIN, round(price*PCT/100)).
- OB_CONCIERGE_TO (default: the existing owner/admin notification address the app already uses for contact or
  concierge/Shana requests — read how /shana or /contact notify the owner and reuse it).

## Data: migration 41 `concierge_requests`
id, created_at, status ('new' | 'quoted' | 'paid' | 'ordered' | 'delivered' | 'cancelled'), catalog_id, registry_id
(nullable), claim_id (nullable), occasion, item_price_nis (at request time), fee_nis, guest_name, guest_email,
guest_phone, guest_country, recipient_name, street, apt, city, recipient_phone, note (gift note), currency (ILS/USD/
GBP/EUR — the guest's preference for the payment link), lang, admin_note, store_order_ref, updated_at.
Privacy: when a request reaches 'delivered' or 'cancelled', clear street, apt, city and recipient_phone (keep the rest
for the owner's records). Mention this on the privacy page (EN+HE short paragraph).

## Guest flow
1. Entry points (only when OB_CONCIERGE != "0" and the item is active, has a store url and a price, and is not
   unavailable):
   - product page /catalog/<slug>: under the main actions, a soft --sky box: "Buying from abroad? We'll order it for
     you" + one line ("You pay the item price plus a service fee of about ₪{fee}; we order it from {store} and have
     it delivered.") + button "Have us order it" -> /concierge/<slug>.
   - the send-a-gift steps panel (/send/<slug>): a line after step 1, "Rather not order it yourself? We'll do it for
     you" -> /concierge/<slug>?for=<occ> (server-rendered and in the JS-filled panel).
   - the registry guest gift dialog (claim modal on /r/<slug>) for store items: a small link under the store button,
     "Ordering from abroad? Have us order it" -> /concierge/<item-slug>?reg=<registry slug>&ri=<registry item id>.
     Only for catalog items (not custom links / cash funds / chip-in).
2. GET /concierge/<slug>: the item (picture, name, price line, store) beside a form, in the send_item.html layout:
   - About you: name *, email *, phone/WhatsApp (optional), country (optional), currency for the payment link (select:
     USD, GBP, EUR, ILS; default from the visitor's display currency if the site has one).
   - Where it goes: when `reg` is given and valid, show "Delivered to {couple names}, at the address they gave us"
     and ask NO address (the registry's delivery note is used by the owner); else recipient name *, street *, city *,
     apartment, recipient phone.
   - Gift note (textarea, optional; prefilled like the send page for `for=<occ>` if present).
   - A summary box: item price ₪X + service fee ₪Y = about ₪Z (≈ $ in the chosen currency using the site's estimate
     helper), and the plain promise text: "Nothing is charged now. We'll email you the total and a payment link within
     one working day. We order the gift only after you pay. If the price at the store has changed, we tell you first."
   - Checkbox * "I understand the service fee and that OurBayis orders the gift on my behalf." Submit "Send my
     request".
3. POST /concierge/<slug>: csrf, honeypot, DB rate limit (like contact). Validate (email format, required fields,
   lengths). Store the row (fee computed server-side from the current catalog price, never from the form). If from a
   registry item: also create a normal reservation for that registry item with the guest's name/email exactly as the
   claim dialog's "reserve" does (reuse that code path — do not duplicate its logic), so other guests see it reserved;
   store claim_id. Then email the guest a confirmation (their language; what they asked for, the estimate, the promise
   text) and the owner a notification (English, with a link to the admin page) through the existing mail mechanism.
   Redirect to GET /concierge/thanks?id=<id>&t=<token> (or render a thanks page) — no personal data in the URL beyond
   an opaque id + token; simplest: render the thanks page directly on POST success (PRG not required if the codebase
   doesn't use it for similar forms — follow the codebase).
4. Thanks page: "Request received" + what happens next (3 short steps) + link back.

## Owner side
- /admin/concierge: list newest first with status filter chips; each row: date, item (link), price, fee, guest name/
  email/country, currency, registry (link) or recipient city, status. Row detail page /admin/concierge/<id>: every
  field, the registry's delivery note when registry_id is set, buttons to move status (quoted, paid, ordered,
  delivered, cancelled), fields admin_note and store_order_ref (save), a "copy email text" block with a ready-made
  quote email (EN/HE by the request's lang) the owner can paste into their own email with the payment link.
  Cancelling a registry-linked request also cancels its reservation (reuse the existing cancel/release path).
- Link from the admin nav; count of 'new' requests on /admin home and in `manage.py insights`.
- Funnel counters: view:concierge_page, concierge_request (no PII).

## Tests: tests/test_concierge.py (LF)
- Buttons appear on product page / send panel / registry dialog only for buyable catalog items, and nowhere with
  OB_CONCIERGE=0 (routes 404 then).
- GET form shows the fee estimate (fee = max(min, pct)); registry variant shows no address fields.
- POST stores a row with server-computed fee (a tampered fee field is ignored), sends both emails (outbox rows),
  rejects missing consent / bad email / honeypot; rate limit.
- Registry variant creates a reservation; cancelling from admin releases it.
- delivered/cancelled clears address fields.
- Admin pages require admin; status changes work; quote text renders in EN and HE.
- No personal data appears in any URL the flow produces.
- Banned-word scan over the new strings (EN+HE).
Run the new file + files covering code you touched (catalog item, send, registry/claim, admin, mail, privacy, a11y,
site quality). Do not run the whole suite.

## Docs
CHANGELOG_AI.md new top entry "2026-12-07 (we'll order it for you: concierge requests)"; PROJECT_KNOWLEDGE.md section;
DEPLOY_AI.md: the three env settings and the owner's manual steps (quote email -> payment link from a registered
business -> order -> mark statuses); TODO_AI.md: "Owner: decide who sends payment links (needs a registered Israeli
business; check visa/tax rules with an accountant) before announcing the service".
