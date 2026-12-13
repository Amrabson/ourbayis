# SPEC: the store's delivery charge in "We'll order it for you" quotes (2026-12-13)

## Why
When the operator orders ONE gift for a guest, the store charges the operator for delivery. Today the quote is
item price + service fee, so the delivery charge comes out of the operator's pocket. The quote must include it.

## Data: `ob_delivery.py` (new, pure)
A table per store (keys = the catalog's `store` names), from the stores' own delivery pages, checked 2026-12-13
(sources in the research file; copy each source URL into the table as a comment or field):

| store | rule |
|---|---|
| KSP | ₪35 (KSP's delivery policy); no free threshold found |
| IKEA | 5% of the item price, at least ₪290 |
| Heichal Menachem | ₪35 up to ₪250, ₪30 up to ₪400, ₪22 above (first carton) |
| Bug | ₪29 up to ₪248, ₪19 from ₪249, free from ₪399 |
| Vardinon | ₪30, free from ₪299 |
| Golf & Co | ₪24 up to ₪199, ₪14 from ₪199, free from ₪349 |
| Shilav | ₪29, free from ₪199 (furniture: see large items) |
| Fox Home | ₪25, free from ₪249 |
| Hazorfim | ₪39, free from ₪399 |
| Homestyle | ₪25, free from ₪299 |
| Kdusha | free from ₪599; below that unknown → estimate |
| Baby Star, Motsesim | free from ₪199 (not furniture); below that unknown → estimate |
| Machsanei Chashmal | appliances usually marked free delivery; stairs/crane extras → treat as large-item estimate |
| Judaica WebStore | ships from abroad (USD 9.95 ≈ ₪35 + possible import charges) → ₪35, `foreign=True` |
| everything else (ACE, Cookshop, Lastprice, Pomeranz, Home Center, Judaica Gifts, Hakol LaBait, Culinartica, Classica Asher, Avi Sofer, Lev HaBayit, Moonled, …) | unknown → estimate |

`delivery_quote(store, price_nis, item) -> (nis: int, exact: bool)`:
- known rule → that charge, `exact=True` (free → 0).
- unknown store → `DELIVERY_ESTIMATE_SMALL = 40`, `exact=False`.
- large items — category `appliances` with price ≥ ₪1,000, or option groups/types that are furniture or big
  appliances (fridge, washing machine, dryer, dishwasher, oven, air conditioner, couch, bed frame, wardrobe, mattress,
  dining set, chest of drawers, baby crib, stroller bundles…) — use the store's large-item rule when known (IKEA's rule
  already covers furniture), otherwise `DELIVERY_ESTIMATE_LARGE = 250`, `exact=False`.
- Both estimate amounts overridable by env (`OB_DELIVERY_ESTIMATE_SMALL/LARGE`) like the fee settings.

## Quote
- Migration 47: `concierge_requests` += `delivery_nis INTEGER NOT NULL DEFAULT 0`, `delivery_exact INTEGER NOT NULL
  DEFAULT 1`. Old rows: 0 / 1 (unchanged totals).
- Total = item price + delivery + service fee. The service fee stays computed on the item price only.
- Concierge request page (`templates/concierge.html`, "What it adds up to"): a new line "Delivery from {store}" /
  "משלוח מ{store}" with the amount, or "Delivery (estimate)" / "משלוח (הערכה)" with "about ₪40" and the hint
  "We check the exact delivery charge with the store and tell you before you pay." Free → "Free" / "חינם".
- The catalog item's concierge box (`conc_box_b`): "You pay the item price, delivery from {store} (about ₪{d}) and a
  service fee of about ₪{fee}; …" (EN + HE; for free delivery say "delivery is free from this store at this price").
- Emails: guest confirmation (`conc_mail_guest_body`), operator notification, the copy-ready quote
  (`_concierge_quote` / `conc_quote_body`), the thanks page and `/admin/concierge` detail all show
  item + delivery (+ "estimate" when not exact) + fee = total. Keep `_concierge_amounts_text` as the single place that
  builds those figures.
- Foreign store (Judaica WebStore): add one line that import charges may apply, in the same places.
- Admin detail: the operator can correct the delivery amount (a small number field, POST + CSRF) before sending the
  quote; saving recomputes the total and sets `delivery_exact=1`.

## Rules
EN + HE for all strings; no banned words; accessibility as the rest of the form; no payment handling added.

## Tests (tests/test_concierge_delivery.py)
Rules per store (KSP flat, IKEA 5%/min, Heichal/Bug/Golf tiers, free thresholds, unknown → estimate, large-item
estimate, foreign note); the request page shows the delivery line and the right total; stored row has delivery_nis /
delivery_exact; emails and the copy-ready quote include delivery; admin correction recomputes; migration 47 keeps old
totals; the catalog box text in both languages.
