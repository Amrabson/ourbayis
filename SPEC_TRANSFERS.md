# SPEC: "Sending from abroad?" — bank details + transfer-service links (2026-12-08)

## Why
Many guests live abroad and send cash gifts through PayPal, which adds its own currency-conversion fee. Transfer
services (Wise, Remitly) send from a foreign bank or card straight into an Israeli bank account. Both run affiliate
programs open to individual website owners (Wise via Partnerize, Remitly via Impact) that pay per new customer.
So: couples may add their Israeli bank account; guests abroad see it in the cash-gift window with links to those
services; OurBayis may earn a referral fee. **The site still never receives, holds or forwards money** and never
takes a cut of a gift. Research with sources: owner's scratchpad (cash_gift_research.md), not in the repo.

## A. Couple side
- Migration 42: `registries` += `bank_holder`, `bank_code`, `bank_branch`, `bank_account`, `bank_iban` (TEXT DEFAULT '').
- Registry form, in the same section as the PayPal/Stripe/Bit links: an optional fieldset
  "For guests abroad: your Israeli bank account". Fields: account holder name (≤120); bank (a `<select>` of Israeli
  banks by code, see table; plus "Other" = code `0`); branch (1–3 digits); account number (2–13 digits);
  IBAN (optional). Hint under it: "Guests abroad can send money with a transfer service straight to this account.
  Anyone who opens your registry can see it in the cash-gift window." (EN + HE).
- Validation (server side, in a pure helper in ob_security.py, unit-tested):
  - IBAN: strip spaces/dashes, upper-case; must match `^IL\d{21}$` and pass the ISO 13616 mod-97 check.
    Israeli IBAN layout: `IL` + 2 check digits + 3-digit bank + 3-digit branch + 13-digit account.
  - If an IBAN is given and bank/branch/account are empty, fill them from the IBAN (strip leading zeros of branch
    and account for display). If both are given and disagree, error.
  - Complete = holder + (valid IBAN, or bank code + branch + account). All-empty is fine (feature off).
    Anything partial → the form shows an error and saves nothing (same pattern as the pay-link errors).
- The account data download (JSON export) includes the five fields; deleting the account deletes them with the row.
- Couple dashboard: where the cash-gift links are summarised (or the setup checklist, whichever exists), a one-line
  tip when the registry has pay links or none but no bank details: "Guests abroad? Add your bank account so they can
  send with a transfer service." linking to the registry form's fieldset (anchor). Never show it once bank details exist.

Banks (code → EN / HE, BIC only where listed):
10 Bank Leumi / בנק לאומי (LUMIILIT) · 12 Bank Hapoalim / בנק הפועלים (POALILIT) · 11 Israel Discount Bank /
בנק דיסקונט (IDBLILIT) · 20 Mizrahi-Tefahot / מזרחי טפחות (MIZBILIT) · 31 First International Bank /
הבינלאומי (FIRBILIT) · 17 Mercantile Discount / מרכנתיל דיסקונט · 14 Otsar Ha-Hayal / אוצר החייל · 54 Bank of
Jerusalem / בנק ירושלים · 46 Bank Massad / בנק מסד · 4 Bank Yahav / בנק יהב · 9 Postal Bank / בנק הדואר ·
18 One Zero / וואן זירו · 0 Other / אחר.

## B. Guest side (registry page)
- Today the cash card, the cash modal and the "send money" route options are gated on `pay_links`. Introduce
  `cash_ok = bool(pay_links or bank)` where `bank` is the dict of complete bank details (or None), and gate the cash
  card / modal / "send money instead" options on `cash_ok`. Pay-link buttons render only when there are pay links.
  Chip-in and funds follow `cash_ok` too since v13 (2026-12-24); before that they needed a pay link.
- Inside the cash modal, step 1, after the pay-link buttons (or alone if there are none): a `<details class="abroad">`
  "Sending from abroad?" (open by default when there are no pay links). Content:
  1. "A transfer service can send money from your bank or card abroad straight to {couple}'s Israeli bank account.
     Before you send, compare how many shekels will arrive."
  2. A small definition list: Account holder · Bank (name + code) · Branch · Account number · IBAN (only if given)
     · SWIFT/BIC (only for banks with a BIC above). Each value `dir="ltr"` with a Copy button using the existing
     `data-copy` pattern in static/app.js.
  3. Buttons "Wise ↗" and "Remitly ↗" → `/go/transfer/wise`, `/go/transfer/remitly`, `rel="nofollow sponsored noopener"`,
     `target="_blank"`.
  4. Disclosure (small text): "OurBayis may earn a referral fee if you open an account through these links, at no
     cost to you. PayPal also works, but it adds its own currency-conversion fee."
- Step 2 ("tell them it's from you" / record the cash gift) is unchanged and applies to bank transfers too.
- The sample registry (`/sample`) does not show bank details (no fake account numbers anywhere).
- All strings EN + HE in i18n.py. No banned words (safe/secure/best/top/leading…; Hebrew בטוח/בטיחות/מאובטח/מוביל).

## C. Redirect route
- `GET /go/transfer/<provider>`, provider in `TRANSFER_SERVICES = {"wise": "https://wise.com/", "remitly":
  "https://www.remitly.com/"}`; anything else 404. Destination always from that dict (never from the query
  string), passed through the existing `_affiliate_destination(db, url)` so an admin affiliate rule for `wise.com` /
  `remitly.com` (kind `wrap` for Partnerize/Impact tracking links) tags it once the owner is approved. `track("transfer_click")`
  (skip bots like the other /go routes). 302.
- /admin/affiliates: one hint line: "Transfer services: after joining Wise (Partnerize) or Remitly (Impact), add a rule
  for wise.com / remitly.com so the 'Sending from abroad?' buttons carry your link."
- /admin/insights (or wherever handoff clicks are counted): show transfer clicks.
- The static export: `/go/transfer/*` is not exported (no server); the sample shows no bank block anyway.

## D. Legal pages
- Privacy, "What we store": add that bank details a couple chooses to add are shown to anyone who opens the
  registry's cash-gift window and are deleted with the account. Terms, "If you run a registry": add only a bank
  account that is your own. Affiliate section: transfer-service links may earn a referral fee. EN + HE.

## E. Tests (tests/test_transfers.py)
IBAN check (valid / bad checksum / wrong country / spaces), fill-from-IBAN, partial → error, the modal shows the block
only with complete details, cash card appears with bank details and no pay links, chip-in works with only a bank account (v13),
/go/transfer/wise 302 to wise.com, unknown provider 404, affiliate wrap rule applies, export includes the fields,
sample has no bank block, every new i18n key in both languages, banned-word check on the new strings.
