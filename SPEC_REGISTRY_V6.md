# Registry v6: faster giving, own look, instant editing (2026-12-21)

Owner approved all five parts on 2026-12-21 ("Build all five"). Test registry behind it: 28 gifts, phone 390x844:
first gift 1,057px down, page 11,759px long, one form and one private link per gift.

## Intent
A guest on a phone sees gifts at once and can give several in one go. A couple shapes the registry without waiting for
page loads, and it looks like theirs. Nothing here touches money: payments stay on the couple's own links and stores.

## Constraints
EN + HE for every string, RTL checked. No new dependencies, no build step, no inline scripts (CSP). Works without
JavaScript, except the basket, dragging and undo, which are hidden then. "registry", never "gift list"; "Shabbos"; no hearts,
no people, no paper props, no serif italics. Existing private links (`/g/<token>`) and emails keep working.

## Approaches considered
- Basket: (a) one claim row per gift, tied by a group with its own private link [chosen: every existing screen, count,
  export and reminder keeps working on claims]; (b) one claim holding many items (would rewrite all of them).
- Basket contents before sending: (a) in the guest's browser [chosen: no row for people who never finish];
  (b) server session.
- Order: (a) a `position` per gift, used once the couple drags [chosen]; (b) renumbering "most wanted" levels.
- Covers: (a) drawn SVG files in static/covers with a palette each [chosen]; (b) uploaded photos (moderation, storage,
  pictures of people).

## 1. Guest page
- No store category bar on `/r/<slug>`, `/sample`, `/g/`, `/b/` or the basket page. Header and footer stay.
- Compact head on phones. Order: head, title + category chips, filter button, gifts, then cash card, notes, share, bracha.
- Phones: two cards across; filters, room drawing behind "Filter". Card = picture, name, price, store, one button, "+".
  Model line and the "price checked" date are in the gift window; "estimate", "out of stock" and chip-in progress stay.
- Tapping the picture opens the gift window. The affiliate line sits in the gift window by the store link and under the gifts.
- Target: first gift's top above 500px at 390x844 (was 1,057); 28 gifts under 7,500px (was 11,759).

## 2. Gift basket
- "+" on every open gift that isn't a chip-in. Kept in `localStorage["ob_basket_<slug>"]` as a list of item ids.
- Bar at the bottom: "2 gifts · ₪543" + "Give these gifts" -> `GET /r/<slug>/basket?items=12,15` (max 20).
- Basket page: each gift with quantity (when more than one is open), store or money (when both work), remove; then name,
  email, message once. `POST` to the same address.
- All or nothing: if any gift was taken meanwhile, nothing is reserved, the page says which, keeps what was typed, and
  drops that gift. The whole check runs in one write transaction.
- Tables (migration 55): `claim_groups(id, registry_id, token_hash, form_key, lang, created_at)`, `claims.group_id`.
  The guest's message is stored on the first claim only (else the keepsake repeats it); if that claim is cancelled it moves
  to another live one.
- `/b/<token>`: gifts grouped by store with order links, address with copy, money gifts with the total and the couple's
  payment links. "I've bought/sent these" for ticked gifts, with one note. Cancel one gift. Email me this link.
- One email to the couple per basket and per report; one to the guest. `remind-claims` sends one reminder per basket.
- A repeated submit (same form_key) goes to the same `/b/` page.

## 3. Covers
- `registries.cover` (migration 56). Keys: blush (default, plain), rimonim, olive, yerushalayim, candles, tiles.
- Radio cards with a preview on the registry form. Used on the couple's page and the printed insert. Unknown key -> blush.
- Text on every cover is at least 4.5:1.

## 4. Instant editing (`/registry/items`)
- Quantity and "Most wanted" save on change (JSON), with "Saved" / the server's reason when refused, and the old value back.
- Drag by a handle, arrow keys on the handle do the same. `registry_items.position`, `registries.own_order` (migration 56).
  Once dragged, guests see that order; new gifts go last. "Back to most wanted first" undoes it.
- Remove shows "Removed · Undo" in place. Row is kept as `archived=2` with `removed_at`; undo works for an hour; purged on
  the next visit after that. A gift with claims stays `archived=1` as before and can also be undone.
- "Add" on the items page and the catalog adds in place, without a page load.

## 5. Dashboard
- Head: title, next step, then three tiles: Gifts (n on registry, n reserved), Thank-yous (n to write), Share (views, copy
  link). "See it as guests do" and "More" (edit, cover, list check, together, export, another registry, account).
- The setup checklist folds; the next step already shows the one that matters.

## Review focus (each has a test)
1. Two guests submit baskets with the same last gift: the second gets a clear message, nothing half-reserved.
2. Basket holds a gift that was removed, is a chip-in, or belongs to another registry: ignored, never an error.
3. Helper or stranger posts an order with ids from another registry: only this registry's own gifts move.
4. Undo after someone re-added the same catalog gift: no duplicate.
5. Expired session or refused save while editing in place: the page says so and shows the real value.

## Tasks
1. Guest page (base.html block, registry.html, _cards.html, CSS, app.js) - tests/test_registry_v6_guest.py
2. Basket (ob_db m55, app.py, basket.html, guest_basket.html, manage.py reminder, app.js) - tests/test_basket.py
3. Covers (ob_db m56, ob_covers.py, static/covers, form, insert) - tests/test_covers.py
4. Instant editing (app.py, items.html, _mine_row.html, app.js) - tests/test_instant_edit.py
5. Dashboard (dashboard.html, CSS) - tests/test_dashboard_v6.py
6. Full suite, browser check at 390 and 1280 in EN and HE, docs.
