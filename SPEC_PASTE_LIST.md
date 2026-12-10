# SPEC: paste your list (2026-12-11)

## Why
Most couples arrive with a list already: in a notes app, a WhatsApp message from a mother, an Excel sheet, often half
English half Hebrew ("plata, meicham, 2 sets of sheets 160x200, mixer"). Retyping it item by item is where people give
up. Paste it once; the site matches each line to the catalog and the couple confirms.

## Flow
1. On `/registry/items` (and in the empty-registry "Next step" card on the dashboard, as a third option): a
   `<details>` "Already have a list? Paste it" / "כבר יש לכם רשימה? הדביקו אותה" with a textarea (max 4,000 chars,
   max 80 non-empty lines) and a button. POST `/registry/items/paste` (CSRF, rate-limited like the other add routes,
   owner or helper of the active registry).
2. Parsing (pure function, new module `ob_match.py`): split on new lines, and on commas/semicolons when a line has no
   spaces-separated sentence (keep it simple: split on newlines; then split a line on `,` or `;` only if every piece is
   short, ≤ 4 words). Strip bullets/numbers ("1.", "-", "•", "*"), trailing punctuation. Quantity: leading/trailing
   `2x`, `x2`, `2 ×`, `(2)`, a leading number followed by a space ("2 sets of sheets") → qty 2 (cap 10). Empty lines and
   lines under 2 characters are dropped.
3. Matching (pure, `ob_match.match(line, catalog_rows, lang)`): score active catalog items by token overlap between the
   line and the item's name, name_he, model, brand, option_group name and category label; English lower-cased, Hebrew
   with niqqud and the ה/ו/ל/ב prefixes stripped for comparison; sizes like `160x200`/`160×200` normalised. A small
   synonyms table maps common Yeshivish/transliterated/Hebrew words to catalog terms, at least: plata/platta/blech/פלטה,
   meicham/urn/מיחם, becher/kiddush cup/גביע, leichter/candlesticks/פמוטים, mixer/מיקסר, sheets/מצעים, towels/מגבות,
   pots/סירים, dishes/צלחות/כלים, cutlery/סכו״ם, fridge/מקרר, washing machine/מכונת כביסה, dryer/מייבש, microwave/מיקרוגל,
   kettle/קומקום, toaster oven/טוסטר אובן, vacuum/שואב אבק, iron/מגהץ, mattress/מזרן, duvet/שמיכה, pillow/כרית,
   havdalah/הבדלה, challah board/קרש חלה, menorah/חנוכייה, siddur/סידור, stroller/עגלה, crib/cot/מיטת תינוק.
   Prefer items in a comparison group's "standard" tier when several items tie, then in-stock, then featured.
   Return the best match plus up to 2 alternatives (different items), each with a score; below a threshold → no match.
4. Review page (`templates/items_paste.html`): one row per line — the pasted text, the best match (picture, name,
   price, store) preselected, a select to pick an alternative, "Add as my own idea (no store link)", or "Skip"; qty
   field. Lines with no match default to "Add as my own idea". One "Add N gifts" button → POST
   `/registry/items/paste/confirm` with the choices (catalog ids validated server-side; never trust names/prices from
   the form for catalog items — read them from the DB). Catalog items are added the same way the catalog "add" does
   (reuse the existing helper: same fields copied, same defaults, same duplicate handling — if the item is already on
   the registry, bump nothing and report it as "already on your registry"). Own ideas become `kind='idea'` rows with
   the pasted text as the name.
5. After adding: redirect to `/registry/items` with a flash "Added N gifts (M were already on your registry)".
   Nothing is stored between step 1 and 4 except in the form itself (the review page carries the parsed lines in
   hidden fields; no new table).

## Rules
EN + HE strings; no banned words; "registry" in English, רשימה in Hebrew. Works for helpers too. No network calls.
No new dependency.

## Tests (tests/test_paste_list.py)
Parser: bullets, numbers, quantities (2x, x2, "2 sets"), comma-split of short pieces, caps (80 lines, qty 10).
Matcher: English, Hebrew with prefixes (״והפלטה״), Yeshivish synonyms (plata, meicham, becher), sizes (160x200 sheets),
no-match below threshold, tier preference. Flow: paste → review shows matches → confirm adds catalog items with
DB prices (a tampered price in the form is ignored), ideas for unmatched, duplicates reported, helper can do it,
other people's registry can't, CSRF required.
