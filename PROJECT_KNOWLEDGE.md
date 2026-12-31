# OurBayis — Project Knowledge

**Read this first instead of re-scanning the repo.** Keep this file, CHANGELOG_AI.md, and TODO_AI.md updated when making changes.

## What day it is (2026-12-31)
- **The site's day is Israel's.** The server's clock is UTC, two or three hours behind, so `date.today()` is yesterday until two or three in the morning. In app.py it's `_today()`. A time out of the database is UTC: `fmt_date(stamp)`
  for people (**give it whole, not `[:10]`**), `il_date(stamp)` for the ISO day, `il_time(stamp)` on the operator's pages ("2027-01-12 00:30"), the last two also as filters in templates. They, `il_now` and `utc_to_il` are in `ob_hebcal.py`.
  Comparing two stamps with each other stays in UTC. /admin/insights counts by UTC days, as its counters are kept.
- `tests/test_israel_date.py` looks for `date.today()` and cut stamps. Tests run with `TZ=Asia/Jerusalem` (conftest.py), so `date.today()` in a test is the site's day.
- To see the site on another day: `libfaketime` with `FAKETIME_TIMESTAMP_FILE` moves the clock of a running script (SQLite's too). That's how seven months of the daily task were run, day by day, to read what each person gets.

## Heard, not seen (2026-12-31)
- Somebody with a screen reader goes from button to button. **A button that stands once for every gift, guest or question says which one**: `aria-label` = the words on it, then " — " and whose it is ("It arrived — Rivka, Kettle").
  `_of` in `gift_row` (dashboard.html), `whose()` in thanks.html and questions.html. `tests/test_read_aloud.py` looks for two buttons of the same name that do different things.
- What a button opens comes after it on the page, not before it (`data-mine-open` in `_mine_row.html`). The order on the screen is CSS (`order`).
- `copied(btn)` in app.js: "Copied" on a button that copies, said aloud too. The line that's read out is put inside the `<dialog>` when there is one, since the rest of the page is silent then. No `aria-label` on such a button: the new words wouldn't be heard.
- To look at it: Playwright and CDP `Accessibility.getFullAXTree`, and a MutationObserver on `[aria-live], [role=status], [role=alert]` for what's announced after a press.

## Long words and links in what people typed (2026-12-31)
- `html, body` have `overflow-x: clip`, so what's wider than the screen is gone, not a scroll away. A couple pastes a link into "Colour, size or model", a guest into a message. `body` has `overflow-wrap: break-word`, and `bdi`, `.bdi` and
  `[dir="auto"]` have `anywhere` (near the end of style.css): **put what people typed in one of those three**. In a flex row `break-word` isn't enough, because the box still asks for the width of its longest word.

## What people type and paste (2026-12-31, migration 83)
- **Marks nobody sees.** Text copied out of WhatsApp, a phone's contacts or Word has direction marks around it (U+202A, U+200F ...), and phone numbers have hyphens and spaces that don't break. `ob_security.plain(text)` takes them off.
  `as_it_looks` (before every request) does it for the boxes in `PLAIN_BOXES`: addresses, links, numbers, places. **A new email, phone, link or amount box goes on that list** (a test looks through the templates).
  Not for names, messages and passwords. app.js does the same while typing, since the browser would refuse the address before we see it, and takes the address out of "Rivka Stern <rivka@example.com>".
- **Amounts.** `ob_money.typed_number(raw)` turns what's typed into plain digits: "₪1,299.90", "1.299,90", "36,50", "250 ש״ח"; "" for anything else. Never `.replace(",", "")` on an amount: on a French keyboard the comma is the
  decimal point. `form_price` rounds to whole shekels (89.90 is 90), so a price box is `step="any" inputmode="decimal"`. Chip-in amounts and a fund's goal are whole shekels.
- **A link in a sentence**: `link_in(text)`. **Messages copied together**: `ob_match.chat_text(text)` takes off "[31/12, 10:22] Rivka:"; for the add box and the list of homes. `tests/test_typed_and_pasted.py`.

## A page the browser translates (2026-12-31)
- A guest from France reads the site in French this way. What must stay as it is has `translate="no"`: the delivery address, the couple's names where they stand by themselves, bank and payment details, the site's name. Put it on a new place
  that shows one of them. Every `<option>` has a `value`, because without one the form sends the words shown, translated. `tests/test_browser_translated.py`.

## In the guest's own calendar (2026-12-30)
- `ob_ics.py` writes .ics files (all-day events only, folded and escaped by RFC 5545) and Google Calendar's "add this event" link. All-day, so a guest abroad sees the same date.
- `/r/<slug>/simcha.ics` (not for a draft, only while the date is today or later) and `/g/<token>/calendar.ics` (the guest's gift: the buying day, with a reminder at nine, and the simcha; 404 for a cancelled
  one or one that ran out). `simcha_cal` (registry page, inside the remind block) and `guest_cal` (guest's page) give the two links. `buy_by_day(claim)`: the day before the hold ends in Israel, back past
  `il_rest_day`, never before `_today()`; None for cash, money toward a gift and anything not reserved. `_buy_event` also leaves it out while the couple may not want the gift (removed, hidden or closed, and not
  `still_wanted`), and the file has none for a gift we order.
- **Never the guest's own link (`/g/<token>`) in a calendar entry**: it's the key to the reservation, and calendars are synced and shared. The gift's entry links to the registry and says it's one-time.
- The Google link sends the couple's names and the gift's name to Google only when the guest presses it. `tests/test_calendar.py`.

## WhatsApp to a guest, and reminders that wait (2026-12-31, migration 82)
- `wa_number` makes the best number it can; `wa_sure` says whether it's what the guest wrote (a country code typed, or the country they wrote). A WhatsApp button of an order sends at once only to a sure number;
  otherwise the form needs `number_ok` = that number, from the operator's tick.
- `ob_mail.enqueue(..., about="remind:<claim ids>")` for every reminder to a guest about gifts they hold. `attempt()` and the outbox's Retry ask `ob_mail.still_due` first, and a reminder whose gifts are no longer
  held is `dropped`. A new reminder about a reserved gift should pass `about` too. The reminder a guest asked for has `about="simcha:<registry id>:<date>"`: dropped once the registry is hidden or closed, or the date is
  another. `tests/test_review_20261231.py`.

## Look (v5, 2026-11-30)
Store-like, after the owner asked for a redesign that doesn't look AI-generated (model: The Knot's registry page; Bloomingdale's for the create/find cards). The v5 layer at the END of static/style.css sets the tokens (white, `--ink` #141414, `--accent` #c4314b, Heebo, 16-24px radii, pill buttons) and switches off the older v3/v4 decoration; earlier layers stay but lose. Don't reintroduce serif italics, letter-spaced capitals, paper props or grid-paper backgrounds, nor boxes with a stripe down one side, a dashed or a double frame (the last ones went on 2026-12-28; `test_typing_direction.py` checks): a panel is flat, `--gold-soft` or `--paper-deep`, 14-20px corners. The font is our own copy
(2026-12-27): `static/fonts/heebo-*.woff2`, one variable file per script, declared at the top of the v5 layer and preloaded in base.html. Nothing on a page may wait for another company's
server: when Google's didn't answer (a filter, a bad line), the page stayed blank. A changed font file needs a new name (it's cached for a year by its plain address). Homepage = templates/index.html (hx-* classes): product-table hero (HERO_KEYS), inline sign-up + find cards (#hx-start), stores, steps (`route-sec`), feature rows, tools (`tools-sec`, 5 links, tested order), rooms (`rooms-sec`), Shana band, FAQ, close. Guest name/email are remembered in localStorage (`ob_guest`, app.js). v5.1 (same day) added The Knot store's rows: black `.cat-bar`
under the header + `.hdr-find` search, most-wanted carousel (`#hx-mw-track`), round room pictures, brands
(`brand_tiles`, Universe first), room mosaic, pastel tokens `--peach/--sky/--sage/--blush`, product thumbnails on
the couple's starter and items pages and in the gift dialog. Share cards: tools/make_og_cards.py. v5.2: the couple's
page hero is `.reg-hero` (pastel band + status card with "See the registry" / "Send a cash gift"); the product page
has a phone add bar (`#item-bar`, shown by app.js once `#item-actions` scrolls away).

The rest of the look (2026-12-29): the emails, the icons (`tools/make_icons.py`: the header's house on a black tile), the QR codes and the drawings in place of a picture (`#ill-*`, #5c5c5c =
`--ink-soft`) have the v5 colours too. `test_site_quality.py` fails on the old navy, gold or parchment in any template, script or drawing.

## Emails: how they look, when they go, how they stop (2026-12-29, migration 78)
- **Look**: `templates/email/base.html`, filled by `ob_mailhtml.render_mail_html` (tables and inline styles, since mail programs drop the rest; `test_mail_html.py` allows only colours of the v5
  layer). The first button is filled, the others outlined, so **the first button must be what the email asks for**: `notify_owner` puts "Add the address" / "Add more gifts" before the dashboard when the
  text has that link. An address that got a button isn't printed in the designed part; the plain-text part has it. The gift's name stands beside its picture, so the picture's alt is empty.
  `/admin/mail-preview` shows the common ones.
- **Nothing automatic on Shabbos or Yom Tov**: `manage.py daily` leaves out `REST_JOBS` while `il_rest_now()` (in Israel, from three in the afternoon on the eve). A new job that writes to people goes on that
  list (`test_rest_days.py` checks). What falls due on those days goes out before them, where a day later is too late: `il_rest_ahead()` in `send_hold_endings` and `send_guest_reminders`.
  Emails that answer something a person just did go out at once, any day.
- **Not when it's tried again either** (2026-12-31, migration 84): manage.py sets `ob_mail.by_itself` while one of `REST_JOBS` runs, and `enqueue` writes it on the row. An email that failed on Friday, or didn't fit in the day's 200, waits until
  after Shabbos: `due`, `flush` and `send_waiting` take `resting=il_rest_now()`.
- **"Unsubscribe" in the mail program**: `ob_mail.enqueue(..., unsub=<address>)` -> `mail_outbox.unsub` -> the List-Unsubscribe headers. Only for the weekly summary and the nudges (`digest_off_url`). The mail
  program's server sends a POST with no cookies, so `csrf_protect` lets `List-Unsubscribe=One-Click` through to `digest_off` alone; the signed address says who it is. A long header goes in with
  `set_raw`: set the usual way Python encodes it and no mail program can read it.

## A reserved gift that the couple removes or changes (2026-12-29, migration 81)
- A guest who reserved a gift and hasn't bought it goes by what they saw. When that's no longer right, the overview asks the couple, and the guest gets an email only if the couple says so.
- **Off the registry**: `holds_in_doubt(db, reg)` = such claims on a gift that was removed (`archived=1`), or all of them once the registry is closed or hidden (draft). `#holds` on the overview, `POST /dashboard/holds`
  (`do=keep` -> `claims.still_wanted=1`; `do=off` -> cancelled, `_tell_released`, one email to each guest). Until it's answered `remind-claims` doesn't remind them to buy it. `gone=True`: the account is being deleted, and all of
  them are told. Not in it: reported or paid gifts, and what the couple wrote down themselves (`gift_told`: no `expires_at`).
- **Changed**: `_note_change` (saving a gift's page) marks the claims (`changed_at`) when one of `WHAT_TO_BUY` is different. `changed_gifts` -> `#changed` on the overview, `POST /dashboard/changed`. The guest's pages say it too, until
  the couple answers "No need". A new way of changing a gift that can be reserved has to call it.
- **When we're the ones to order it** the operator is told instead: `_note_change`, `_removed_but_paid`, and a warning on the order's page. An unpaid one can be cancelled from `#holds` (`_concierge_couple_off`, `others` =
  the rest of that order, in one email).
- An email to a guest links to the registry only while it's open (`_reg_open`): a hidden one is a 404 for them. The same on their pages.
- `tests/test_not_wanted.py`, `tests/test_what_they_asked_for.py`.

## "They'd like: white, 160×200" (2026-12-29)
- `registry_items.variant` = "Colour, size or model you want (guests see this)". **It has to be on every page where somebody buys the gift**: `want_line(item)` in `_cards.html` (in `gift_facts` already) on the guest's page, the basket, the
  basket's page and every order form; `couple_wants(db, row)` for a request, on the order's page, in the operator's emails and in the packet, also for the other gifts of the same cart.
- Guests' emails say that there is such a request and that it's on their page, not what it is: no email to a guest carries what the couple typed.

## An account with several registries (2026-12-29, migration 80)
- One is active (`session["rid"]`, always set through `_make_active`), and a page of another one stays open in a second tab. **What is done on a page goes to the registry the page was opened for**: the
  `csrf_token` of every page is `<token>.<registry id>` (`page_token`), `csrf_protect` keeps the number in `g.page_rid`, and `user_registry()` makes that one active the first time a route asks. A registry that
  isn't theirs any more is refused (400, nothing saved). So a route of the couple's gets its registry from `user_registry()`, before it draws a page. Nothing to do in a new form: the usual hidden field is enough.
- **A link in an email to the couple** is `couple_url(reg, endpoint, lang)`, not `mail_url`: with several registries it carries `?rid=`. `open_right_registry` reads it on pages that need a log-in, makes that one active and takes
  it out of the address; `login_required` keeps it through the log-in. The page of one gift (`item_id`) opens its own registry. `own_link(reg, endpoint)` is for links from `/r/<slug>` to the couple's pages.
- `users.last_reg` = the one used last, which opens after logging in; without it an open one comes before a closed one. From the first page on a browser keeps its own (`_active_registry` puts it in `session["rid"]`), so
  switching on one phone doesn't change the other.
- Which one it is stands over the couple's menu (`.couple-reg`, `reg_switch(..., named=True)`) and in the shop's bar. Only with more than one. `tests/test_right_registry.py`.

## Older phones, dark mode, high contrast (2026-12-30)
- Many filtered phones never get a newer browser, and an old iPad stops at iOS 12. What they don't know they leave out, so **style.css has no `inset`, `inset-inline` or `padding-/margin-/border-inline` and `-block`**: write
  top/right/bottom/left, and `padding-left` + `padding-right` or `-inline-start` + `-inline-end`. A place given with `inset-inline-start/-end` is given once more, for both directions, in `@supports not (inset: 0)` near the
  end of the file. `:has()` and `:is()` may only make something nicer: without them the page still has to work (a rule with one of them in its list goes whole).
- They have no `gap` in a flex row (a grid has it). `flexGap` at the end of app.js puts the space on the parts, only in such a browser. Nothing to do in a new page.
- app.js stays in the old syntax: no `=>`, `let`, `const`, `?.`, no template strings. One word an old phone can't read and none of it runs.
- **A phone's dark mode and Windows high contrast change or leave out backgrounds.** An icon is an svg with `currentColor`, never a box with a background (the menu button was, and disappeared). What only a background shows (chosen,
  how far) is in the list under `@media (forced-colors: active)`.
- To look at it: Playwright with style.css passed through a filter that takes out what the old browser doesn't know; CDP `Emulation.setAutoDarkModeOverride`; `forcedColors: "active"` (not with fullPage pictures, they
  come out in the usual colours). `tests/test_older_phones.py` names what's missing.

## In sight: without a mouse, and on a phone held sideways (2026-12-30)
- What Tab or a link to a part of the page leads to keeps clear of the header (`--under-head`, 8.5rem: the header with the row of categories is 121px) and of a bar at the bottom (`--over-bar`), by `scroll-margin` on
  every link, button and box in `main`, the footer and a `dialog`: the block "In sight" near the end of style.css. **A section on a public page that a link jumps to gets `scroll-margin-top: var(--under-head)`**, not a
  number. The buttons of a new sticky bar at the bottom go in the list with `scroll-margin-bottom: 0`. The couple's own pages have a header that goes up with the page.
- A screen lower than 480px (a phone held sideways, a page zoomed far in): the header isn't sticky, and the open menu scrolls by itself (`max-height: calc(100dvh - 100%)`, 100% = the header's row).
- app.js puts right after Tab what the browser leaves half out of sight (a long text box, a date, a link in the black bar).
- A button that was pressed and has nothing more to do gets `aria-disabled`, not `disabled`: a switched-off button loses its place, and Tab starts from the top of the page.
- To look at it: Playwright with `reducedMotion: "reduce"` (otherwise the page is still moving), press Tab, and ask `elementFromPoint` what stands there. `tests/test_in_sight.py`.

## "Seen 12 times" (2026-12-30)
- `registries.views` counts visits by people (`_is_a_visit`): not programs (`is_bot`: WhatsApp fetches the page for its picture before anybody has the message), not us, and not a guest who comes back from a gift, the basket, an order or a question. "Share your
  registry" on the overview's list and the email to a couple nobody has visited (`nudge_for`) go by it. `tests/test_seen.py`.

## On paper (2026-12-29)
- All the general print rules are the last block of style.css and have to stay last. New bar at the bottom of the screen: add it there. `.print-only` = only on paper (the registry's address under its gifts).
- **Hide a thing with `clip-path`, never by moving it off the page.** `.hp` (the anti-spam box) was at `inset-inline-start: -9999px`: in a right-to-left page the paper got that wide, Chrome shrank it, and half of every
  Hebrew page with a form was missing. To look at a page: `page.pdf({format: "A4"})` in Playwright, in both languages, then `pdftoppm`. `tests/test_on_paper.py`.

## Two phones, one address, a slip in an email (2026-12-29)
- **A form that writes a whole row** (the settings, one gift's page) carries `seen` = `seen_marks(shown)`: a short mark of what each box held when the page was opened. `only_changed(f, now)` puts today's value in
  every box this person left alone, before anything is checked, so a payment link added on the other phone doesn't ask for a password here. `settings_shown(reg)` = what the boxes hold, as a browser sends them
  untouched (a select without a value sends its first option). **A new box in the settings goes in `SETTINGS_PARTS`, one on the gift's page in `ITEM_NAMES`**, or the old behaviour is back for it. The date is on the page
  twice: `_hebrew_picked`. `_flash_both` names the parts. `tests/test_two_phones.py`: `fields(page)` is what a browser sends.
- **Limits**: `rate_limited(bucket, limit, per)` is for a visitor (`_visitor()`: the account, else the session, hashed), and `ONE_ADDRESS` = 6 times that for the internet address, since a yeshiva or a filter has one for
  everybody. `shared=1`: by address alone. What guards one account or inbox goes by that and not by who asks: `login_fail`, `forgot_to`, `_mailed_enough(email)` (every form that emails links to a typed address).
- **"Did you mean ...?"**: `mailSlip` in app.js, for every `input[type=email]` without `data-as-is` (the log-in). The words are in `<template id="mail-slip">` in base.html. A real mail company one letter away from
  another goes in `MAIL_REAL`.

## A form sent twice, and Back (2026-12-29, migration 79)
- `sent_key()` is the key of a form that gives, asks or orders: the hidden `form_key` of its page **and** what the form asks for. The hidden key alone isn't enough: Back on a phone brings the page as it was
  left (the browser keeps it in memory), key and all, and the next gift chosen on it was dropped as "sent already". Every route that reads `form_key` goes through it; a new one must too. `same` = the fields
  that may differ in a repeat (the message, the email); `same=()` = only an identical form is a repeat (orders, where a corrected address is a new request).
- **`_sent_before(db, form_key)` is asked first by every route that gives or orders**, inside the transaction where there is one: what this form already made, and `_basket_done` leads to it. It reads the
  database (`claims.idempotency_key`, `claim_groups.form_key`, `concierge_requests.form_key` on every row of an order, `pools.form_key`), not the session: on a bad line the gift is written down, the answer
  never arrives and its cookies don't either. Without the session it makes a signed link (`gift_page_token`). A cancelled one gives its key back, so the same form can give it again. A new route
  that makes a gift or an order passes `form_key=` to `_insert_claim` / `_concierge_insert`, and one that asks before its transaction asks again inside it with `_once(db, form_key)`; `tests/test_lost_answer.py` (`bad_line()`) sends each form twice without the first answer.
- **Whoever has a form's key is led to the guest's page**, so it goes in no file, email or page of the couple's (`account_export` leaves out `idempotency_key`; until 2026-12-30 it didn't).
- Back instead of again: app.js keeps the page's key for the tab (`sessionStorage` "ob_sent") from the moment a form is sent until a gift's own page or a message comes. If the registry opens first, it asks
  `/sent/<key>` and goes to the gift's page, because the registry would only show the gift as taken.
- `[data-fresh]` (the registry): coming Back after something was sent from it, app.js loads it again, so the gift is marked as taken and its window is closed. Only on a page opened by GET, or the
  browser asks whether to send the form again. Playwright switches this kind of Back off: launch `/opt/pw-browsers/chromium` with `--headless=new` and without `--disable-back-forward-cache` to try it.

## Reminders to pay, money, links given out, nudges (2026-12-27, migration 73)
- `remind_unpaid_orders(db)` -> `_remind_now` (reads concierge_log: quotes and reminders, by email or WhatsApp; two reminders per quote) -> `_concierge_remind`, shared with the admin's button.
  `concierge_flag` "chase" waits 8 days when the order has a `pay_link` (the site reminds them), 3 without one.
- `/admin/money`: `money_months(db)`. An order counts in the month of its first 'status:ordered' log line: `concierge_money_view().kept`, or the fee until both amounts are recorded.
  `income` = money typed in by the owner. Both pages are owner-only (not in `HELPER_PAGES`).
- **The amounts fill themselves in** (2026-12-28): `link_asks(link)` reads "73USD" out of a PayPal.me link. `_note_paid` writes it to `paid_minor` when an order is marked paid (one
  payment for several gifts is shared out by their totals; a typed amount stays; `_concierge_quote_out` clears it, since a new link starts from nothing). "Save the store's order
  number" also takes `store_paid_nis` (`_store_charge`: agorot are rounded; several homes in one order share it). With both there, `kept` takes the place of the fee.
- `/admin/sources`: `?from=<code>` on any page -> `note_source()` puts `session["src"]` (first of the visit, no bots, kept through `_fresh_session`) -> `users.src`, `concierge_requests.src`.
  An order counts for a link when the guest came through it or the couple did. "Remove" only sets `closed`.
- `nudge_couples(db)`: `nudge_for(db, user)` is the rule and returns (kind, words); `NUDGES[words]` is the page it leads to. `none` and `draft` are other words for the kinds `gifts` and
  `share` (nothing on the registry yet; nobody else can open it). `users.nudged` = the kinds already sent, `users.digest` the switch.
- `wrong_method` (405): a GET of a button's address goes up the path to the nearest page. A new POST-only route needs nothing for it.
- base.html: `_own` (couple_menu() isn't empty) = the short footer.

## Ordering for a guest: paying right away, "I've paid", needed by (2026-12-27, migration 72)
- **What the payment page asks for** (2026-12-28): the guest pays in their own currency, so every text beside a payment link says it: `_asks_text(link, lang)` ("$62", "" for shekels or a
  link that doesn't say) in `_concierge_pay.html`, the quote and the reminder; `_asks_or_total(due)` ("$62 (₪229)") for us. The total is "about" (`conc_sum_total`) only while we haven't checked it.
- **`paid_or_says(order)`** is the rule for who may cancel: once an order is paid for, or the guest says so (`paid_said`), only we can. The couple, the guest, a "no" to a new price and a
  deleted account all ask it. A new way of cancelling an order must too. When something changed after they said it (`said_changed`), the page says not to pay again and that we'll write.
- `_pay_now_ok(items, exact, total, reg)` is the one rule for when a payment link may go out with nobody looking (used by the forms for their promise, `pay_now`, and after sending).
  `_pay_now(db, row, reg)` applies it from `_concierge_mails` / `_concierge_mails_many`, so every way of ordering has it; then the guest gets the quote instead of "we received your request".
  Off unless `OB_CONCIERGE_PAY_NOW` (the most shekels) and `OB_CONCIERGE_PAYPALME` are set. The site still takes no payment: it's the owner's own PayPal.me link.
- `_concierge_quote_out` sends a quote and moves its rows to 'quoted'; the admin's "Send the quote" uses it too.
- `paid_said` (`/o/<token>/paid`): the guest's word only. Flag "paid" in `concierge_flag`; `cancel_unpaid_orders` leaves it alone; a new quote or "Nothing came in" clears it.
- `need_by`: read from the form in `_concierge_insert` through `_need_by()` (None = a date that can't be; every order route checks it). An order with a date never gets the link by itself.
- `_ask_address_paid`: once per order (log kind 'mail:address'), when it's marked paid. `_again_details`: `?again=<order token>` fills in the guest's own details, never the other family's, and
  only in the browser that sent the order (`session["conc_done"]`): the order's page is made to be shared and shows no email or phone number. Keep it so.
- `current_lang()` is always English under /admin.
- **The number for WhatsApp** (2026-12-30): `wa_number(phone, country)`, always with what the guest wrote as their country. People type their number as at home, and "(917) 555-1234" was opened as it stood: 91 is India.
  "" = it could be several countries, and then there's no button and the order says why. The country names it knows are in `DIAL_CODES`. `tests/test_phone_abroad.py`.
- **Several gifts, one order at the store** (2026-12-28): `_concierge_one_cart(db, row)` = the gifts asked for together, from the same store, that are ready to order (paid, nothing owed, the agreed price,
  the reservation still good). The packet lists them and ticks them under the store's order number (`with`); `admin_concierge_ordered` checks them again, shares the charge out by price (`_share_out`) and
  `_concierge_claims_ordered(db, ids)` sends the couple one email, `mail_order_sent` / `mail_order_sent_many`, with the store and the day. `_concierge_same_box` = what one email to the guest covers,
  for "ordered" and "delivered" (`conc_upd_*_many_*`), without what they were told before. `_concierge_came_with` = the boxes beside "It arrived", never ticked beforehand: marking as delivered deletes the
  address. On a gift that's already ordered the same form corrects the number and the day, for the others of that store order too (ticked; `all` for homes); the charge typed there is that gift's own share.
  From then on (once there's a number) "Note to self" has no number and day of its own: they were in two forms, and a change in one gift split the order. A date in an email to a guest is `format_date` ("5 January 2027"): `eta_text` ("05.01.2027") reads as May to an American and is for the admin side only.
- `notify_owner`: any of its words can be `{"en": ..., "he": ...}`.
- `_mine_row.html`: on a phone with JS (`.is-live`) the controls are folded until `.is-open`.

## Several homes, remembering a simcha, the Setup page (2026-12-26, migration 71)
- **One gift to several homes** (`/send/several`, `/send/several/<slug>`): the same gift to 2-40 homes. Step 1 the homes (typed or pasted; `ob_homes.parse` reads commas
  or a spreadsheet's tabs), step 2 the total and who it's from. Nothing is stored between the steps: the list travels in a hidden field (`pack`/`unpack`).
  One `concierge_requests` row per home, `homes=1`, tied by `together`, paid for once. Every home has its own delivery. The first home's fee is the usual one, the others
  `_homes_fee` (`OB_CONCIERGE_FEE_HOME`, 20 shekels, or the percentage if that's more). A changed price is asked and agreed once for all homes (`_concierge_same`).
  In the admin, marking a home ordered opens the next; "all" marks the rest with the same store order. Emails to the giver never list the addresses.
- **An order of several, followed as one** (2026-12-27; homes, a basket, a set): `_concierge_rest(db, row)` = the others still on, also from the page of a cancelled
  one. `/o/<token>` lists them, with their stage once they're ordered or delivered, and the whole total until it's quoted. "It's ordered" / "It's delivered" emails name
  the home (`_concierge_for_home`); homes under one store order number and date get one "it's ordered" email (`_concierge_same_box`). The new-price email takes its
  total from `_concierge_price_question`, as the page does: never add it up a second time. `/concierge/find` sends one line per order.
- **Remember a simcha** (`/remember`): `simcha_dates`, one email 21 days before (`DATE_BEFORE`). Nothing goes out until the owner of the address says yes on
  `/remember/<token>` (signed email, a private path), and the email asking for that repeats nothing anyone typed. Unconfirmed dates go after 7 days. Birthdays and anniversaries come back
  every year on the Hebrew date (`_date_next`, which copes with Adar and the 30th); others are deleted once sent. `manage.py remind-dates`, in `daily`; never on Shabbos or Yom Tov.
  A Hebrew day and month are enough (`_date_from_hebrew`; the selects are `hdate_day_month` in `_date.html`, shared with the registry form). Dates added within the hour
  share one "is it you?" email, unless the same date is sent again. `_dates_forget`: with an address's last date its emails leave the outbox too.
- **What has a last day** (`forget_old`, `manage.py forget-old`, in `daily` before the backup): friends' pages 180 days, link requests 30, admin invites 7. A new table
  with a promised last day goes in there.
- **Setup** (`/admin/setup`, owner only): `setup_rows(db)` says what's missing before opening, what's worth doing and what works. Never a setting's value. `manage.py daily`
  writes each job's last run to `job_runs`; `/admin` says so when the daily task has stopped.

- **A gift to order for a couple with no address yet** (2026-12-27): `reg_address(reg, lang)` decides what's said. The guest's form and emails use `conc_*_none`
  in place of "at the address they gave us"; every email to the couple about a gift we're to order ends with `_ask_address(reg)`; the couple's next step on the
  dashboard is the address, before the checklist and also when the registry is closed (`order_address` on a gift). In the admin the flag of a paid order says it (`NO_ADDRESS`).

## Running the site with someone, giving with friends (2026-12-26, migration 70)
- **Roles**: `admins.role` is `owner` (default, `manage.py create-admin`) or `helper` (joined by a link from `/admin/people`). `admin_required` lets a helper
  into the endpoints in `HELPER_PAGES` only, so a new admin page is the owner's until it's named there. `admin_owner()` (Jinja too) for parts of a page.
  Templates a helper can open must not link to owner pages (`test_team.py` checks).
- **Invites**: `admin_invites` keeps the token's hash; the link is shown once (via the session) and lives 7 days. A helper's `session_ver` starts at a random number,
  so an old cookie of a removed person can't fit a new one with the same name.
- **An order's page** (2026-12-27, `admin_concierge_detail.html`): the parts are `{% set %}` blocks put in order by status. `early` (new or quoted, price unchanged): the quote
  first, the packet folded at the end. Quoted and ordered have a box with the one button that comes next (`.adm-now-first`). A changed price is settled in the packet, so
  then it stays on top. An email the operator should send next needs a link in that box, or it's out of sight.
- **Menu**: `ADMIN_MENU` / `admin_menu()` in the shape of `couple_menu()`, drawn by the same markup in base.html. Pages opened from another go in `ADMIN_PAGES`.
  `/admin` (`admin_home`) = `concierge_todo_rows` + open messages + `lines` (counts that are zero don't show).
- **Who**: `taken_by` (a username) on a request, for all gifts ordered together. `_concierge_log` fills `who` from the admin session. `admin_team()` = more than one admin.
- **Giving with friends** ("pools"): `pools` = what (`goods` catalog ids, `set_slug`, `registry_id`, `ritem_id`) and who collects (name, email, pay link, currency);
  `pool_people` = name, amount, paid. Two signed links, nothing stored: `/together/<token>` for friends, `/together/mine/<token>` for the organizer; one can't be turned
  into the other. `_pool_view` gives both pages their state: open, ordered, delivered, taken (someone gave the registry gift), gone (can't be ordered).
  The goal is today's full price with delivery and fee, in the pool's currency. "Have us order it" sends name, email and a signed note on with a 307 (`_concierge_typed`,
  as from a gift's window), and `_pool_ordered` in `_concierge_insert` ties the order to the page through `session["pool"]`. A cancelled order opens it again.
  Friends see names, never amounts or the order's page. Emails (made / enough) go to the organizer only and hold nothing anyone typed. Rows go after `POOL_DAYS` (180).
  2026-12-28 (m74): a friend's part goes in -> `said` (they sent it) -> `paid` (the organizer has it; from then only the organizer changes it). `_pool_changed` after any amount
  changes: "enough" by email right away, otherwise `news=1` for the daily `pool_mails` (also when someone leaves, and once it's ordered) (`mailed` = "by"/"over" already sent). Amounts are capped by what's left. `_pool_instead` = other gifts
  when theirs is taken or gone. `pay` is a link to a known service, `how` is plain text (no links) that friends see after joining. `/together` = `together_gifts`, filtered in app.js.
  `pools_collecting(db, reg_id)` = registry gifts friends are collecting for: guests see a line, the couple doesn't.
  m75: `pool_people.words` -> `_pool_card` puts them on the card (the order form's note, at most CONCIERGE_NOTE_MAX). `pool_givers(db, claim_id)` = everyone who gave a claim that came from
  such a page; the thank-you note greets them all and friends who joined read `claims.thanks_note` on their page. `_said_name` = a gift's name without its measurements, for notes and messages.
  A gift on a registry is NOT held while friends collect; the page says when someone else gave it. The couple's own chip-in (`chip_in`) is separate: that money goes to them.
- **The state of a page** follows all its orders (`_pool_orders`: one, or one per gift of a set): `asked` (we have the request; nobody may be told it's ordered), `ordered` once any of it is,
  `delivered` when all of it is. It's `open` again only when every one was cancelled. `_POOL_ORDERS` is the same rule in SQL, for `pool_givers` (one claim) and `registry_givers` (a registry's:
  the couple's overview, thank-yous, gifts file and keepsake name everyone). Only a set counts by `together`: the rest of a basket isn't the friends'.
- **A friend's way back** (2026-12-28): `session["pool_in"]` knows them until the browser is closed. `data-my-gift` is their own `/together/in/<token>` (page id and row id, signed), kept in
  localStorage; app.js follows it when the page doesn't know them (`data-tog-key`). It ends on the address everybody has, with `?in=1`, or `?in=0` when they're no longer on the page, and then app.js
  forgets it. Never put a friend's own link in the address bar: people pass that on. A name that's already on the page is refused, so nobody joins twice from another phone.
- States `taken` and `gone` (it can't be given any more): neither page may ask anyone to pay, and both say to sort out money already sent. In `ordered`/`delivered` a friend can still
  pay their part, since the organizer has paid for everyone.

## Easier for guests (2026-12-25, migration 67)
- **Registry page**: open gifts in the first `.gift-grid`, given ones in `<details id="reg-taken">` (`taken_n`; open when nothing else is left). A card
  carries `state-reserved/reported/received`. app.js `regCards()` reads both grids; a search opens the fold when the match is in it.
- **Nothing left to give** (`open_n` = 0: all taken, or no gifts yet; 2026-12-27): `.reg-none` with "Choose a gift" (something else) and "Send a cash gift"; no filters, budget
  helper, rooms or second "something else" under it. The couple is told in the email about the last gift: `notify_owner` adds `mail_last_gift` to the
  emails in `TAKEN_MAILS` when `_nothing_left(db, reg)` (not when closed, nor after the simcha). A new email about a gift being taken goes in `TAKEN_MAILS`.
- **Basket**: with 2+ gifts that have a choice, `give_all` (buy/cash/order/each) is read before each `give_<id>` (`_basket_lines`, `BASKET_WAYS`).
  `_basket_all(lines)` decides which one is checked. A gift we can't order keeps its own way (`.only-if-order` note).
- **Ask the couple for their link**: `/find/ask` (`find_ask`) -> `link_asks` [m67], matched by `_couples_by_name` (needs two names; public or
  unlisted, never drafts or closed ones; at most `LOOKING_MAX`). The answer to the guest is the same whether or not there is such a couple: never
  show a name, a count or a different message there. The couple answers on the dashboard (`/registry/looking`, `link_answer`). Kept `LOOKING_DAYS`.
  The guest's email has only our words and the link.
- **Gift sets** (`ob_sets.py`; `/sets`, `/sets/<slug>`, `/sets/<slug>/order`, `?to=<registry slug>` for a couple): one store per set, because each store
  charges its own delivery (IKEA from 290 shekels, so no IKEA sets). `gift_sets(db, occ, off)` drops what can't be ordered and hides a set under
  `MIN_GOODS`. Orders are ordinary `concierge_requests` tied by `together`, with `one_fee=1`: `_concierge_figures(goods, one_fee=True)` shares one fee out by
  price, and `_concierge_refee(row, price)` is the only right way to recompute a request's fee.
- Shelves and type pages put `availability='unavailable'` last (`_cat_rows`), like the catalog's default order; a budget's shelf leaves it out when there's enough else.
- **Types** (`ob_types.py`): the kinds of thing in each category, found by words in option_group / seed_key / name. `/gifts/<cat>` = a shelf of `SHELF` per
  type, `/gifts/<cat>/<type>` = all of it. New catalog items sort themselves; `test_types.py` fails if more than 4 in a category fit no type.
- **Keilim** (`/registry/keilim`, `keilim_rows`): `home_rows` filtered by `KEILIM` (types) and `KEILIM_JUDAICA`; marks live on `home_records`. Never say what
  needs toiveling: the default is "Not yet", and it's their rav's question.
- **Something else**: `/r/<slug>/something-else` (`gift_else`) -> `/concierge/<item>?to=<slug>` -> a claim on a registry_items row with
  **`archived=3`** ("never on the registry, chosen by a guest"). "On the registry" is still `archived=0`; "removed by the couple" is `archived IN
  (1,2)`. Off with the preference `no_else` or when `else_ok(reg)` says no. A cancelled order frees the gift.
- **Thank-yous**: one `<details class="thanks-fold" id="thanks-<anchor>">` per note inside an `<article>`, the first open.
- **Dear delivery** (2026-12-28): `ob_delivery.dear(store, price, item)` = the published charge when it is 100+ shekels and at least half the price (IKEA), else 0;
  Jinja `dear_delivery(item)`. The gift's window then checks "send the money". `one_parcel` = would share its store's delivery. Basket: `_basket_delivery(lines)`
  (charge per store), `_basket_same` ("Also from"), a submit button `name="add"` handled beside `remove` in `basket_page`; the page then says what the press did (`did`, `basket_did()` in basket.html), with Undo after a removal. It stands after the form's first
  button, since Enter in a text box presses that one. app.js `[data-basket-with]`.
- **One "It arrived" for what came together**: `_mark_came_with` puts `came_with` on the first row of the overview; `claim_confirm` takes `with` ids,
  checked by `_arrived_with` (same key of `gave_together`, still held, not one we were asked to order and haven't yet: marking it closes the order).
- **One note for gifts that came together** (2026-12-28): `gave_together(db, reg_id)` = {claim id: key} from `claims.given_with` (m77: a basket with gifts the guest buys and gifts we order),
  `claims.group_id` (a basket) or `concierge_requests.together` (a set, an order of several).
  `_thanks_gifts` makes one entry of them, the first gift with all of them in `all`; the form names the others in `with`, and `_thanked_with` checks them. The note is written on each claim, so every
  page of the guest's has it (`/b/` shows it once). `notes_to_write` is the one count of what's waiting. `do=undo` takes a thank-you back; without it the button only ever marks.
- **The words for the card of a gift we order** (2026-12-28, m76): `concierge_requests.note` until it's ordered, then `_card_words_kept` puts them in `claims.message` too, so the overview, the
  thank-yous, the gifts file and the keepsake have them like any guest's message. A new way for an ordered gift to move on must call it. Once per card: not when the same guest's words
  already came with another gift. Of gifts ordered together only the first request has the note; `_card_words_on` (in `_concierge_one_left`) passes it on when that one is cancelled.
- **List check** spells out only the budgets and rooms with a gap.

## Picks and product cards (v7, 2026-12-21)
- `plus_btn` (round "+") and `add_btn` (with words) in `_cards.html` are the only add buttons for catalog products.
  `data-plus="add"`: has a registry, goes straight on. `data-plus="pick"`: no registry yet, kept in
  `session["pending_add"]` by `_pick_json` (JSON only; the plain form still queues and goes to sign-up).
- `pick_ids()` is None for someone with a registry. `picks` / `pick_bar` come from `inject_globals`; the bar shows on
  `PICK_PAGES`. `_save_picks` applies them at log-in, `registry_new` after sign-up; both flash `pick_saved`
  ("The 3 gifts you picked are on your registry.").
- Hebrew notes that name a product put it after a colon ("בחרתם: {item}", "ברשימה שלכם עכשיו: {item}"): a verb right
  after the name ("{item} נבחר") is wrong for every feminine product. `tests/test_hebrew_item_notes.py` checks it.
- `_maybe_track_first_gifts(db, rid, added)`: every path that adds several gifts at once passes how many, and the
  `first_gifts` count fires when they take the registry from under 5 to 5 or more.
- `tests/test_css_dead.py`: every `hx-*` / `room(s)-*` class in style.css must be used by a template, app.js, app.py or
  tools/make_og_cards.py (classes built from a variable: `room-hit-`, `hx-tile-`). Delete the CSS with the section.
- app.js sends the requests one at a time: each response carries the updated session cookie, so two at once would lose one.
- One door for each thing (2026-12-26): planning is `/checklist`, browsing for a gift is `/gift-ideas` (budget, sets, seasons, rooms). Don't add another index page or homepage row for
  either; add to those. On the homepage `.hx-give` lists the ways to give with "Have us order it" first. The footer is three groups: couples, guests, OurBayis.
- **The owner likes the two picture-and-text rows on the homepage** (`.hx-feature`: money, sharing a big gift with a real fridge picture). They were taken out on 2026-12-26 and
  asked back the next day. Keep them, below the brands.
- **"Most-wanted gifts" follows real use** (`most_wanted_items`, 2026-12-27): the past year's registries (1 point each), gifts really given and orders without a registry (2 each).
  A gift needs `WANTED_MIN` = 3 different couples or buyers to move up; the rest stay in the hand-picked order (`featured`, starter pack, `sort`). One per option group.
- The homepage shows each room once. Don't add rows that repeat rooms or equal cards of tools.

## Questions, thank-you notes, budget helper (v13, 2026-12-24)
- `questions`: `ask_couple` (guest) -> `registry_questions` (couple) -> `question_page` (`/q/<token>`, the token hashed or a signed id, like
  `/g/`). `shown=1` puts question and answer on the gift, never the name.
- **Emails to guests never carry text the couple typed** (answers, thank-you notes): only "it's there" and the link. Anyone can open a registry and
  type any address on it, so an email with free text could be used to send anything to anyone. Keep it that way.
- `claims.thanks_note` is set by `claim_thanked` only with `send=1`; the guest's pages show it while `thanked` is on. "Undo" takes `thanked` off
  and keeps the words, which the thank-you page starts from again; ticking off without a note clears them. `POST /claim/<id>/note`
  (`claim_note`) corrects a note that's up, without a second email. For a gift we order the note is on the order's page (`/o/`).
- A removed gift that a guest asked about is never deleted (`items_manage`): `questions.item_id` would become NULL, and an answer shown to
  everyone would move from the gift to the registry as a whole. While the gift is off the registry nobody but the guest sees the answer.
- Ways to give in a gift's window: `give=buy|cash|order`. `order` reserves nothing: `claim_item` answers 307 to `concierge_reg_url`, and
  `_concierge_typed` fills the order form. The words that change with the choice are CSS (`.go-std`/`.go-order`), no script.
- Budget helper: `[data-fit]` in app.js, from the cards' `data-price`, `data-wanted`, `data-chip-left`; it presses the basket's own "+" buttons.
- Chip-in and funds are gated on `reg_cash_ok` (payment link, Israeli account or Zelle/US account), no longer on `reg_pay_links`.
- `ob_security.rate_limited` forgets events after an hour: a longer window than 3600 doesn't work.

## Own link, giving together, picks, receipts (v12, 2026-12-24)
- **A registry's slug can change.** Look one up through `current_slug(db, slug)`; `follow_old_link` (before_request) does it for every `/r/<slug>...`
  route: GET redirects, POST is served under the present slug. Never key stored data by slug: the guest's browser keeps gifts and
  baskets by registry id (`data-reg`, `data-basket`, and `data-basket-sync` on the pages that empty or rewrite the basket).
- `link_taken` checks registries, `registry_links` (earlier addresses) and `retired_links` (SHA-256 of a deleted account's addresses).
  Guests send money on these pages, so an address must never pass to someone else. `account_delete` fills `retired_links`; any new way of deleting
  a registry must do the same. Only the owner changes the link.
- `guest_names` (`/g/`) and `basket_names` (`/b/`, every gift that wasn't cancelled) edit `claims.guest_name` itself through `_save_names` (up to 200
  characters), so the list, thank-you note, card and keepsake need nothing extra. Not once any of the gifts was thanked for. A basket carries its message on
  one claim. Both pages draw it with `_gift_from.html`. `split_offer` = the ready messages, only while the hold lasts; they carry the
  registry's link, never the private `/g/` one.
- `picks_page`: `session["pending_add"]`; `?g=12-45` shows someone else's shortlist (catalog ids only).
- Ids out of a form or a link go through `_row_id(raw)` (0 for junk). A `try` around `int()` isn't enough: 25 digits are a number to Python and an error to SQLite. `isdigit()` accepts "²",
  which `int()` doesn't: use `re.fullmatch(r"[0-9]{1,5}", raw)`. `tests/test_odd_input.py`.
- The couple's city is typed once. Pages show it with `city_name(city)` (`ob_packet.city_shown`): Hebrew on a Hebrew page and English on an English one when we know the city, else as typed.
  `city_he` is another thing, the name in a store's list ("תל אביב-יפו"), for orders.
- **Hebrew and English on one line** (2026-12-28): a number after a name in English letters is drawn as part of the name ("Cory, 6 קערות" had the 6 before Cory). `pick()` puts an unseen mark after the name
  (`he_order`), so take every bilingual text through `pick()` / `pick_he()`, never `x['name_he'] if rtl ...` (a test checks the templates). The database keeps the text as typed. Anything else that comes before
  a number and can be in the other language (a store, a guest's name) goes in a `<bdi>`. `tests/test_he_order.py`.
- Text boxes get their direction from what's typed in them, all in one place at the end of app.js. Give a new box a `dir` only when it never changes (`ltr` for emails, links, account numbers).
- An `aria-label` on a link or button holds the words seen on it, with what it's about after them ("Open in store — Kettle"). `test_a11y.py` checks.
- `home_rows` = received claims (not cash or chip-in) left-joined to `home_records`, plus records of their own. `item_bought` adds one
  with how many they bought (`qty`, m61), putting the gift back removes it when nothing was written on it. `warranties_ending` feeds the dashboard and `digest_lines`.

## Swap, what's left, sold out (v11, 2026-12-24)
- `item_swap`: archives the old row and adds a new one with the couple's settings copied over; it never rewrites the old row, because a cancelled claim still names
  it. `swap_options` = same `option_group`, buyable now. Checked again inside `write_txn`.
- `gifts_left(db, reg)`: open gifts by store (funds excluded; a chip-in gift costs only the rest). `item_bought` archives with `archived=1` (kept
  for "Put it back"; 2 would be deleted after an hour), or lowers `qty_wanted` to what guests already gave. `is_fund(item)` tells a fund from a gift
  with no link: same `kind`, but only a fund has an empty `price_status`.
- "You bought these" on that page = `bought_rows(db, reg)`; `POST /registry/left/<record>/back` (`bought_back`) puts the gift, or the quantity, back. Not
  offered once a warranty or a receipt is written on it, nor when the gift was removed later for another reason (`created_at` before
  `removed_at`). `_put_back` is shared with `items_restore`.
- `sold_out_gifts(db, reg)`: catalog's stock flag, not the copy's; skips a gift whose link the couple changed (`url` in `overrides`). In the
  weekly summary it is only added to an email that goes out anyway.
- `starter_order(reg)`: the starter lists offered to this registry (baby only for a baby registry). Anchors: `#pack-<group>`.

## Giving and running a registry (v10, 2026-12-24)
- `pay_url(url, minor, currency)` / `paypal_base(url)` (app.py, Jinja globals): the couple's own paypal.me link with the amount filled
  in. Only a bare `paypal.me/<name>` gets one; every other link is returned as written. The site still never handles money.
  Only for `PAYPAL_CURRENCIES`: PayPal has no rand, so a guest in ZAR gets the plain link and a line saying why (`data-pay-cur`,
  `data-pay-nocur` in the cash window). A currency can have its own amounts to pick from: `data-<code>` on `[data-cash-picks]`.
- Cash window (`registry.html`, `[data-cash-flow]`): the amount fields sit above the pay buttons and belong to `#cash-form` through
  `form="cash-form"`. Don't wrap the whole window in one form: "Show Zelle details" (`us_block`) is a form of its own.
- "Your gifts": `/g/`, `/b/`, `/q/` (a question) and `/o/` (an order, also from its "request received" page) carry `data-my-gift`; app.js keeps
  `{u, k, s, n, h, c}` in localStorage `ob_mine` (at most 40) and fills `_your_gifts.html` on `/r/<slug>`, `/find`, `/my-gifts`, `/concierge/find` and
  404. `data-gone` (cancelled) and a dead private link remove an entry. A new kind of private page must also be added to the pattern in
  app.js `load()`, which drops every other address, and to `PRIVATE_PATHS`. `data-key` (`g12`, `b3`, `q5`, `o7`) says it's the same gift when the
  link is written differently (first link, signed link); gifts ordered together are one line (`_concierge_keep`).
- Dashboard: `queues` has five groups (awaiting_confirm, unthanked, waiting, done, closed) that cover every claim exactly once;
  `gift_row` draws one gift.
- `form[data-guard]` (registry settings) shows `[data-unsaved]` and asks before leaving with unsaved changes. When the server sends the
  form back with something to correct it's `data-guard="unsaved"`: nothing in it was saved.

## Search, cards, browsing pages (v8, 2026-12-24)
- `site_search(q)` is the one search: `_gift_matches` (the catalog's own clause and order, then `ob_match.ranked`), `find_registries`
  (public only; a match by sound is dropped when gifts match), comparisons and guides by word start. `/search` is the page
  (noindex), `/search/suggest` the JSON the header box draws (app.js). `/find` stays for couples only.
- Nothing found: `/search` says a couple may open their registry only by link, and has the "Can't find it?" band. `_request.html` takes
  `req_text` (the words searched, typed in already; also on `/catalog`) and `req_next` (where to come back to).
- Header on a phone (up to 520px): logo, magnifier, language, menu button, one row. The currency is in the menu (`.nav-cur`). Two
  rows put the open menu over its own button. Measure at 320 and 375px in Hebrew before adding anything to `.header-side`.
- `/card`, `/g/<token>/card`, `/b/<token>/card` → `card.html`. The canvas is the card: preview, saved picture and print are the same
  image. Keep it free of any request with what the guest wrote (a test checks). Colours: `CARD_COLOURS`, art: `static/covers/`.
- The card has three `mode`s in `_card_page`: gift, thanks (`thanks_card_page`, words from `_thanks_note`) and share (`share_picture`,
  with `/dashboard/qr.svg` drawn on the canvas). A new use should be a mode, not another canvas.
  `CARD_KINDS` needs every key of `EVENT_TYPES`: an unknown one opens as "other", which says "Mazal tov!" (wrong for a chessed registry).
- Tick lists: `_starter_card.html` (`starter_card`, and `linked_row` where the name opens the gift's page). Quantity shows once ticked (CSS `:has`).
- `.pic-alt` right after a store picture is the drawing shown when that picture fails to load. Many guests have an internet filter that blocks the stores' pictures, so this isn't rare: a box made for a
  picture always gets one (`test_store_pictures.py` checks the templates).
- `guides.TOPICS` files each guide under a topic; an unfiled one lands under the first. `_band_picks` chooses the four gifts per budget.
- A find box over any plain list: `data-list-find="#list"` on its label, `data-find` on the rows, `data-list-none` on the empty note.
- No ornamental numbers beside headings or questions, anywhere (a test checks the templates).

## Registry v6 (2026-12-21, SPEC_REGISTRY_V6.md)
- **Guest page** (`registry.html`, `_cards.html`): gifts first. On a phone two across, picture on top, one button
  ("Gift this" / "Chip in" / "Send the money"); model, price check and notes are in the gift window. The black store
  menu is off registry pages (`{% block cat_bar %}` in base.html is overridden empty). Filters fold behind a button on
  a phone. Taken gifts go to the end (`registry()`), otherwise the couple's order (`item_order(reg)`).
- **Gift basket** [m55 `claim_groups`, `claims.group_id`]: "+" on a card puts its id in localStorage
  (`ob_basket_<registry id>`, this browser only; emptied by the page `_basket_done` leads to, `?done=1`). `/r/<slug>/basket` works out prices, stock and routes on the server and
  saves all or nothing; each gift is still its own claim, so holds, cancelling and the dashboard work as before. The
  guest gets one private page `/b/<token>` grouped by store (token hashed, like `/g/`; both are in `PRIVATE_PATHS`:
  no-store, noindex), the couple one email, `remind-claims` sends one reminder. A basket of one uses the `/g/` page.
  No payment happens on the site: store links and the couple's own payment links only.
  A line can also be `give_<id>=order` (we order it; `concierge_ritem` says whether we can). Then the POST first answers with
  `basket_order.html` (full price, phone, currency, the tick; nothing kept yet) and that page posts the whole basket again with
  `step=order`. Everything is reserved in the one transaction; the ordered gifts stay out of the `/b/` page, which would tell
  the guest to buy them. As many of a gift as the guest picked. See "Round 12" and "Round 13" under the concierge.
- **Covers** [m56 `registries.cover`]: keys in `ob_covers.py`, drawings `static/covers/<key>.svg` made by
  `tools/make_covers.py` (edit the script and re-run it, a test compares them), colours in the v6 part of style.css,
  names `cover_<key>` in i18n. `blush` = plain. No people in them. Also on `/dashboard/print`.
- **The couple's list saves as it changes** (`items.html`, `_mine_row.html`, end of app.js): the same forms go by
  fetch with `X-Requested-With: fetch` and the route answers in JSON (`wants_json()`); without the script they redirect
  as before. `registry_items.archived`: 0 on the registry, 1 removed but a guest's gift points at it, 2 removed and
  nobody reserved it (deleted an hour after `removed_at`, by `items_manage`). So "is it on the registry" must always say
  `archived=0`. `/registry/items/<id>/restore` is undo; adding a removed catalog gift brings its old row back.
- **Own order** [m56 `registries.own_order`, `registry_items.position`]: set by dragging or the arrow keys
  (`/registry/items/order`); gifts added later go last; "Back to most wanted first" clears it.
- **Dashboard**: one next step, one line saying how the registry stands, the rest in the menu or under "More". With nothing on it (`start` in dashboard.html): only the add box and the ready lists.
- **Tests**: conftest builds one migrated and seeded database per run and copies it for each test (`_ready_db`).

## What it is
Gift registry site for couples building a home in Israel (main crowd: Americans and American-Israelis, chassanim/kallahs, olim). Fully bilingual EN/HE with RTL. **Removed 2026-12-13 at the owner's request: the Shana Rishonah setup service** (the /shana-rishonah page, lead form, admin leads, setup packages/bundles, the /setup-cost "have it done for you" hand-off, the dashboard arrival card, its Terms/Privacy text). `/shana-rishonah` is now a 301 to `/` (`shana_gone`). The `shana_requests` and `bundles` tables (and their migrations) are kept in the database untouched; nothing reads or writes them.

## Money model (owner is South African — NO Stripe **for the site itself**)
- **The site never touches guest money.** Store gifts: guests buy directly at the store via (affiliate) links. Cash gifts: go to the couple's **own** payment links — `paypal_url`, `stripe_url` (their Stripe Payment Link — allowed, it's the couple's account not ours), `bit_url` (Bit/PayBox for Israeli guests). `reg_pay_links()` builds the button list. The registry's "send a cash gift" dialog (`#cash-modal`, POST `/r/<slug>/cash`) is one window: the amount, the pay buttons (each showing the account it opens), then a report form carrying `form_key` so a double tap records one gift; the couple's `mail_cash` email quotes the guest's message.
- **Cash-for-item flow:** in the gift modal guests choose "buy myself at the store" or "send the couple the money for it" (radio `give=cash`). The cash path creates a claim (kind='cash', item_id set, amount=price×qty) and shows a pay banner (`?pc=<claim_id>`) with the couple's payment buttons — so guests never have to face an Israeli store checkout.
- Revenue: (1) affiliate links on catalog items (Amazon Associates etc. — admin pastes URLs), (2) ad slots (`ads` table, one random active ad in a band above the footer, sold manually).

## Stack & layout (v3 phase 1)
Flask 3 + SQLite, server-rendered Jinja2, no build step. Same architecture as BashertBench.
- `app.py` — routes, admin, CSRF (session token + form field; see "A page left open" below), context processor. DB `ourbayis.db`
  (or `OB_DB_PATH` if set) lives next to app.py, auto-migrated + seeded on first run via `init_db()`.
- `ob_db.py` — `connect(path)` (Row factory, `isolation_level=None`/autocommit, FK on, 10s busy
  timeout), `MIGRATIONS` list + `migrate(db)` (tracked in `schema_migrations` and looked up again under the lock, since all web workers start at once after a Reload; each migration
  idempotent via `has_column`/`IF NOT EXISTS`), `write_txn(db)` (BEGIN IMMEDIATE + bounded retry
  on SQLITE_BUSY, reentrant-safe so a route can call `track()` from inside its own txn), `backup()`.
- `ob_search.py` — `search_clause(q)` for the catalog and the couple's add-gifts list: every typed
  word must match name/name_he/brand in some spelling (plural folding EN/HE, `SYNONYMS` such as
  shabbat→shabbos, plata→platta, refrigerator→fridge, פלטה→פלטת) or the model line as typed;
  LIKE wildcards escaped, ≤8 words. `rank_expr(q)` orders /catalog results (default sort only):
  name starts with the word → name contains it or a synonym → the rest; what is only for the thing (`FOR_THE_THING`: a cover, a protector) goes last.
  After the rank every search uses `CATALOG_SORTS[""]`, which puts what no store can sell now after the rest.
  **When a search comes up empty for something we have, add a line to `WORDS`** (2026-12-27): what people type, and the catalog's words, in either
  language. Phrases are fine ("garbage can"): `terms(q)` takes a known phrase as one word. The one list serves the search, the add box, pasted lists
  (`ob_match` reads `SYNONYMS`, one way only) and the find boxes on a page (`page_find_map` → app.js `findParts`). Never a word for something we don't sell.
  `WHOLE` = words also found inside others ("shas" in Shabbos, "bin" in cabinet, "תה" in תהילים): matched only as a word by themselves; app.js
  `FIND_WHOLE` is the same list (a test compares them). Other English words of up to three letters have to open a word. `tests/test_search_words.py`.
- `ob_security.py` — `env_bool`, `safe_next` (open-redirect guard for login `next`),
  `same_origin_referrer` (for `/lang`, `/currency`), `validate_url`, `classify_pay_url` (exact-host
  allowlist for PayPal/Stripe/Bit/PayBox, raises `ValueError('pay_url_bad...')`), token helpers,
  `rate_limited(db, bucket, key, limit, per)` backed by `rate_events`.
- `ob_mail.py` — `mail_outbox` table; `enqueue()` only queues. **No threads** (2026-12-27): PythonAnywhere runs none in a web app, and
  emails handed to one stayed in the outbox. `send_waiting_mail` (after_request) sends what's due in `call_on_close`, once the page has gone out,
  newest first, at most 10 a page; that also makes the retry times (1 minute to 12 hours) real. A mail server that's down is left alone for a minute per
  process (`_rest_until`), and an email isn't given up for it before `DOWN_DAYS` (3); `_server_down(e)` tells it from a refusal of one email. `manage.py` sends what a
  command queued when it ends. `waiting_long` feeds Setup and `/admin`. `attempt()` handles backoff/failure; `flush()` is what
  `manage.py send-mail` calls. Never logs a message body. `enqueue()` drops any recipient that
  isn't exactly one address (`ob_security.valid_email`, also used by signup/guest/contact forms) and
  flattens the subject to one line; `attempt()` first takes a 10-minute lease on the row
  (`next_attempt_at`), so two pages, or a page and a scheduled flush, never both send it.
- `ob_money.py` — everything in integer minor units (agorot/cents). `to_minor`, `fmt_minor`,
  `parse_legacy_amount` (strict — used only for the one-time migration of old free-text amounts),
  `RATES`/`CURRENCIES` from `OB_RATES` env, `estimate()`.
- `ob_hebcal.py` — Hebrew calendar (2026-11-04): `to_hebrew`/`from_hebrew`, `format_hebrew(d, lang)`,
  `numeral`, `day_note(d)` (Shabbos / Yom Tov / Chol Hamoed / Tisha B'Av, for the wedding-date note). The
  simcha date always shows with its Hebrew date via `templates/_date.html` `simcha_date(iso)`; the registry
  form's Hebrew picker resolves in `_form_event_date()` (hidden `hdate_was` decides which field the couple changed).
- `manage.py` — CLI: `create-admin`, `backup`, `send-mail`, `expire-claims`, `check`, `stats`
  (seed-sync / refresh-registry-links are Phase 3 stubs).
- `static/app.js` — every bit of site JS (CSP is `script-src 'self'`, no inline scripts anywhere):
  modal open/close, copy-link, hamburger nav, chip filter, `data-autosubmit`, `data-confirm`
  (on a button — only that submitter needs confirming — or a whole `<form>`), `data-print`.
- `tests/` — pytest; `conftest.py` points `OB_DB_PATH` at a tmp file and re-imports `app` fresh
  per test, so the real `ourbayis.db` is never touched by the suite.
- `i18n.py` — `T_EN`/`T_HE` dicts, `t(key, lang)` (falls back EN → key), `CATEGORIES` (slug → icon/EN/HE), `EVENT_TYPES`,
  `format_date(iso, lang)`, and `t_count(key, n, lang)`: a string with `{n}` can have `<key>_one` (n == 1) and
  `<key>_two` (n == 2, Hebrew dual) forms per language; `tf(key, lang, n=…)` picks them automatically.
  **Number ranges in Hebrew** (2026-12-20): write them with a plain hyphen and one ₪ ("₪200-500", "1.1-1.5 ליטר").
  An en dash between numbers is neutral in a right-to-left line and the range shows reversed ("500–₪200"), and
  "₪150-₪400" flips even with a hyphen. A `.bdi` span (`unicode-bidi: isolate`) does not help; a `<bdi>` element
  does (the checklist's ranges are in one). `tests/test_hebrew_ranges.py` checks T_HE (also with its `{placeholders}`
  filled with numbers), the content modules and the catalog's `*_he` fields.
- **Line endings**: app.py, i18n.py, ob_db.py, manage.py, PROJECT_KNOWLEDGE.md, CHANGELOG_AI.md, TODO_AI.md and
  static/app.js are CRLF; templates and tests are a mix. Keep each file's own ending (an editor that converts one
  turns a two-line change into a whole-file diff). `tests/test_line_endings.py` fails on a converted core file or
  on any tracked text file that mixes the two.
- **Email, phone and link boxes** (2026-12-21) carry `dir="ltr"` on every public page, or Hebrew pages show
  "moshe@" as "@moshe" and "https://" as "//:https" while typing. An email box whose placeholder is its Hebrew label
  keeps it on the right until something is typed (one rule at the end of style.css). `tests/test_ltr_inputs.py`
  fails on a new box without it. English copy says "registry", never "gift list"/"your list" (`tests/test_registry_word.py`).
- `seed_catalog.json` — ~117 curated catalog items incl. quality/size variants (Israel-specific: platta, meicham, Shabbos lamp, sponja set, Shas set, sukkah…) (the file still lists 3 old setup bundles; nothing reads them any more). **Seed-sync**: on every start, items whose `name` isn't in the DB are inserted (existing rows untouched — retire seed items by marking inactive in admin, not deleting). Seed items with `"active": false` are inserted retired (retire on a live DB via `seed-sync --fields active`).
- `templates/` — base.html has the inline SVG icon sprite (nav icons + 6 category + 27 item illustrations), nav, footer. `_cards.html` holds the shared gift-card macros. Public pages use `t()`; admin pages are English-only.
- `static/style.css` — "wedding invitation" aesthetic: parchment `#faf6ec`, navy `#223354`, gold `#a5762a`/`#c9a24a`; hairline borders + `3px double` gold frames on highlight panels; Bellefair (display serif) + Assistant (body) from Google Fonts (both cover Hebrew). RTL via `dir=rtl` on `<html>` + CSS logical properties. Homepage hero: gold line-art Jerusalem skyline + chuppah SVG with twinkling lights (`.tw` animation). Phones (<=560px): `.gift-card` switches to a compact row (92px thumb beside the text) and filter chips scroll in one line; `.reveal` sections are only hidden under `html.js` (set by app.js).

## Data model (schema v3, see ob_db.py MIGRATIONS + SPEC_V3.md)
`users` (couples, `session_ver` for logout-everywhere, `lang` [m22] — stamped at signup/login and
whenever they pass `?lang=`; `notify_owner()` sends every gift email to the couple in it, with the
registry title/item name in that language and a dashboard link; `claims.lang` [m23] is the guest's
language at reservation — `notify_guest()` emails them when the couple confirms receipt or releases
the reservation, and `remind-claims` uses it; '' (older claims) → both languages) → `registries` (1 per user, unique `slug`,
bilingual fields `*_he`, `paypal_url`/`stripe_url`/`bit_url`, `visibility` draft|unlisted|public,
`display_currency`, `delivery_note*`) → `registry_items` (copied from `catalog_items` or custom;
`qty_wanted`, `priority`, `archived` — set instead of deleted once an item has claims) → `claims`
(guest reservations; full lifecycle — see below — plus `amount_minor`/`currency` in integer minor
units, `token_hash` for the guest's recovery link, `idempotency_key` for one-claim-per-form-key,
`legacy=1` on rows migrated from the pre-v3 free-text `amount` field). `claim_events` is the audit
trail (event/actor/note per status change). Also: `catalog_items`, `messages`, `ads`, `admins` (`session_ver` too), `password_resets`, `rate_events`,
`mail_outbox`, `funnel_events` (no-PII daily counters), `schema_migrations`, `registry_members` /
`registry_invites` [m26] (co-managers, see "Managing it together"), `outside_gifts` [m28] (gifts the couple
notes from outside the list, thank-you page only), `brachos` [m29] (guests' wishes without a gift; couple-only).

## A guest's private link, again (2026-12-23)
- Every `/g/<token>` and `/b/<token>` route finds its row through `_claim_by_token` / `_group_by_token`. Two kinds of
  token work: the one made with the gift (only its hash is stored) and `gift_page_token(claim_id, group_id)`, the id
  signed with OB_SECRET_KEY, for emails sent later. Changing the key breaks the signed ones; `manage.py` must see the
  same key as the site (instance/ob.env). Only email a signed link to the address on the gift, or give it to the browser that sent the gift (`_sent_before`).
- `/my-gifts` (`guest_find`, `_send_gift_links`): one email with a link per gift, basket links once, cancelled gifts left
  out; a gift we order has the link of its order. `/g/` of such a gift redirects to `/o/` (`concierge_of_claim`), and so do the links in
  `notify_guest`. Same answer whatever the address; limited per visitor and per address; 404 and
  no links to it without SMTP (`can_email`). `remind-claims` uses `gift_page_url` and also skips concierge gifts.
- Taking back a report (`_take_back`) returns (status, until): reserved, or expired when the hold had run out and the
  gift is given in full without it (`_over_taken`), or cancelled for a general cash gift.

## When a hold runs out (2026-12-23)
- `hold_over(claim)`: status 'expired', or 'reserved' past `expires_at` (before the daily job flips it). The private pages go by
  it, not by the stored status: no store link, no payment buttons and no "nobody else can choose it" once it's true.
  guest_manage.html reads the route's `status`, never `claim['status']`.
- "Reserve it again": `POST /g/<token>/again`, `/b/<token>/again` (all the free ones at once). `can_reserve_again` follows
  `claim_item`'s rules (open registry, gift still on it, enough left, a chip-in's share still open) and refuses gifts we order.
  `_reserve_again` keeps the same claim, for `HOLD_DAYS` (14) at today's listed price. Reporting stays possible either way (`late`=1).
- Extending (owner's decision): the same two routes extend a hold that hasn't run out, to `HOLD_DAYS` from today, once it has
  `HOLD_LONGER_WITHIN` (9) days or less left, which is when `remind-claims` writes to the guest (the email mentions it). No limit on
  how often; the couple can release it. `can_hold_longer`, `_hold_longer`; the basket form sends `do=longer`. The price and
  amount don't change, and the "gentle reminder" isn't sent again. Keep 9 = 14 minus `REMIND_AFTER_DAYS`.
- Before a hold ends (2026-12-24): `manage.py remind-ending` (in `daily`, after `remind-claims`) runs `send_hold_endings`: one
  email per gift or basket in its last `HOLD_ENDING_DAYS` (2), with the private page where it can be extended. Only when
  `can_hold_longer`, and not within 3 days of the reminder. `claims.ending_mailed` [m59] is the `expires_at` it was sent for, so an
  extended hold gets one before its new end. `hold_is_theirs` (open registry, gift still on it, not a gift we order) also decides whether
  the reminder mentions extending (`mail_remind_longer`).
- `mail_url(endpoint, lang, **kw)`: `ext_url` for links inside an email; a Hebrew email's links carry `?lang=he`. Use it for every
  link to a page in an email to a guest or a couple. `login_required` stores that language before it redirects to the log-in page.

## A gift that may come twice, and "It arrived" ("Confirm receipt" before v10) taken back (2026-12-23)
- A guest may report a gift after the hold ran out although another guest has it by then. `_may_come_twice` adds a line to the
  couple's email naming those gifts, and the dashboard shows `dash_over_note` on every reserved or reported row of a gift given
  more often than asked for. `gift_over(item, breakdown)` is the rule: committed above `qty_wanted`, or guests chipping in
  toward a gift that someone gives whole. `_over_taken` uses it too (a report taken back). Chip-ins never get the note.
- `POST /claim/<id>/not-arrived` (`claim_unconfirm`): received goes back to reported, or to reserved when the guest never reported.
  `can_unconfirm`: not once thanked, and not a gift we ordered (confirming closed that order and removed its address). The guest
  gets `mail_guest_unconfirmed`; what it asks of them depends on where the gift went back to (`_unconfirmed_note`). Back to reserved goes through `_back_to_hold` (also `_take_back`): held for at least
  `TAKE_BACK_DAYS` more, or expired when the hold had run out and someone else has the gift. The event is logged as 'unconfirmed', so `can_take_back` still reads the guest's own report.
- `send_basket_link` lists only gifts still held; with none held it sends `mail_guest_many_again_body` (names and link only).

## The delivery address changes (2026-12-23)
- `reg_address(reg, lang)` (also a Jinja global) is the address for a reader: their language's box, else the other one. Use it
  instead of `pick(reg, 'delivery_note')`, which gives an English guest nothing when only the Hebrew box is filled.
- Saving a different address stamps `address_changed_at` in `preferences_json` (`_address_changed`: not when it's cleared, nor
  for spaces). `old_address_guests` lists guests whose store gift was chosen before that and is still held or on its way; not
  money gifts, nor gifts we order. The dashboard names them (`#new-address`); `POST /dashboard/new-address` with `do=mail` sends
  each one email with the address and their private pages, `do=known` only takes the note away. Nothing is sent by itself.
- `_move_reminders`: a new simcha date moves the guests' reminders (`guest_reminders.send_on`) with it.
- `notify_guest(..., note=)`: a function (lang, page) for the text's {note}; `page` is the guest's signed private link.

## The couple's gifts as a table (2026-12-23)
- `/dashboard/claims.csv` (`dashboard_claims_csv`): claims and `outside_gifts` together, newest first, headers and values in the
  reader's language (`csv_*` strings), amounts as people write them (never minor units), a BOM so Excel reads Hebrew,
  every cell through `csv_safe`. Linked from the dashboard's "More" and the thank-you page. Raw data is `/account/export.json`.
- The contact form refuses a mistyped address (`contact_email_bad`) and re-renders with what was typed.

## Gift lifecycle (see SPEC_V3.md "Gift lifecycle" for the full spec)
`claims.status`: reserved → reported → received, or → cancelled/expired. Committed quantity for
an item = `SUM(qty)` of claims in (reserved, reported, received), excluding reserved claims whose
`expires_at` has passed (those free the quantity back up — `manage.py expire-claims` flips them to
'expired' for the dashboard, but availability is also computed lazily so nothing over-commits even
before that runs). `POST /r/<slug>/claim/<item_id>` runs inside `ob_db.write_txn` — re-reads the
item, recomputes committed qty, validates, snapshots the price, generates a recovery token (only
the sha256 hash is stored), and redirects to `/g/<token>` (no account needed). A repeated POST with
the same key and the same gift (`sent_key`, above) leads to the page of the first one (`_sent_before`), with a signed link when the
browser never got the original token. Owner actions live under `/claim/<id>/...` (confirm,
cancel — `/release` is kept as an alias route to the same handler, thanked).

Told in person (2026-12-24): `/registry/told` (`gift_told`) writes an ordinary claim for a gift someone promised by phone: `_insert_claim(...,
days=None, by="owner")`, so `expires_at` is NULL (never runs out), no guest email, event actor `owner`; "it's here" makes it received at once. On a
chip-in gift it takes an amount instead of a number. `/dashboard/list` (`paper_list`) is the open gifts in large print for family without internet;
the name and phone to call are `paper_who` / `paper_phone` in the registry's preferences.

The couple's menu: `couple_menu()` replaces the shop's category bar on the endpoints in `COUPLE_PAGES` (base.html, block `cat_bar`).
Five places in `COUPLE_MENU`, each with its pages in a row under it; a new couple page goes in there, or in the `COUPLE_PAGES.update` list when it's
opened from one; no "back to dashboard" link needed. "Questions" joins once a guest has asked.
Adding a gift (2026-12-25): one box, `_add_box.html`, on the gifts page and on an empty dashboard. `quick_add` (`/registry/add`): POST `text` decides
between a link (`_lookup_link`), several lines (`_paste_review`) and a search (gifts page with `?q=`); GET `?q=` returns the matches under the box as
HTML (`_add_matches.html`), fetched by app.js while typing. The gifts page shows catalog cards only for `?q=`, `?cat=` or `?page=`.
`reg_bar()` = the bar with the number of gifts on a couple's registry, in the shop and with the first gift on the dashboard.
Folded parts: a link to an id inside a closed `<details>` opens it, and so does a field in it that fails the browser's check (end of app.js).
registry_form.html on settings: `part()` = a folded section with its state, `way()` = one payment method.

## Key flows
- Public catalog: `/catalog` (no login) — browse/filter/search all active catalog items; logged-in couples add directly (`items_add?back=catalog`), visitors see signup CTA. Global catalog is edited ONLY in `/admin/catalog`.
- Guest gifting: `/r/<slug>` → "Gift this" (a link to `#claim-<id>`, see "The gift's window" below) opens `<dialog>` → POST claim → redirected to `/g/<token>`, a no-login guest manage page with status, payment buttons (provider-labelled via `classify_pay_url`), the store link, and a "save this link" copyable URL. From there: report (bought/sent it, with an optional `report_note` [m25] for the couple — quoted in their email and on the dashboard) or cancel. The /g/ page leads with the next action (pay block, or for a store gift still to buy three numbered steps: order it → where to send it with a Copy address button → tell the couple, which holds the report form); it shows the simcha date, the guest's own message, and a heads-up when the simcha is under 10 days away; `POST /g/<token>/email` mails the link to guests who skipped the email field (only shown when SMTP is configured).
- Find a registry: `/find?q=` (public registries only). Every word of two letters or more must appear in the couple's
  names or title (EN or HE, a leading Hebrew ו dropped); nothing found -> `_find_by_sound` (`name_sound`: Kohen = Cohen,
  Levy = Levi). Both use `_FIND_ORDER` (2026-12-21): open registries first by how close the simcha is to today
  (either side), then open ones without a date (newest first), then closed ones; at most 40. A one-letter search
  shows `find_too_short` instead of listing nearly every registry.
- Cash gift: general cash modal takes a numeric amount + currency select (not free text) → claim kind='cash', status='reported' (a self-report, never phrased as "sent you money" or "payment verified").
- Language: `current_lang()` = `?lang=` (stored) → `session['lang']` → browser `Accept-Language` (he/iw → Hebrew; not stored; HTML responses send `Vary: Accept-Language`) → English. `/lang/<code>` and `/currency/<code>` redirect to `ob_security.same_origin_referrer()` (never the raw `Referer`), and `/lang/<code>` rewrites a `lang=` param in that URL to the chosen language; `pick(row, field)` prefers `field_he` in Hebrew.
- i18n rule: **write "Shabbos" not "Shabbat"** in English content (same audience convention as BashertBench).

Number boxes: prices the couple or the admin type go through `form_price(raw, top)` (junk -> 0, held to
0..`PRICE_MAX_NIS` 99999, the boxes' own max; admin catalog 999999), so a 20-digit number can't reach SQLite
(it used to answer with a server error on the item edit page).
Ids in URLs: `app.url_map.converters["int"]` is `_RowIdConverter` (Werkzeug's int with max 2**63-1), so
`/go/c/99999999999999999999` is a 404 instead of an OverflowError from SQLite.

Select boxes on phones (checked 2026-12-20 at 360px by measuring each option's text against the box): the registry's
price and sort boxes share a row, so the sort labels are short (`reg_sort_*`: "Most wanted", "Lowest price"...);
the catalog filters are two to a row under a search+button row (6-column grid); the Hebrew-date picker puts the
year under the day below 480px; the add-gifts category box (`.items-filter`) takes its own row below 560px.

## Compression (2026-10-22)
`gzip_response` after_request: text mimetypes, GET 2xx only, and only when every query key is in
`GZIP_SAFE_ARGS` (`lang`, `preview`) — the BREACH guard, since search/filter pages echo input next to
the CSRF token. Keep it the first-registered after_request hook (Flask runs hooks in reverse).
`_gzip_static` leaves the comments out of style.css, so write as many there as you need.

## Auth & admin
- Couples: email+password (werkzeug hashes), session `uid` + `sv` (must match `users.session_ver`
  or the session is treated as logged out — bumped by password reset/change and by any payment-link
  edit). Several registries per account (m43; max 10 owned, any number helped; see "An account with several registries" above, `user_registries()` and `/registry/switch/<id>`). Password reset: `password_resets` table, single-use token (hash
  stored), 2h expiry, invalidates sibling tokens, bumps `session_ver`. Without SMTP configured,
  `/forgot` explains that and points to `/contact`.
- **Stay logged in** (2026-12-27): the login ends with the browser unless the box on `/login` or `/signup` is ticked (`stay=1` → `_stay_if_asked`,
  a permanent session of `STAY_DAYS` = 60). `keep_logged_in` starts the count again on the first page of a day, never on a static file (others may keep a copy
  of it, cookie and all). Logging out, a changed password (`session_ver`) and logging in as admin end it. Not offered on the admin side.
- Account page (2026-12-24): name; password (current one asked, `session_ver+1`, this session kept, reset links voided); email. A new email waits in
  `users.new_email*` [m66] until `/account/email/<token>` is opened while signed in to that account, so a typing mistake can't hand the account
  over; without outgoing mail it changes at once. The old address is told (never the new address in that email).
- Anti-spam: hidden `website` honeypot field on all public forms; `is_spam()` silently redirects bots. Registry `views`: visits by guests (see "Seen 12 times").
- Admin: `/admin/login` — **no default admin anymore**; create one with `python manage.py Admin sessions expire after 12 h (`ADMIN_SESSION_HOURS`).
  create-admin <username>` (12+ char password). The login page shows that command when the
  `admins` table is empty. Session `admin` + `admin_sv`. Admin password change requires the current
  password. Manages: messages, catalog CRUD (`/admin/catalog`), ads, mail
  outbox counts.
- Payment-link edits (`paypal_url`/`stripe_url`/`bit_url` on the registry form) require the
  couple's current password whenever any of the three actually changes — this is where guest
  money gets redirected, so it's treated like a security-sensitive change.
- **A page left open** (2026-12-27): a guest's phone loses the session with the browser, or keeps none. `csrf_protect` lets a form without its token through when
  the browser's own `Origin` header says it came from our page (`ob_security.same_origin_form`), nobody is logged in, and the page needs no account
  (`login_required` / `admin_required` set `.login` on the view). With an account it's still refused, also from our own page: on a shared computer an old page of one couple
  must not write into another's registry. A route that checks for an account in its body (like `items_add`) has to answer `_stale_page("login")` itself.
  After an order use `_order_sent(row_id)`, never a redirect to `/concierge/thanks`: that page needs the session.
- CSRF: session token + hidden form field (with the registry's number after it for a couple, see above), checked on every POST. Logout (both couple and admin)
  is POST-only.

## Running / deploying
- Local: `python app.py` → port **5001** (BashertBench uses 5000). Debug via `OB_DEBUG=1`.
  For the Claude Browser preview use `run_dev.py` (launch config **`ourbayis-v3`** in the user-level
  `~/.claude/launch.json`) — it forces a throwaway DB in %TEMP% so the preview can't migrate the repo's
  `ourbayis.db`. (The old user-level `ourbayis` entry that ran app.py on the real DB was deleted 2026-09-22.)
  The repo's own `.claude/launch.json` entry is `ourbayis-dev` (same run_dev.py). Static URLs carry
  `?v=<mtime>` (`static_cache_bust`) and are cached immutable; icons come from `tools/make_icons.py`.
- Env vars: `OB_SECRET_KEY` (required if `OB_SECURE_COOKIES`/`OB_ENV=production`; otherwise a dev
  key persists in gitignored `instance/dev_secret.txt`), `OB_SECURE_COOKIES=1` (prod),
  `OB_TRUST_PROXY=1` (enables ProxyFix — only set this behind a real proxy), `OB_BASE_URL` (used
  for every external link — emails, sitemap, robots, share links — via `ext_url()`),
  `OB_ALLOWED_HOSTS` (comma list; other Host headers get 400), `OB_DB_PATH` (mainly for tests),
  `OB_RATES`/`OB_RATES_DATE` (optional JSON override, e.g. `{"USD":3.7,"GBP":4.75}`). Normal source is
  `instance/rates.json`, written by `manage.py fetch-rates` (ECB reference rates via frankfurter.app,
  ILS per unit, USD/GBP/EUR/CAD/AUD/ZAR) and hot-reloaded by `ob_money.ensure_fresh()` in a
  `before_request` hook when the file's mtime changes; fallback is `{"USD": 3.1}` (ECB, Oct 2026) with no date. Rates
  drive the header currency toggle, the short `estimate_label()` "≈ $59" on cards and the one-per-page
  `estimate_note()` footnote — ILS is always the reference; `OB_ILS_PER_USD`/`usd()` are legacy), `OB_WHATSAPP`; email (optional): `OB_SMTP_HOST/PORT/USER/PASS`
  + `OB_NOTIFY_EMAIL` (+ optional `OB_MAIL_FROM_NAME`; port 465 = implicit TLS, else STARTTLS) —
  without SMTP, mail still queues in `mail_outbox` (visible via `manage.py stats`) but nothing
  sends. **Settings file:** `instance/ob.env` (KEY=VALUE, gitignored; template `ob.env.example`) is
  loaded by both app.py and manage.py via `ob_security.load_env_file()` and never overrides a real
  env var — so scheduled tasks get the same SMTP/base URL as the site. `OB_ENV_FILE` points
  elsewhere (tests point it at a missing file). `manage.py test-mail <to>` sends one mail now.
- `manage.py`: `create-admin`, `backup`, `send-mail` (flush the outbox — run on a schedule),
  `expire-claims` (run daily), `check` (integrity + config sanity, exit 1 on problems), `stats`.
- Going live: `deploy/pa_first_run.sh` + `manage.py setup-server` (writes instance/ob.env, random secret) +
  one scheduled `manage.py daily`; DEPLOY_AI.md "Go live in one evening".
- Deploy target: PythonAnywhere like BashertBench. See [DEPLOY_AI.md](DEPLOY_AI.md) for the full walkthrough — `passenger_wsgi.py` is the ready-to-paste WSGI file (fix `project_home`, real `OB_SECRET_KEY`, `OB_BASE_URL` before using). Static mapping `/static/` → project static dir. Importing `app.py` runs migrations + catalog seed-sync automatically on first load; you still need `manage.py create-admin` once.

## Catalog rules (v3 phase 3)
- `seed_catalog.json` items carry a stable `seed_key` (slugified name), `kind` ('product' when a
  real brand is known, 'idea' for generic items), `featured` (promotional placement — homepage +
  `/registry/items/starter`'s old one-click no longer uses this), `starter_group`
  ('first_week'|'kitchen'|'shabbos'|'bedbath'|'furniture'|'appliances', used by the grouped starter-pack
  picker), and `price_status`/`price_checked_at`/`price_source` ('verified' for 100 of the 120 active items,
  each confirmed against a real Israeli store listing — see the 2026-10-19/20 CHANGELOG_AI.md entries; 'estimate' otherwise).
- **Seed sync** (`ob_db.seed_sync()`, called automatically on every app import, and via
  `manage.py seed-sync`): matches by `seed_key`. A DB row with that `seed_key` is left untouched.
  A legacy row (no `seed_key`, `NULL`) matched by exact `name` gets its `seed_key` set and ONLY
  its still-default metadata fields (`kind`/`starter_group`/`price_status`/`price_checked_at`/
  `price_source`) filled — never name/price/url/store/brand/active/featured. A `seed_key` with no
  DB match at all is inserted fresh (including `featured`/`starter_group`, so a brand-new install
  gets a working starter pack and homepage strip immediately). Inactive (retired) rows are matched
  by `seed_key` like any other row, so they're never re-inserted after being retired in
  `/admin/catalog`.
- **Explicit overwrite** (`manage.py seed-sync --fields price_nis,url,... --apply`) is the *only*
  way a seed value overwrites an existing DB value — always a dry run (prints a diff table) unless
  `--apply` is passed.
- **Card rules** (`item_routes(item, pay_links)` in app.py, exposed as the Jinja global
  `gift_routes(item)`): `store` is true iff the item has a `url`; `cash` is true iff the couple has
  at least one working pay link — this is true even for `kind='idea'` rows (an idea still needs
  money, it just has no store link to click through). Neither → the design agent's templates show
  it as an idea with no button.
- **`/go/c/<catalog_id>`** and **`/go/i/<item_id>`**: the only sanctioned click-through routes.
  Redirect to the DB-stored `url` (re-validated with `validate_url`, never trusts a query string —
  no open redirect), increments `clicks`, logs the `handoff_click` funnel event. `go_url(item)` is
  the Jinja global that builds these URLs — templates should never link `item['url']` directly.
- **`manage.py refresh-registry-links`**: for `registry_items` with a `catalog_id`, copies
  url/image/store/brand from the current catalog row onto the registry item, for whichever of
  those fields is NOT in the item's `overrides` (comma list, set by `/registry/items/<id>/edit`
  whenever the couple manually changes a normally-inherited field, price included). Price follows
  only when the refresh swaps the item's `url` (the old product sold out and the catalog row points at
  a new one) and `price_nis` isn't overridden — then price_nis/price_status/price_checked_at come too;
  a price move on the same product keeps the couple's snapshot. Never touches name/qty/priority/note
  or any claim. Dry run by default. Same-product price moves are offered to the couple instead:
  `_catalog_price_news()` drives a "Store price now ₪… / Use the new price" line on /registry/items. The guest registry reuses it via `_with_price_drops()`: a >=5% and >=NIS 10 drop verified within 45 days shows the new price, the old struck through and a "Lower now" tag (+ "Price dropped first" sort); never auto-applied.

## Key flows added in v3 phase 3
- **Pending add while logged out**: `/registry/items/add` is no longer `@login_required` — if
  there's no `uid`, it stashes `catalog_id` in `session['pending_add']` (capped at 50) and sends
  the visitor to `/signup` with a flash. `signup()` must carry `pending_add` across its
  `session.clear()` (it rotates the session on account creation) — this was a real bug fixed
  during phase 3 testing (see CHANGELOG_AI.md). `_save_registry()`'s insert branch applies the
  queued ids via `_apply_pending_add()` once the new registry exists, then clears the session key.
- **Starter pack picker** (`/registry/items/starter`, GET shows groups + checkboxes, POST adds only
  what was checked, at the chosen qty): replaces the old "add all 8 featured items" one-click —
  `featured` is promotional homepage placement, not a curated starter list. Groups come straight
  from `catalog_items.starter_group`. The submit sits in a sticky `.starter-bar`; app.js (`#starter-form`)
  fills `#starter-tally` from each checkbox's `data-price` × its `qty_<id>` and drives the per-group
  `[data-starter-all]` Select all / Clear buttons (rendered `hidden`, shown by JS).
- `/registry/new` GET passes `form={"couple_names": users.name}` so the signup name is prefilled.
- **Item edit** (`/registry/items/<id>/edit`): full field edit; changing a normally-inherited field
  (url/image/store/brand/name) records it in `registry_items.overrides` so `refresh-registry-links`
  never clobbers it later.
- **Dashboard checklist**: computed live from registry state each request (details filled / ≥5
  usable gifts / a payment link if any gift has no store url / a delivery note unless every gift is
  cash-only (guest page shows it in a "Where to send it" box, or a fallback asking them to check with
  the couple) / visibility reviewed [stamped in
  `preferences_json.visibility_reviewed_at` whenever the registry form is saved] / previewed
  [`?preview=1` by the owner stamps `previewed_at`] / shared [`views>0` or a
  `POST /dashboard/shared` beacon the share buttons fire, stamping `shared_at`]). Disappears once
  every step is done.
- **Visibility** (`registries.visibility`: draft|unlisted|public): draft renders `error.html` (404)
  with `draft_not_published=True` for non-owners; owner still sees it with `is_owner`/`is_preview`
  context. `find`/`sitemap.xml` only ever include `visibility='public'` rows. `noindex` is computed
  server-side per request (admin/dashboard/account/auth endpoints always; registries by
  `visibility != 'public'`) and passed as a context var — **base.html itself doesn't render a
  `<meta name="robots">` tag yet**, that's the design agent's to add (base.html is out of this
  agent's file ownership).
- **Account** (`/account`, `/account/export.json`, `/account/delete`): self-service data export
  (own data only, no `pw_hash`/`token_hash`) and account deletion (current-password confirm,
  cascades registry→items→claims via `ON DELETE CASCADE`, purges the user's `mail_outbox` rows,
  leaves `funnel_events` alone since those carry no PII).
- **Admin catalog**: search/category/price-status/missing-url/missing-image filters, queue counts,
  CSV export (`/admin/catalog.csv`) and import (`/admin/catalog/import` — always shows a dry-run
  diff first; a second POST with the *same re-uploaded file* and `mode=apply` writes; nothing is
  ever trusted from a session-stored payload). "Delete" is really "Retire" (`active=0`) whenever
  any `registry_items` row still references the catalog item; otherwise a real `DELETE`.
- **Admin outbox** (`/admin/outbox`): masked addresses (`a***@x.com`) — the body is never shown.
  Failed rows get a one-click "Retry" that resets them to `status='queued'`.

## Design system v4 (2026-10-26, site-wide)
The last two blocks of style.css ("Design system v4", "v4 pages") override the earlier layers. Pages built
from the homepage components wrap in `<div class="home">` (how.html) to get `.sec-inner`,
`.route`, `.faq-cols`, `.closing`, `.link-arrow`, `.kicker`. Registry hero = `.invite` /
`.invite-card` (keeps `<h1 dir="auto">`, `.reg-couple bdi`, `.reg-message` for tests); stamps =
`.stamp.stamp-<state>` (`.stamp-inline` for static use; on phones below 560px the card is a row and the stamp sits
under the thumbnail, `tests/test_stamp_phone.py`); gift numbers = `gift_card(n=)` + `lot_no`.

- Dashboard v4: `dashboard.html` wraps in `.home.dash-page`; floor plan via `_plan.html` with
  `room_fills` from `_room_fills()` (`ROOM_FOR_CATEGORY`). Items page wraps in `.items-page`.
- Forms ("paperwork"): `.home.sheet-page` > `.sheet-grid` (`.sheet-solo`, `.sheet-wide`) > `.sheet`
  (kicker, `.sheet-title`, `.sheet-stub`). Used by login/signup/forgot/reset/contact/account/item_edit;
  registry_form has folded `.rform-sec` parts; items_starter = one `.sheet` per group; error.html
  (v10: `error.html` is a search page now). Fields inside `.sheet` are filled underlines (scoped, so admin forms are
  untouched).
- Reading pages: about (`.about-page`, one plain column), guides (`.guide-toc`, scoped so the
  guide article's own guide list is untouched), advertise (`.adv-*`), privacy/terms (`.legal-*`, reuse
  `.form-rail` + `.rform-h`; any page can use the rail by marking links `data-rail-link` and sections
  `data-rail-sec`).
- Guide article (`guide.html`) uses the same rail + `.legal-sec`; reading time computed in the template.
  Catalog head is `.catalog-head`; the affiliate note must stay visible (only the rate/drawing notes fold).

## Their home + thank-you studio (2026-10-30)
- Registry page: `room_fills_for(items, committed)` (shared with the dashboard) → `plan_svg(fills=)` plus
  `.room-hits` buttons; cards carry `data-room`; app.js `setRoom()` / `roomFilter` and `#reg-price`
  (data-lo/hi from `CATALOG_PRICE_BANDS`) join the existing chips/available/sort filter.
- `/dashboard/thanks` (`dashboard_thanks`, `_thanks_note(reg, gift, lang)`) and `/dashboard/keepsake`;
  `claim_thanked` honours `back=thanks`. Notes are drafted server-side in both languages, edited and
  sent client-side only (copy / wa.me / mailto) — nothing is sent or stored by the site.
- Gifts from outside the list (2026-11-03): `outside_gifts` rows are folded into the same list as dicts with
  `kind="outside"`, `status="outside"`, `anchor="o<id>"` (claims: `anchor=str(id)`) and their own `toggle_url`;
  `_outside_split()` parses pasted lines. The keepsake query UNIONs their `message`. Guests never see them.
- Weekly summary (2026-11-03): `send_digests()` / `digest_mail()` / `digest_lines()` in app.py, run by
  `manage.py weekly-summary` inside `test_request_context(base_url=OB_BASE_URL)`. `users.digest` [m30] opt-out
  (account page or signed `/digest/off/<token>`), `users.digest_at` throttles and starts the next "new".
  With nothing new (`fresh` in `digest_lines`: a gift, a bracha, a question, a warranty about to end) it opens with "Nothing new ... still waiting", and one that would say the same as the last
  (`users.digest_said`, a hash of its lines, migration 85) waits four weeks (`DIGEST_SAME`). Once the simcha is over and nothing has come in for 90 days, it stops. Budgets with nothing left to choose are only for a registry guests can open.
- Brachos (2026-11-03): registry page card → `bracha_add` (honeypot + rate limit + form_key dedupe), emailed via
  `notify_owner("mail_bracha", to_helpers=True)`, listed in the thanks page's `#brachos`, UNIONed into the keepsake.

## Managing it together (2026-10-30)
- `registries.user_id` is still the single **owner**; `registry_members` (UNIQUE user_id: one registry per
  account) adds **helpers**. Always get the registry through `user_registry()` (owned, else helped) and
  gate owner-only actions with `is_reg_owner(reg)`: payment links (form disables them, `_save_registry`
  ignores them), inviting/cancelling/removing, handing over (`people_make_owner`, password re-auth),
  and deleting the registry with the account. `can_manage(reg)` is for slug-based pages (`/r/<slug>`).
- Invites: `/registry/people` (owner + helper views), `/join/<token>` (states bad|signin|already|own|other|ok,
  `_join_state`); token hashed like guest links, single-use, 7 days, max 4 helpers + open invites;
  `session["pending_join"]` survives signup/login (`_fresh_session(..., "pending_join")`). Owner is emailed
  on every join. Gift emails (`notify_owner(..., to_helpers=True)`) also go to helpers who opted in
  (`registry_members.notify` [m27], toggled only by the helper themself).

## Affiliate engine + chip in (2026-11-11)
- **Affiliate**: `ob_affiliate.tag_url(url, rules)` (pure; dot-boundary host match, longest host first) over the
  `affiliate_rules` table [m32, `direct` m34], managed at `/admin/affiliates`. Applied only at click time by
  `_affiliate_destination()` in `/go/c|i/<id>`; `direct` param rules make `go_url()` return the tagged URL and
  `go_attrs()` add `data-go-ping` (app.js beacons `POST /go/.../ping`, CSRF token in the body). Which programs
  exist is in AFFILIATE_PROGRAMS.md: **KSP has its own program** (ksp.co.il/affiliate/, sign-up ksp.co.il/af/,
  aff@ksp.co.il; 80 of 100 catalog links) — apply there first; none found for Heichal/Payngo/Vardinon; also
  Judaica WebStore, Amazon, Awin merchants.
- **Chip in**: `registry_items.chip_in` [m33]; a contribution is a claim with `kind='chip'`, `qty=0`, `amount_minor`.
  Three claim kinds now exist (item, cash, chip): anything listing claims must use `chip_label()` for chips and never
  print their qty. `item_claim_breakdown` → `chip_minor/chip_count/chip_full…`, `gift_status(...).chip`; validation in
  `_chip_amount_minor()` inside the claim transaction; card/dialog via `chip_progress` in `_cards.html`.

## Paste your list (2026-12-11)
- `ob_match.py` (pure: `parse_lines`, `build_index`, `match`). Routes `items_paste` (review page `items_paste.html`) and `items_paste_confirm` in
  app.py, next to `items_starter`; the add box sends a text of several lines there. Catalog items are
  always re-read by id on confirm; unmatched lines become `kind='idea'` rows. Nothing is stored between steps.
- **Which gift a line is** (2026-12-27, `_scored`): one whose own name (up to the dash) is the line, then the score, then one with the words in its name before
  one that only mentions them, then one a store has now, then the standard tier. Words: `_FAMILIES` go both ways (each word stands for all of them), the search's
  `SYNONYMS` one way (an "end table" may be a bedside table, a bedside table isn't a coffee table), and `_BY_ITSELF` is for a line that is one word found in other names
  too ("plates", "pots"). A pasted word that finds nothing goes in `ob_search.WORDS`. `test_every_gift_is_found_by_its_own_name` pastes the name of every gift in the catalog.
- The review page: the gift we found as a radio button with its picture and price, the others and "own idea" / "skip" folded under "Not this one?".

## Item pages + paste a link (2026-11-11)
- `/catalog/<slug>` → `catalog_item` (`catalog_slug(row)`, `item_url(row)`; `catalog_item.html`). Indexable, in the
  sitemap; per-category copy is `item_know_<cat>_1..3`; `ITEM_GUIDES` maps category → guide. Never render catalog
  `notes` publicly (internal price-check notes).
- `ob_linkinfo.lookup(url)` is the only place the server fetches a user-supplied URL — keep all such fetching
  there (SSRF rules in its docstring). `items_lookup` → `link_prefill()` → `session["link_prefill"]` → the custom
  form in items.html. Custom items can now carry an `image` (https only).
- **Price checker reads stock too (2026-12-08, migration 40 `price_checks.stock`).** `lookup()` returns `stock`
  (`in_stock`/`out_of_stock`/None) from JSON-LD offers `availability` (in_stock wins across offers; PreOrder/BackOrder/unknown
  = None) else `product:availability`/`og:availability` meta; never guessed from free text. `ob_pricecheck.classify` adds
  statuses `out of stock` (item not already `unavailable`, page out of stock; checked before price, since such pages often
  have none) and `back in stock` (item `unavailable`, page in stock with an ILS price); mismatch/failed never touch stock.
  `APPLICABLE` = same/changed/out of stock/back in stock: applying sets `availability` (`unavailable` + a dated
  `price_source` note, price untouched / `in_stock` + page price, verified) and the same fields go to `seed_catalog.json`
- **Product-feed importer (2026-12-08):** `ob_feed.py` reads a store's Google Merchant / Zap product feed that the owner downloaded (RSS 2.0 or Atom XML with the `g:` namespace, or CSV/TSV with those field names; local files only, no network, files with DOCTYPE/ENTITY refused, 200 MB cap). `manage.py import-feed <file> --store-host <host> [--apply] [--write-seed] [--candidates out.csv]` matches every active catalog item on that host to a feed product by normalised URL (host without www, path without trailing slash, no query/fragment; a unique numeric id in both URLs as fallback) and classifies with ob_pricecheck's own statuses/rules (same/changed/out of stock/back in stock/no price/mismatch; extra status "not in feed", not logged). Regular price is used (a sale price is only named in `price_source`: "product feed from <store>, <date>"). Runs are logged in `price_checks`, so /admin/prices shows and applies them; apply = `ob_pricecheck.apply_check`. `--candidates` writes feed products not in the catalog (minus TVs, tablets, consoles, smart speakers, radios, monitors and safe/safety/secure/בטיחות titles) to a UTF-8-BOM CSV for the owner to pick from; the importer NEVER adds catalog items.
  via `--apply --write-seed`. NO_FETCH_HOSTS (ksp, payngo, homecenter) are still never read.

## New home checklist (2026-12-11)
- **One planning page (2026-12-26).** It also says what a first home costs: each line carries the price (`nis`) of the very item "turn this into my registry" adds, and the bar
  adds up the ticked ones (server for `?start=`, app.js after that). `?start=minimum|home|everything` ticks the lines whose starter `group` is in `SETUP_PRESETS`; the same links tick in
  place with JS. Opened that way, the page doesn't write to localStorage (`render(false)`) until a tick changes, so a link never replaces what a visitor saved. `/setup-cost` answers 301 to `/checklist?start=…`. `/build-my-list` (six questions) stays as a helper linked from it.
- `/checklist` (`checklist_page`, `checklist_sections()` in app.py; line list in `ob_checklist.py`; template checklist.html): public printable room-by-room list of ~89 product types with catalog price ranges, localStorage ticks (`ob_checklist_v1`), print CSS at the end of style.css. `POST /checklist/start` reuses `_setup_ticked_ids` + `_start_registry_from_ids(cap=60)` -> pending_add. To add a line, add a tuple in `ob_checklist.LINES` (hand types also need a `ckl_<id>` string in both languages and seed_keys); never rename a shipped line id (it is the tick key). The guide section `"cta"` key renders a link under a guide section.

## Category pages, funds (2026-11-12)
- `/gifts/<slug>` → `gift_category` (shelves by type, see Types above); URL slug ↔ internal category in `GIFT_CATS`; link with `gift_category_url(cat)`.
- A fund is just a registry item with no url and `chip_in=1` (`items_fund`); there is no separate table.

## Insights (2026-11-13)
- `/admin/insights` and `manage.py insights` both render `insights_data()`; add new headline numbers there, not in
  the template. Funnel step counts are table cohorts; `funnel_events` counters are shown beside them.

## Options and tiers (2026-11-15)
`catalog_items.option_group` (slug shared by alternatives) + `tier` [m36]. `option_group_items(db, item)` (≥2 active
members, tier then price) feeds the item page's `#options`; `option_count(item)` (cached per request) feeds the card
line. Set both in `seed_catalog.json` when adding an alternative; the catalog `model` line is public — keep research
caveats in `notes` (internal).
Groups with three tiers include the big appliances since 2026-11-22 (`fridge`, `washing-machine`, `dryer`,
`dishwasher`, `oven`) and, since 2026-11-23, `air-conditioner`, `water-bar`, `bed-frame`, `wardrobe`,
`shabbos-timer`, `mattress`, `mattress-single`, `bed-frame-single` and, since 2026-11-24, `microwave`,
`toaster-oven`, `slow-cooker`, `food-processor`, `heater`, `couch`, `dining-set`, `coffee-table`, `bookcase`,
`havdalah-set`, `mezuzah-case`, `challah-cover`, `tzedakah-box`, then `blender`, `immersion-blender`, `hand-mixer`,
`dehumidifier`, `small-freezer` (shown as "Freezers"), `frying-pan` (two options), `knife-block`, `dutch-oven`,
`water-filter-pitcher`, `standing-mirror`, `shoe-cabinet`, `area-rug`, `netilas-yadayim`, `mayim-achronim`,
`kiddush-fountain`, `esrog-box`, `shtender` (tabletop stands; drawing `#ill-shtender`) and, since 2026-11-29,
`platta` (four Shabbos hot plates; the quiz skips it in "one member per group" because step 4 already sized the
platta by the hosting answer), `dish-rack` and, since 2026-11-30, `chumash` (ArtScroll / Oz Vehadar) — 71 groups (the television group was removed 2026-11-25). `STORE_NAMES` (paste-a-link names) covers every catalog store domain. Quiz (ob_quiz.py): "two singles" swaps the furniture
group's double frame/mattress for the single groups (SINGLES_SWAP) at qty 2; "unsure" drops all bed sizes. "(Shabbos mode)" appears in an item name only when the store listing states one, and its
`notes` quote who the listing says approved it; never infer it from the brand.
Comparison pages: `/compare/<group>` (table + phone cards, each option with a store button through go_url) and
`/compare`, which since 2026-11-24 is in one section per category (CATEGORIES order, A-Z inside, chip jump links;
`compare_cards(db, slugs)` builds the cards). Guides end with a "Compare before you choose" box from
`guides.GUIDE_COMPARE` (guide slug -> group slugs; missing groups are skipped, a test checks they all exist).
Out of stock (2026-11-25): `in_stock_stand_in(db, row)` — a starter item marked `availability='unavailable'` whose
option group has an available linked member is shown (starter picker, /checklist, so also the totals) as the member
closest in price (never another starter item: it would be listed and totalled twice); `_catalog_stock_news()` (2026-11-28) puts a note on the couple's items page when a
registry item's catalog product is now unavailable, with a one-click add (button with formaction to
items_add) for `in_stock_alternative()`, the closest in-stock group member not on the registry yet; the quiz's
`_choose` passes over unavailable members while another can be bought. The seed keeps
the original as the starter, so flipping `availability` back restores it.
Audience (owner, 2026-11-25): a chareidi registry — no televisions or similar media devices in the catalog, guides or
comparison boxes. Universe (Nurlight) is the owner's preferred brand for Shabbos urns, kettles and plattas.

## We'll order it for you: concierge requests (2026-12-07)
**A reserved gift handed to us (2026-12-24)**: `/g/<token>/order` and `/b/<token>/order` (`?claim=` = only that one) -> `_held_order`, on
basket_order.html. It keeps the guest's claim (30-day hold, event "we order it") and adds the request(s) with its `claim_id`. Offered when
`can_order_instead` says so, also in the reminder and hold-ending emails (`order_instead_note`). While `claim_order(db, claim_id)` finds a request, the
gift can't be reported or cancelled by hand: `/g/<token>` redirects to the order's page and `/b/<token>` lists it apart; cancelling the order frees it.

A guest abroad asks the owner to order a catalog gift (`/concierge/<slug>`, SPEC_CONCIERGE.md). The site takes NO payment: the
request is a `concierge_requests` row [m41] plus two emails (guest confirmation in their language, owner notification in English
to `OB_CONCIERGE_TO`, default `OB_NOTIFY_EMAIL`); the owner emails a payment link by hand, orders, and moves `status`
(new/quoted/paid/ordered/delivered/cancelled) at `/admin/concierge`. Settings: `OB_CONCIERGE` (0 = off, routes 404),
`OB_CONCIERGE_FEE_PCT` (8), `OB_CONCIERGE_FEE_MIN` (35 shekels); `concierge_fee()` is the only fee calculation and the form never
trusts a posted fee. Eligible item = `concierge_ok(row)` (active, store url, price, not unavailable); Jinja globals
`concierge_ok/fee/url/reg_url`. From a registry item the form takes `reg`+`ri`, asks no address, and reserves the item through
`_reserve_store_item()` -> `_insert_claim()` (the same code `claim_item` uses; 30-day hold); admin cancelling the request calls
`_cancel_claim_row()` to free it. Delivered/cancelled blank the recipient's street/apt/city/phone. The thanks page reads the id from
`session["conc_done"]`, never from the URL.
Delivery (2026-12-13, SPEC_CONCIERGE_DELIVERY.md, m47 `delivery_nis`/`delivery_exact`): total = item + the store's delivery
charge + fee (fee on the item only). `ob_delivery.py` (pure) holds per-store rules with source URLs and `delivery_quote()`; an
unknown store or a large item is an estimate (`delivery_exact=0`, env `OB_DELIVERY_ESTIMATE_SMALL/LARGE`) until the operator
corrects it on `/admin/concierge/<id>`. `_concierge_amounts_text()` (returns a dict) builds every figure shown or emailed.
Order packet (2026-12-16): the top of `/admin/concierge/<id>` is a numbered checklist for placing the order by hand
(`_concierge_packet()` + `ob_packet.py`, pure). `ob_packet.fields()` splits what the guest typed into the boxes Israeli checkouts
ask for: first/last name (`split_name`), street + house number (`split_street`, both word orders, Hebrew), apartment + floor
(`split_apt`), the Hebrew city name from `_CITIES` (`city_he`; English spellings normalised) and a 10-digit 05x phone
(`phone_il`); each guess shows what was typed. Registry requests show the couple's delivery note instead. The plain store link is
the main button; an affiliate-tagged one is a separate button and counts no click (programs may not pay for self-placed orders).
Price drift (catalog price != `item_price_nis`) warns, offers a copy-ready "price changed" email and `POST .../reprice` (moves the
request to the new price + recomputed fee; only new/quoted/paid). `POST .../ordered` saves the store order number and sets
`ordered` in one go (refused when closed). `_concierge_updates()` gives copy-ready guest emails per stage (price changed /
ordered / delivered; keys `conc_upd_*`, EN+HE) because the quote email promises those notes. Step ticks live in the browser's
localStorage only (`ob-packet-<id>`, app.js). Closed requests show no packet fields (the address is gone).
Next actions (2026-12-16, round 2): `concierge_flag(r)` -> (key, label) per open request, most urgent first
(`CONCIERGE_FLAG_ORDER`: price changed before purchase, paid -> order, new -> quote (overdue after `CONCIERGE_QUOTE_DAYS`=1),
quoted 3+ days -> chase, ordered `CONCIERGE_TRACK_DAYS`=7+ days -> check delivery). Stage age = `updated_at` (status changes and
saves bump it). `/admin/concierge?todo=1` lists only flagged requests in that order; `concierge_todo_count()` feeds the chip and
the admin home button ("· N to do", links to the to-do view). Registry packets also show the couple's account email (stores need
a courier phone) and the registry city in Hebrew.
Sending from the page (2026-12-16, round 3): `POST .../send-quote` takes the operator's payment link (https only; made in
their own payment account, the site only emails it), sends the quote with a "Go to the payment page" button through the outbox
(`reply_to` = `OB_CONCIERGE_TO` or `OB_NOTIFY_EMAIL`), and moves new -> quoted; refused once paid. `POST .../send/<key>`
sends one of `_concierge_updates()` (price / ordered / delivered) only while it applies. `concierge_log` [m48] keeps the
request's history (`_concierge_log`: status moves, reprice, delivery change, `mail:<kind>` sends; never the address); the page
shows it and marks emails already sent ("Send again" asks to confirm).
Round 4 (2026-12-16): **guest tracking page** `/o/<token>` (`concierge_track`): token = request id signed with
`URLSafeSerializer(secret, salt="conc-track")` (`concierge_track_token/url`; nothing stored, rotating OB_SECRET_KEY breaks old
links). Shows item, total, "Going to" (couple, or recipient name + city in the reader's language, never street/phone), the five
steps (`CONCIERGE_STEPS`) dated from `concierge_log` kinds `status:<status>` (and `mail:quote`), the store order number, and the
next step (`conc_track_*`, EN+HE); cancelled shows a note instead. noindex + no-store + robots `Disallow: /o/`. The link goes in
the guest confirmation, every email sent from the admin page (`_concierge_send` appends `conc_track_line` + a button) and the
thanks page. **Registry sync**: when a request becomes `ordered` (either route) `_concierge_claims_ordered()` moves its claim
reserved/expired -> reported (actor 'owner', note 'concierge order'), emails the couple `mail_order_sent`, logs it; idempotent.
**Money** [m49 `paid_minor`, `paid_currency`, `store_paid_nis`]: `POST .../money` (operator-typed bookkeeping; the site still
takes no payment), `concierge_money_view()` (kept = guest paid in ₪ at today's rate - store charge), `concierge_earnings()`
summary line on the list page over ordered/delivered requests.
Round 5 (2026-12-16): **auto-deliver** — `claim_confirm` calls `_concierge_claim_received()`: a paid/ordered request
behind the claim becomes delivered (address cleared, logged; the guest already gets the registry's "your gift arrived" email,
so no second one). **Operator digest** — `send_concierge_digest()` emails `OB_CONCIERGE_TO`/`OB_NOTIFY_EMAIL` the flagged
requests (`concierge_todo_rows()`, urgency order) with links; `manage.py concierge-digest`, part of `daily`; sends nothing
when nothing is due. **Guest answers a price change** — `_concierge_price_question()` (catalog price != quote, status
new/quoted/paid) shows "go ahead at ₪X / cancel" on the tracking page; `POST /o/<token>/answer` (CSRF, rate limit
`conc_answer`, hidden `price` must match or it's refused as stale): yes = reprice (+ `owed_nis` [m50] when they had already
paid less), no = cancel if unpaid (frees a registry claim) or ask the operator to refund if paid; the operator is emailed
either way. Flag `owed` ("₪X more to collect before ordering") outranks `order`; `POST .../owed-received` clears it.
Round 6 (2026-12-17): `pay_link` [m51] is saved when a quote is sent; the tracking page shows "Go to the payment page"
while the request is `quoted`. `OB_CONCIERGE_PAYPALME` (name or paypal.me link, sanitised to [A-Za-z0-9]) makes
`concierge_paypalme_link(row)` = `https://paypal.me/<name>/<total><CUR>` (converted totals rounded UP), prefilled in the
send-quote form. A "Payment reminder" stage email (`conc_upd_remind_*`, with the pay button) appears once a quote has
waited 2+ days (`_days_since(updated_at)`). The list takes `?q=` (guest name/email, recipient, item, couple, store order
no., `#id`); `/admin/concierge.csv` exports every request's amounts and status (formula-safe via `csv_safe`, never the
address or phone).
Round 7 (2026-12-17): **Israel calendar** — `utc_to_il()`/`il_now()` (in ob_hebcal.py; zoneinfo Asia/Jerusalem, UTC+2 fallback),
`il_rest_day()` (Shabbos or Yom Tov via `ob_hebcal.day_note`, no second day), `il_working_day()` (Sun-Thu, not Yom Tov),
`working_days_between()`. "quote overdue" = a whole working day has passed after the request's Israel date
(`_quote_overdue`; Thursday-evening requests are due by end of Sunday). `send_concierge_digest()` sends nothing on Shabbos or
Yom Tov. **WhatsApp** — `POST .../whatsapp/<quote|stage key>` (needs a guest phone that `wa_number()` makes 8+ digits) logs
`wa:<key>` and redirects to wa.me with subject + body + tracking line (`concierge_wa_text`); the quote uses the saved
`pay_link`, else the PayPal.me suggestion, else "[PAYMENT LINK]". **Stats** — `concierge_stats(db, 90)` on the list: requests,
% reaching quoted/paid/ordered, cancelled, median hours to the first quote sent from the page.
Round 8 (2026-12-17): **Find my order** `/concierge/find` (linked under the request form): POST an email (honeypot,
rate limit `conc_find` 5/h) -> one email listing every request under that address (case-insensitive) with its tracking link;
the page always answers the same, so it reveals nothing. **Gift note to the couple**: `notify_owner` now accepts
`note={"en":..,"he":..}` (each reader gets their language); `_concierge_claims_ordered` passes the guest's gift note through
`mail_reported_note`. **Feedback** [m52 `rating`, `feedback`, `feedback_public`, `feedback_at`]: once delivered, the tracking
page asks 1-5 + optional comment + "may quote me" (public only with text); `POST /o/<token>/feedback` (delivered only, rate
limit `conc_feedback`); shown on the admin request page; `concierge_stats()` adds the average rating and up to 5 quotable
comments (first name only) for the list page.
Round 9 (2026-12-18, m53 `eta_date`, `guest_msg_unread`): **guest cancel** `POST /o/<token>/cancel` only while
new/quoted (`_concierge_cancel_unpaid()`: address wiped, reservation freed, logged; shared with the price "no"
answer), operator emailed; paid requests get "write to us" instead. **Guest message** `POST /o/<token>/message`
(honeypot, rate limit `conc_msg` 5/h, not on cancelled): emailed to the operator (reply_to = guest), logged as
`guest:message` (the guest's own words may contain an address), sets `guest_msg_unread` -> flag `reply` (top of
`CONCIERGE_FLAG_ORDER`) and a banner on the admin request page; `_concierge_send` and the WhatsApp route clear it, as
does `POST /admin/concierge/<id>/answered`. **Expected delivery** `eta_date` (YYYY-MM-DD via `parse_eta`, within a
year of today; shown as `eta_text` dd.mm.yyyy) from the ordered form or the save form: tracking page "Expected by",
`conc_upd_ordered_eta` in the ordered email, flag `late` once past (Israel date, `_eta_passed`); with a date set the
7-day `track` flag is skipped.
Round 10 (2026-12-18): `POST /admin/concierge/<id>/note` (text <= 1000) sends `conc_note_subj/body` (greeting with the
guest's full name) through `_concierge_send` (tracking link, reply_to operator, clears `guest_msg_unread`) and logs
`mail:note` "We wrote: <text>". `concierge_conversation(db, id)` = the `CONCIERGE_CONV_KINDS` log rows (guest:message,
mail:note) oldest first as {who you/us, text, at}; shown on the tracking page inside "Write to us" and in the admin
"Write to the guest" section (#write). `_concierge_log` keeps 1100 chars for those kinds (500 otherwise).
Round 11 (2026-12-19, m54 `link_url/link_name/link_name_he/link_store/link_image`): **link requests** have
`catalog_id` NULL. `concierge_link_store(db, url)` -> (store, ok): https only, ok for a host the catalog already uses
(its catalog store name, so `ob_delivery` rules apply: KSP ₪35) or any `*.il` domain (store = the domain, delivery an
estimate); a guest's post never fetches the link (no SSRF from guests). `GET/POST /concierge/link` (`concierge_link`,
template `concierge_link.html` + shared `_concierge_fields.html`): guest types url/name/price (1..
`CONCIERGE_LINK_MAX_NIS`=20000), or with `reg=&ri=` a couple's own registry item (no catalog_id, `_ritem_link_ok`) whose
url/name/name_he/price/image are taken from the registry and reserved like the catalog flow (`_concierge_reg_lookup`,
now shared with `_concierge_registry`). `concierge_reg_url` returns the link route for such items. `_concierge_item_row`
returns a `ConciergeLinkItem` (dict, missing keys '') with price_nis = the request's own price, so no price-change
question/flag ever comes from it; `concierge_is_link(row)`. Guest mail adds `conc_link_mail_note`; owner mail starts
"FROM A LINK". Admin: "from a link" badge, `POST /admin/concierge/<id>/link-price` (new/quoted only) sets the store's
price + fee, and re-reads the delivery charge from `ob_delivery.delivery_quote(link_store, price)` unless the request
has a `delivery` history line (the operator typed it by hand: kept); list/todo/digest/csv/find/search use
`COALESCE(c.name, r.link_name)`. Jinja global `concierge_link_url()`. The link field is a text input (inputmode=url),
so pasted share text gets through the browser: `link_in()` takes the first http(s) link out of it or adds
https:// to a bare address ("www.ksp.co.il/..."); `form_price()` reads "₪1,250.90", "250 ש״ח", "NIS 250" as whole
shekels and anything else ("abc", "inf") as 0 (refused).
`POST /admin/concierge/<id>/read-link` (`admin_concierge_read_link`, link requests only, operator presses "Read the
store's page"): one `ob_linkinfo.lookup` (its SSRF checks) + `link_prefill`; the name/price/stock it read go in
`session["conc_read"]` (shown in the "Not from the catalog" box and prefilling the store's-price form, only for that
request id), a `read` history line, and the page's picture becomes `link_image` when the request had none. Price,
fee and delivery change only when the operator then uses the price. Unreadable pages (KSP, 403/429) flash an error.
Round 12 (2026-12-24, m63 `together`): **several gifts ordered from one basket** are one `concierge_requests` row each (own
store, order number, tracking page), tied by `together` = the first one's id (0 = alone). `concierge_together(db, row)` = the
ones not cancelled; `_concierge_due()` = those one payment covers now; `_concierge_sum()` adds them up for the quote, PayPal.me
link, reminder, price question and thanks page. Send-quote from any of them sends one email with one link and marks all quoted;
"paid" on one marks all; ordered / delivered stay per gift. The fee is per gift (`concierge_fee`), delivery once per store
(`ob_delivery.quotes_together`: the charge sits on the first row of that store, the others are 0). Cancelling an unpaid one
(`_concierge_one_left`) works the delivery out again and, when a link had gone out, puts the rest back to `new` without it.
The choice's own text never says an amount (owner, 2026-12-24: "don't add so many details"); the next page does.
**A payment link is for one total.** Whatever changes the total of a quoted request (the guest agreeing to a new price, reprice, a link's
price, the delivery charge, one of several cancelled) goes through `_concierge_new_total` / `_concierge_requote`: the link leaves the guest's page, and
every request it paid for is `new` again, so the to-do list asks for a new quote. A new route that changes an amount must do the same. While a
price question is open the payment button is hidden for all of them, and no payment reminder is offered.
**An order and the reservation behind it (2026-12-24, run 5).** `_concierge_stuck(db, due, lang)` = {id: "price" | "gone" | "arrived"}: what keeps the guest
from paying now. Anything that shows or sends a payment link must be empty-handed while it isn't empty (the order's page, the reminder).
- "gone" = `_concierge_hold_gone`: the 30-day hold ran out and someone else has the gift, or it's off the registry. `_concierge_hold_paid` (status "paid")
  holds the gift for another 30 days, or returns True when it's too late and the owner is told.
- The couple's "Cancel reservation" (`claim_cancel`): unpaid order -> `_concierge_couple_off` (order cancelled, `mail_guest_order_off`, owner emailed); paid,
  ordered or delivered -> refused, the dashboard links to /contact. "It arrived" on an unpaid order tells the owner and can be undone (`can_unconfirm`).
- `_concierge_moved` (new delivery address, for what's already ordered) and `_concierge_registry_gone` (account deletion, before the DELETE) email the owner.
  The new address itself is never in the email. Any new way of deleting a registry must call the second one.
- `_concierge_settle(db, row, was, now)` keeps `owed_nis` right when a paid order's total changes, both ways. `_tell_operator` = an email to the owner.
- Dashboard rows carry `order` (its status), `order_line` (`dash_order_*`) and `order_address` (no address to send it to). The couple's email for an order alone
  is `mail_reserved_order` (`_mail_order_reserved`).
- `_concierge_todo(rows)`: the to-do list, its number and the digest. "quote", "chase" and "ending" are one line per order of several, the other flags one per gift.

**Until when to pay (2026-12-25, m69 `pay_by`, owner's decision).** `_concierge_pay_by(due)` works the date out (30 days after the request, a week after the quote
at least, no rest day); `_concierge_quoted(db, due)` stores it and holds the gifts past it. Every way a quote goes out must call it: send-quote, WhatsApp, and the
status "quoted" by hand. `_concierge_requote` clears it. `_concierge_pay_line` is the one sentence, for the quote (`{by}`), the reminder and the order's page.
- `cancel_unpaid_orders(db)` (`manage.py cancel-unpaid`, first in `daily`): quoted, past the date and `CONCIERGE_PAY_GRACE`; skipped while a price question is open or
  `_concierge_talking`. `pay_by` '' (never quoted, or quoted before m69) is never cancelled. `_concierge_cancel_unpaid(..., whole=True)` = all of an order at once.
- Flag "ending": from `CONCIERGE_ENDING_DAYS` before the date, the owner is told to mark it paid.

Round 13 (2026-12-24, m64 `qty`, `record_id`): **more than one of a gift**, and **the couple's own order**.
- `concierge_requests.qty`; **`item_price_nis` is the price of ALL of them** (as are the quote, the price question and `link-price`'s result; the
  owner types a link's price for one). `_concierge_figures([(item, n)])` is the one place that works out price, delivery and fee,
  `_concierge_insert()` the one INSERT, `_concierge_sum_page()` + `templates/_concierge_sum.html` the one box with the sum. It stands before the form on
  every order page. A couple's own-link gift shows its real sum too; "How the price works" is only for a guest's own link.
- `/registry/left/order` (`left_order`): the couple picks what nobody gave (`_left_orders`: always the whole open quantity, no chip-in gifts), sees the
  price (`basket_order.html` with `own`), sends. Written with `registry_id` NULL, the typed address and `record_id` = a `home_records` line.
  `_take_off()` takes the gifts off the registry (shared with "We bought it"). Cancelled by either side: `_own_order_back()` puts them back and deletes
  the line. Delivered: the line gets its date; until then it's not on "Receipts and warranties" (`home_rows`). `_being_ordered()` keeps such gifts out
  of "Removed" and out of `items_restore`. Status on `/registry/left` via `_own_orders()`.

## Send a gift, chessed, Baby & bris, product requests, deliver-after (2026-12-05)
`/send` is a no-registry gift flow that ends at the STORE: `send_page` (`/send`, `/send/for/<occ>`; `SEND_OCCASIONS`,
`SEND_CATS`, `send_items`), `send_item` (`/send/<slug>` GET + POST, the steps panel; fields never stored, never in a URL, rate
limit in memory via `_mem_rate_limited`), `send_shown` (counter beacon). app.js fills the panel client-side
(`[data-send-form]`, `#send-steps`, `data-copy` buttons) so the static export works; tools/export_static.py's demo.js lets
that one form submit. `baby` is a normal category (`GIFT_CATS["baby-and-bris"]`); the `baby` starter group appears only for
registries with `event_type='baby'` and is never ticked by a checklist start (`NON_SETUP_GROUPS`). `event_type='chessed'` has no
special code beyond the label and hint. `product_requests` [m39] is filled by `/request-product` (`_request.html` band) and
read at `/admin/requests`. `preferences_json.deliver_from` feeds the Jinja global `deliver_from_line(reg)`.

## Sending from abroad? (2026-12-08)
Optional Israeli bank account on `registries` (migration 42: `bank_*`), validated by `ob_security.validate_bank`, read by
`reg_bank(reg)` (None unless complete). `cash_ok` (pay links or bank) gates the cash card/modal/"send money" routes;
chip-in still needs a pay link. The cash modal's `details.abroad` shows copyable bank rows + `/go/transfer/wise|remitly`
(destination from `TRANSFER_SERVICES`, tagged by an admin affiliate rule on wise.com / remitly.com). The site still never
handles money. A bank-only registry's guest page (`/g/<token>`) shows no pay buttons, as there are none.

## Sending from the US (2026-12-21)
`us_holder/us_zelle/us_routing/us_account/us_kind` on `registries` (migration 57), validated by `ob_security.validate_us`, read
by `reg_us(reg)`. `reg_cash_ok(reg)` = pay link, Israeli account or US details: use it wherever "can guests send money" matters
(also a Jinja global; since 2026-12-22 the gifts page, the dashboard's gift count and /registry/check use it). Only chip-in and
funds look at `reg_pay_links` alone. Copy that every couple's guests read says "straight to the couple", not "payment link".
Never render the details into a page: `us_block` only shows a button; POST `/r/<slug>/us` (`us_details`) returns them.
`dollars_home()` in `_abroad.html` holds the couple's Wise/Remitly links (`?for=couple`).
The share kit's "abroad" message adds `share_msg_abroad_zelle` / `_usbank` when `reg_us` is set (never the details).
When a guest reveals the details inside the cash window, app.js sets that window's currency select to USD.
`us_details` counts `us_details_shown`; /admin/insights and `manage.py insights` show it (Guests) with how many registries have US details.

## Money for a gift with no price (2026-12-22)
`claims.amount_minor` is NULL, never 0, when the couple set no price (`claim_item`, `basket_page`; migration 58 cleared old
zeros). Test it with `is none`: pages then say `claim_cash_open` ("the amount is up to you") and the email uses
`mail_guest_next_cash_open`. `guest_report` takes an optional `amount` + `currency` for such a claim only; a listed price can't
be changed by the guest. Totals on the several-gifts pages leave these gifts out and say so (`basket_total_open`).

After the report the page says `guest_sent_line` with the typed amount (`_own_amount` in guest_manage.html:
`price_snapshot_minor == 0`), never "Amount to send", and the couple's email has it (`mail_reported_amount`).

## Taking back "I've bought/sent it" (2026-12-22)
`POST /g/<token>/not-yet` and `/b/<token>/not-yet` (one `claim`). `can_take_back(db, claim)`: status 'reported' and the last
'reported' event is the guest's own (a concierge order is reported by 'owner'). `_take_back` sets it to 'reserved', clears the
report and `thanked`, and holds it at least `TAKE_BACK_DAYS` (3) more days; a general cash gift (no item) is cancelled.
`_tell_taken_back` emails the couple (`mail_not_yet_*` / `mail_not_sent_*`). Rate limit `guest_not_yet`, 10 an hour. The pay
buttons on `/g/` are hidden after the report of a listed gift that can be taken back; a general cash gift keeps them,
because it's recorded as reported from the start.
`data-confirm` in app.js: on a button it asks on the click, on a `<form>` once, on submit.

## The gift's window, and large text (2026-12-29)
- "Gift this", "Send a cash gift" and the ✕ are links (`<a href="#claim-12" role="button" data-modal="claim-12">`). app.js opens the dialog and stops the link. Until it has loaded, without it, and on phones
  with no `<dialog>` (iPhones before iOS 15.4), the address shows the same window: `.modal:target` in style.css, only while `<html>` lacks `has-dialogs`. A new window needs both `href` and `data-modal`.
- Large text (a phone's own setting) and a page zoomed far in: nothing may be past the edge at 200% text on 375px, or with 250px left. The header wraps, two cards across become one (`max(8rem, 50% - 6px)`), the
  registry's progress and its button go under each other (`.reg-hero-far`). Prefer `flex-wrap` and sizes in rem to a breakpoint in px, which large text doesn't change. To check: set
  `font-size: 200%` on `<html>`, and look for elements past the right edge (the page itself never scrolls sideways, `overflow-x: clip`, so what's outside can't be reached at all).

## Small phones (2026-12-22)
The header must fit at 320px: its small sizes are at the end of style.css (`.site-header ...`), after the v5 ones. A grid
column minimum over 280px is written `minmax(min(340px, 100%), 1fr)`. `tests/test_small_phone.py` checks both.

## Accessibility (2026-12-10, SPEC_ACCESSIBILITY.md)
- Target IS 5568 / WCAG 2.0 AA, no overlay widget. Statement at `/accessibility` (keys `a11y_*`,
  `ACCESSIBILITY_UPDATED` in i18n.py, named contact from env `OB_ACCESSIBILITY_CONTACT`, `manage.py check` warns when
  unset). Rules for new templates: every `<img>` has alt (decorative `alt=""`), `aria-hidden="true"` on icon SVGs,
  every `target="_blank"` link ends with `<span class="sr-only"> {{ t('new_tab_sr') }}</span>`, visible label per
  field, one h1, JS scrolling via `scrollMode()`, check contrast >= 4.5:1 (3:1 for UI borders). Update
  `ACCESSIBILITY_UPDATED` after each re-audit. Tests: tests/test_accessibility.py.

## Seasonal collections (2026-12-08)
`ob_collections.py` holds the curated bilingual collections shown on `/gift-ideas#collections` (`collection_cards()`; `/collections` answers 301 there) and `/collections/<slug>` (pesach-kitchen,
shabbos-table, sukkos, chanukah, first-week, little-things: small everyday gifts, also offered by the list check under ₪200). A collection's items come from `rules` (explicit `seed_keys` first in the
given order, then lowercase `match` words found in name/name_he/seed_key, plus an optional `starter_group`), buyable ones
before the rest, max 48. `season` = the Yom Tov's first day as `ob_hebcal` numbers it (1 Nisan ... 7 Tishrei, 9 Kislev) with
weeks-before / days-after; `occurrence()` / `seasonal()` look at the Hebrew years around today (`ob_collections.today()` is
the test seam). In season: tag on its card, a homepage band (`season_bands()` in app.py, `.hx-season`) and a "Part of:"
link on member product pages. Collection pages reuse `_cards.html`'s `gift_card` with `back='coll'`. Add a collection = one
dict in COLLECTIONS (+ a tone in the two templates' `tones` maps if you want a colour); retire a product by marking it inactive
(its key may stay in `keys`, missing/inactive keys are skipped).

## Gift ideas by budget (2026-11-07)
`/gift-ideas[/<slug>]` → `gift_ideas()`; `IDEAS_BANDS` maps URL slugs to `CATALOG_PRICE_BANDS` keys and
`_band_items(db, key)` lists a band. A band's page has `BAND_SHELF` gifts of each category (`_band_shelf`: some of each type, from the middle of its prices,
cheapest first) and "See all 86", the catalog with both filters (2026-12-28; it was every gift on one page, 353 of them under ₪200). Don't put a whole band on a page again. Copy per band is `ideas_h_<key>` / `ideas_for_<key>` in i18n. Indexable
(no query args), in the sitemap and the static export.

## After the simcha (2026-11-04)
`registries.closed_at` [m31]: set = closed (thank-you card on `/r/<slug>`, no new claims or cash records,
brachos still open, out of the sitemap). Routes `registry_close` / `registry_reopen` → `_set_closed()`. The registry
route passes `after_days` (days since the date) for the "Mazel tov" line; the dashboard passes `after_days` +
`to_thank` for its panel.

## Share kit (2026-11-04)
`/registry/share` → `share_messages(reg, msg_lang)` per language (texts are `share_msg_<kind>` in i18n with
`{link}`, `{names}`, `{cash}`, `{n}`; `{cash}` on the abroad message = `share_msg_abroad_cash` when there's a pay link
or an Israeli account, plus the Zelle / US-account sentence when there are US details). The link is built per message language, not from `registry_share_url`
(which follows the UI language). app.js `[data-share-text]` input handler rewrites the message's
`[data-share-wa]` / `[data-share-mail]` hrefs and its `[data-copy]`.

## List check (2026-10-31)
`/registry/check` → `list_check(db, reg)`: open units per `CATALOG_PRICE_BANDS` band (status good ≥ `CHECK_FEW`,
few, none; the 1500plus band is "quiet" when empty and isn't shown), per room (`CHECK_ROOMS`, via `room_of`), plus `cant_give`
(no url and no `reg_pay_links`) and `no_price`. Suggestions: `_check_suggestions(db, have, band=|room=)`.
Add buttons post to `items_add` with `back=check&sec=`.

## Homepage v4 (2026-10-26) — see CHANGELOG for the section list
templates/index.html + the "Homepage v4" block at the end of style.css, all scoped to `.home` (`--ed` =
Fraunces / Frank Ruhl Libre, loaded via `{% block head_extra %}` on the homepage only). The floor plan is
inline SVG (viewBox 620×470); pins are positioned in % of `.plan-drawing`; the gift schedule is the
accessible list. Room tabs: `[data-rooms]` in app.js. Not yet rolled out to other pages (owner review).

## Visual system (v3 phase 2 + integration)
Parchment/navy/gold + Bellefair/Assistant kept. Glass surfaces (`.glass`, `.glass-panel`: translucent
card + `backdrop-filter`, solid `@supports not` fallback) on the sticky header, hero card, registry hero,
guest status card, modals. CSS-only motion: drifting hero light field, skyline draw-in, gold foil shimmer
on `.btn-gold`, `.reveal` section fade-ins — all off under `prefers-reduced-motion`. Category SVG
illustrations (`#ill-*` symbols in base.html) fill the reserved 4:3 `.gift-ph` box when an item has no
image; `<img>` errors fall back to the illustration via app.js (gift cards), and any other hot-linked store
picture (every one carries `referrerpolicy="no-referrer"`, which is how app.js finds it) is hidden when it fails, so a
product the store took down never shows a broken-picture icon (2026-12-20). Product cards (`.hx-pcard-img`: the
homepage rows and Send a gift) carry the item's drawing as a hidden `.ill-fallback` that app.js shows instead. All JS lives in `static/app.js`
(CSP `script-src 'self'`): modal open/close/focus-return, `data-copy` with prompt fallback,
`data-autosubmit`, `data-confirm`, `data-print`, `data-share-beacon`, category chip filter.
Gift grid: auto-fill ≥240px, 2 columns ≤520px, 1 column ≤430px. Prices/URLs/emails wrapped in
`.bdi`/`<bdi>` for Hebrew. Text people type (registry title/message/city, item names, guest names and
messages, delivery note, lead notes) is either `dir="auto"` (whole block, quotes included) or `<bdi>`
(inline), so an English line on a Hebrew page — or the reverse — keeps its own punctuation order. In a Hebrew
string never put a price or number right after a Latin `{store}` ("מ-KSP: ₪35" shows as "מ-₪35 :KSP"); word it
"המשלוח מ{store} עולה ₪{fee}" instead (`test_hebrew_price_never_follows_a_latin_store_name`). Header shows a currency toggle only when `OB_RATES` configures a second currency.

## Shared gift presentation (review pass 2026-09-17)
- `templates/_cards.html` — the only place a gift card / price line / facts block / status label is
  defined; import `with context`. Used by index (mode `link`), catalog (`catalog`), registry
  (`registry`), `/sample` (`sample`), the claim dialog, guest page and items page.
- `item_claim_breakdown(reg_id)` → `{item_id: {reserved, reported, received, committed}}` (expired
  reservations excluded); `item_claim_counts()` is a wrapper. `gift_status(item, breakdown)` returns
  `state` ∈ open|partial|reserved|reported|received and `left`. Templates never compute status themselves.
- Registry items carry `model`/`availability`/`notes*` copied from the catalog (migration 18).
  `refresh-registry-links` refreshes url/image/store/brand/model/notes unless overridden, and
  `availability` always; price only when it swaps the product (see above). Never qty/priority/note or any claim amount.
- `model_he` (migration 20) is the Hebrew description line, shown via `pick(item, 'model')`.
  Keep brand/model names in Latin and translate only the descriptors/caveats. It's an
  `_ADOPT_FIELDS` field, so the startup seed-sync fills it on a live DB where it's still empty;
  `refresh-registry-links --apply` then copies it to registry items. A test requires every
  active seed item with a `model` to have `model_he`.
- `featured_items(db, limit)` orders unavailable and url-less items last. `sample_registry(db)` builds
  the one sample fixture from it (synthetic states, no pay links, negative ids); `/sample` renders
  `registry.html` with `is_sample=True`; the homepage preview uses the same fixture.
- `registry_items.variant` is the couple's colour/size/model request, shown to guests as "They'd like:"
  by `gift_facts` (only when the row has `registry_id`). `note`/`note_he` stay private to the couple.
- `illustration_for(item)` picks an `ill-*` symbol from `_ILLUSTRATION_RULES` (keyword on name/seed_key)
  or the category drawing. Since 2026-11-15, 106 seed items carry `image` (the store's own picture, hot-linked;
  KSP pattern `https://ksp.co.il/shop/items/512/<item id>.jpg`) and `image_credit`; both are `_ADOPT_FIELDS`, so a
  live DB picks them up on start while still empty. `gift_media` shows the photo whole on white (`.gift-img`,
  absolutely positioned `contain`) and falls back to the drawing on error. Registry items copied before that date
  get pictures from `manage.py refresh-registry-links --apply`. IKEA product pictures end in `_s5.jpg`; `_s.jpg` is a designer's portrait.
- Catalog: `CATALOG_PRICE_BANDS`, `CATALOG_SORTS`, `CATALOG_PAGE_SIZE=24`; filters live in the URL.
- The couple's add-gifts grid on `/registry/items` (2026-12-21) is paged too: `ITEMS_ADD_PAGE_SIZE=36`, `?page=`
  with `cat`/`q`; each card is `#c-<id>` and `items_add` sends the couple back to the same page at that card.
  A search with fewer than 3 word matches adds the paste-list matcher's results, as on /catalog.
- Above the couple's own gifts on that page, from `MINE_FIND_MIN=12` gifts, a find box (`[data-mine-find]`, rendered
  `hidden`, shown by app.js) hides the `.mine-row`s whose `data-find` (name, name_he, brand, model, model_he, store,
  variant, lower case) lacks any typed word; niqqud and gershayim are ignored. Client-side only, nothing is sent; the
  `aria-live` line says "{n} of {total} gifts" (`mine_find_status`) or `mine_find_none`. Lot numbers keep their
  registry order while filtered. `.mine-row[hidden]` needs its own `display: none` (the row is `display: flex`).
- Guests get the same on the registry page (2026-12-21, run 3): from `REG_FIND_MIN=12` gifts, `[data-reg-find]` in
  `.reg-controls` (rendered `hidden`, shown by app.js). Each registry/sample `gift_card` carries `data-find` (both
  names, brand, store, variant, and the model line in the page's language only: the Hebrew page must not carry the
  English description, test_p2). The typed words are one more condition in `applyRegistryView()`, next to category, room, price and "still
  available"; typing resets the category chips and the room to all. No match puts `reg_find_none` in `#reg-count`.
- Both find boxes share app.js `findNorm`/`findParts`/`findMatch`: a typed word matches as typed, without its
  plural ending (`findSingular`, the rules of `ob_search._singular`) or as any word from `data-syn`, which is the
  Jinja global `find_synonyms` = `ob_search.page_find_map()` (the one-word `SYNONYMS`: shabbat -> shabbos,
  plata -> platta, פלטה -> פלטת). Add a spelling to `SYNONYMS` and the catalog search and both boxes pick it up.
- `fmt_date(iso)` Jinja global for human dates (EN/HE); stored dates stay ISO.
- Tooling: `tools/screenshots.py` (headless Chrome; needs ≥520px windows, phone checks in the Browser
  pane), `tools/render_private.py` (logged-in pages on a temp DB), `tools/export_static.py` (docs/; see "The preview's example couple").

## Guides (2026-09-22)
- `guides.py` — `GUIDES` list, `BY_SLUG`, `pick(obj, field, lang)`. Each guide: slug, icon (a symbol
  already in base.html's sprite), updated, title/summary (+`_he`), `sections` of
  `{h, p[], list[]}` (+`_he` twins, same lengths — enforced by a test), and a `cta` key into
  `guides._CTAS`. Routes `/guides` and `/guides/<slug>`; Jinja globals `gpick` and `guide_cta`.
  Add an article by appending to `GUIDES` — the index, sitemap, static export and screenshots tool
  pick it up automatically. Content must stay claim-free (see the test's `banned` list).
- Header nav collapses to the hamburger at **≤1200px** (not 900): six links plus the CTA no longer fit
  beside the currency/language toggles. Check both languages before adding a seventh nav item.
- Optional Hebrew inputs live in `<details class="he-fields">` (registry form, item edit), `open` when
  a Hebrew value exists. Field names and server handling are unchanged.

## Batch 2026-09-22
- `manage.py remind-claims` (daily, after `expire-claims`): see CHANGELOG; `claims.reminded_at`.
- Guest reminder (2026-12-11, migration 46 `guest_reminders`): registry page block "Remind me before the simcha" (only open,
  non-draft registries with a date 3+ days away) -> POST `/r/<slug>/remind` (`remind_guest`; stores email+lang+`send_on`+
  sha256 of a cancel token; the raw token lives only in the guest's session) -> `manage.py remind-guests` (inside `daily`, after
  `remind-claims`; `app.send_guest_reminders`) queues ONE email and deletes the row (closed/draft/past rows deleted unsent).
  Cancel: `/reminders/<token>/off` (GET = button only, POST deletes). Dashboard shows a count only. `app._today()` is the date
  helper tests pin. Spec: SPEC_GUEST_REMINDER.md.
- `count_page_views` after_request → `funnel_events` rows named `view:<endpoint>` for
  `PUBLIC_VIEW_ENDPOINTS`; `g.registry_owner_uid` is set by the registry route so owner self-views are skipped.
  `is_bot()` (User-Agent regex; empty UA counts as a bot) makes `track()` and the `/go/` click
  increments skip crawlers, link-preview fetchers and scripts; robots.txt disallows `/go/`.
- `/advertise` page (`advertise.html`, i18n `adv_*`); empty-ad "Your ad here" band in base.html.
- Registry browse controls (`#reg-controls`, `#only-available`, `#reg-sort`) handled in app.js
  `applyRegistryView()`; cards expose `data-cat`/`data-price`/`data-available`.
- `affiliate_note` i18n key: the only affiliate disclosure text — reuse it, don't write another.

## Terms of use (2026-10-22)
`/terms` → templates/terms.html, keys `terms_<section>_t/_b` (sections listed in the template). Draft
until `i18n.TERMS_REVIEWED` is True (page notice + `manage.py check` warning); `i18n.TERMS_UPDATED` is
the "Last updated" date. Keep its statements in step with the code (hold days, money flow, ads label).

## SEO / privacy facts (current)
`canonical_url`/`alt_urls`/`noindex` come from the context processor: canonical = path only (+`?lang=he`
for the Hebrew variant), hreflang en/he/x-default, `noindex` for admin/dashboard/account/edit/`/g/` pages,
non-public registries, and any page with filter/search params. JSON-LD: Organization+WebSite (home),
FAQPage (how-it-works), Article (guides), BreadcrumbList (gift-idea bands, gift sets, send items: `_crumbs_ld.html`, 2026-12-30); the logo there is `static/icon-512.png`. `/llms.txt` lists the main pages from T_EN strings. robots.txt disallows
/admin, /dashboard, /g/ — never /r/. Sitemap: public pages (+`?lang=he`) and `visibility='public'`
registries only. Guest names/emails/messages never appear in public HTML; the public registry page
shows only counts.

**Add a whole collection (2026-12-09).** `/collections/<slug>/pick` (`collection_pick`, login + registry required) lists a collection's gifts as a starter-style checklist (shared macro `_starter_card.html`, same `#starter-form` JS). Pre-ticked: one buyable item per option_group (the "standard" tier, else the cheapest; none if the group already has a member on the registry) plus every buyable ungrouped item; unavailable items are never pre-ticked; items already on the registry are disabled. POST adds the checked ones (qty 1..99, skips duplicates, only this collection's gifts) and redirects to `/registry/items#mine`.

## Security headers (2026-12-11)
Every response gets, from `set_security_headers` in app.py: a CSP (`default-src 'self'`; `script-src 'self'` with no inline scripts; styles `'self' 'unsafe-inline'`; fonts `'self'`; `img-src 'self' https: data:` because product pictures hot-link many store CDNs; `connect-src 'self'`; `frame-ancestors 'none'`; `object-src 'none'`; `form-action 'self'`; `base-uri 'self'`), nosniff, X-Frame-Options DENY, Referrer-Policy strict-origin-when-cross-origin, Permissions-Policy, and HSTS only when `OB_SECURE_COOKIES` is on. Never add an inline `<script>` or `on*=` handler (use `data-*` in static/app.js). Private pages are listed in `NO_STORE_ENDPOINTS`. Password-reset mail is only sent when `OB_BASE_URL` or `OB_ALLOWED_HOSTS` is set on the live (https) setup. Full audit table: CHANGELOG_AI.md 2026-12-11.
- **Link and picture check (2026-12-11, migration 45 `link_checks`):** `manage.py check-links [--limit N] [--host H] [--apply]` via `ob_linkcheck.py` (injectable fetch/validate/clock; real fetcher reuses `ob_linkinfo`'s pinned connections and `check_url` on every redirect hop). Never requests `ob_pricecheck.NO_FETCH_HOSTS` (url or image). Statuses ok/moved/broken/refused/error; 403/429 = refused, never retried. `--apply` clears only broken `image` values; store URLs are never rewritten. One row per (item, kind). Results at `/admin/links` (read-only, English) + broken count on `/admin`. Weekly task in DEPLOY_AI.md; `daily` unchanged.

## The preview's example couple (2026-12-24)
The public preview on GitHub Pages has no server, so `tools/export_static.py` writes every page as a file, including a tour of a made-up couple.
- `tools/demo_tour.py`: `seed(A)` makes Chana & Moshe with gifts, guests, questions and an order, through the app's own forms on a temporary
  database (never a real one, and mail is switched off). `tour(A, st, lang)` opens each page as the couple or a guest, presses the buttons, keeps the
  page that follows, and puts the database back. Each page says its folder, its side, which folder a link means and what its forms open next.
- `export_static.py` rewrites links and forms for a plain folder: `data-demo-next` (where a form leads, by way of giving), `data-demo-off` (no page for
  it), `data-demo-pay` (would be the couple's PayPal; `="order"`: the payment link of an order with us). It removes form tokens and prints "not in the preview" for links with no page. Several processes
  share the work, each with its own copy of the database. `--only-demo` writes just the tour (the test uses it).
- `tools/demo.js` runs before app.js and answers forms and fetches on the page; `tools/demo.css` is the bar and the notice; `tools/demo_index.html` is
  the list of examples at `/demo/`. These three are in the preview only. Their texts are in English and Hebrew in the files themselves, not in i18n.py.
- A new page for couples or guests: add it to `tour()`, and to the list in `demo_index.html` if it's worth a look. The dates come from the day of export.
- The old `/sample/` and `/registry/` addresses lead to `/demo/registry/`. On the real site `/sample` is unchanged.
