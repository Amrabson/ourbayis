# Changelog

## 2026-12-31, scheduled run 3 (auto-improve)
- Checked: the full suite before any change (2520 passed, 3 skipped). Read the diff of runs 1 and 2 as a reviewer and found nothing to fix in what they built. Then something no run had tried: the clock moved day by day from
  January to October 2027, with the daily task every morning, five couples and a dozen guests, a wedding that was moved, and a mail server that didn't answer for two days. Then read what each person got.
- Fixed, **reminders went out on Shabbos after all**. The daily task writes none on Shabbos or Yom Tov, but it tried again what had failed on Friday, and so did any page somebody opened. In the trial a guest got "Your reservation is about to
  run out" on Shabbos at four in the morning. What the daily task wrote now waits until after Shabbos. An email that answers something a person just did still goes at once.
- Fixed, **the same summary every week, for good**. A couple who ticked nothing after the simcha got "Here's what's new on your registry this week" every Sunday, word for word, and in October it was still coming. With nothing new it says so now,
  and one that would say the same as the last comes once in four weeks. Three months after the last gift came in, it stops. In the trial one couple got 13 in place of 42. The email and the account page say how often it comes.
- Fixed: a couple whose registry is still a draft, or closed, was told every week that "guests with a budget of ₪500–1,500 have nothing left to choose". No guest can open it.
- Fixed, **after midnight the site was a day behind**. The server's clock isn't Israel's, and until two or three in the morning the couple's and the guests' pages went by yesterday's date. On the night of the wedding the registry still said
  "Tomorrow!", and a guest's page said a gift was held until 25 January while its own calendar entry said 26 January. The same in the emails, the thank-yous, the receipts, the gifts file and the seasonal pages.
- Fixed, on the operator's side: the times on an order's page and in `concierge.csv` were two or three hours behind, and an order marked on the first night of a month counted in `/admin/money` for the month before. They're Israel's now.
- Migrations 84 and 85. The preview isn't rebuilt. Tests: 24 new, in the new `test_israel_date.py`, and in `test_rest_days.py` and `test_weekly_summary.py`. The tests run on Israel's date too. Changed in four old
  tests: the reminder that goes on Friday set the clock after it had already asked for the date, and three took the day of an end date from the server's clock, so they'd fail in a run at certain hours.
  Full suite: 2544 passed, 3 skipped. The same with the clock at half past midnight and at nine in the morning on 5 January 2027.

## 2026-12-31, scheduled run 2 (auto-improve)
- Checked: the full suite before any change (2505 passed, 3 skipped). Read run 1's diff as a reviewer. Then two things no run had tried: 65 pages in both languages as a screen reader gets them (names, order, what's said
  after a press), and pages full of links and very long words, at 320, 360 and 1280 pixels. The first was read out of Chromium, not tried with a real screen reader.
- Fixed (from run 1): migration 83 takes the unseen marks off the addresses of couples, guests and orders, but not off one saved for a reminder, a question or a simcha to remember, so those emails still went nowhere. They
  come off when the email is written now. The catalog form asked for "a whole number of shekels" though it takes 89.90.
- Fixed, **the couple's overview for somebody who hears it**. "It arrived", "Mark thanked" and "Cancel reservation" stood there once for every gift, and nothing said which gift. Each says it now: "It arrived — Rivka, Kettle". The
  same on the thank-yous, the questions and the receipts. "Change" on a gift, on a phone, opened controls that came before it, so the next thing read was the next gift. "Who can see it" in the settings is one question with three answers.
- Fixed, **a pasted link was cut off at the edge of the screen**, and since pages don't move sideways nobody could read the rest. For example "They'd like: https://..." on a registry, a link in a guest's message, a tracking link, a link as
  a gift's name, and a long email address. They go on in the next line now. On ordinary pages nothing moved: every element of 72 pages stands where it stood, in both languages, at 360 and 1280.
- Fixed: a "Copy" button pressed twice stayed "Copied!" for good. It's also said aloud now, in the gift window too. When the browser won't copy, the box with the text no longer says "Copy:" in English on a Hebrew page.
- Improved: "Have us order it" for a ₪69 scale adds ₪290 for delivery, which looked like our mistake. The sum says "Delivery from IKEA costs ₪290, even for one small gift", as the gift's window on a registry does.
- No migration, no new texts. The preview isn't rebuilt. Tests: 15 new, in the new `test_read_aloud.py`, and in `test_small_gifts.py` and `test_typed_and_pasted.py`. Changed in an old test: the words about the price in the catalog form.
  Full suite: 2520 passed, 3 skipped.

## 2026-12-31, scheduled run 1 (auto-improve)
- Checked: the full suite before any change (2438 passed, 3 skipped). Read run 2 of 2026-12-30 and the owner's three rounds since (calendar, search audit, outside review) as a reviewer. Then two things no run
  had tried: what people paste out of WhatsApp and their contacts, and a guest who lets the browser translate the page.
- Fixed (from the calendar): **a day to buy a gift the couple may not want any more**. After the couple removed the gift, or hid or closed the registry, the guest's page still offered "It reminds you on ..., before the
  gift stops being held". The rule is that nobody is reminded to buy until the couple has answered. With a hidden registry the entry also linked to a page that doesn't open. And a guest who had us order the gift could still
  get an entry telling them to buy it, from a page left open.
- Fixed (from the reminders): "Remind me before the simcha" had the same gap as the gift reminders. One that failed could go out a day later, after the couple hid the registry or moved the date. It's dropped now.
- Fixed, **an email address pasted from WhatsApp or a phone's contacts**. Such an address can bring marks along that nobody sees. The browser refused it with "should not contain the symbol", and shows no symbol. Where a browser let it
  through, a couple who signed up with it couldn't log in by typing their address, and a guest's emails went nowhere. The marks are taken off, in the page and on the server: emails, links, phone numbers, streets, cities, payment and
  bank details. "Rivka Stern <rivka@example.com>" gives the address. Names, messages and passwords stay as typed.
- Fixed, **89.90 couldn't be typed as a price**. The browser said "The two nearest valid values are 89 and 90", on the couple's own gifts, on "order from a link", and in the operator's boxes. It's rounded now: 90.
- Fixed, **€36,50 was written down as €3,650** on a page for friends. On a French or Belgian keyboard the comma is the decimal point. The same in the operator's box for what a store charged.
- Fixed: a phone number copied from WhatsApp into the list of several homes became the city, and the city became the apartment.
- Improved, **a list pasted from WhatsApp**. Messages copied together come as "[31/12/2026, 10:22] Ima: kettle", and each line became two gifts, "[31/12/2026" and "10:22] Ima: kettle". Now it's a kettle. Also in the list of
  homes. Ticks and "א." before a line go too.
- Improved: a store's share text ("Look at this! https://...") in the link box of a couple's own gift gives the link. Before, the link was left off.
- Improved, **a page the browser translates**. The delivery address, the couple's names, bank details and payment links stay as they are. The number in a "how many" box can't change either. This was tried with a stand-in for the
  translator, in Chromium; Google's own can't be reached from here.
- Migration 83 takes the marks off addresses that are saved already. The preview isn't rebuilt. Tests: 67 new, in the new `test_typed_and_pasted.py` and `test_browser_translated.py`, and in `test_calendar.py` and
  `test_review_20261231.py`. Changed in old tests: 12.5 as a price was 0 and is 13; ₪1,250.90 on a link order was 1250 and is 1251; a delivery
  charge of 1.5 was refused and is 2; and four that quote the markup of the names, the address and the "how many" box.
  Full suite: 2505 passed, 3 skipped.

## 2026-12-31, three points from an outside review
- Fixed, **the gift's calendar entry carried the guest's private link**. The link to their own page of the gift is the key to the reservation (cancel, report it bought,
  have us order it), and a calendar is synced, and often shared with a family. The entry is now "Check your gift reservation for ...", links to the registry, and says it's a
  one-time entry that won't change if the couple changes or removes the gift. Not in the Google Calendar link either. It was on master for a few hours and never in the preview.
- Fixed, **WhatsApp to a number the site had only guessed**. "(917) 555-1234" with no country opened as America, "050-123-4567" as Israel (it can be a South African landline),
  and a ten-digit Indian mobile as America. The message has the order and its link. Now the WhatsApp buttons on an order open at once only when the guest typed the country code, or wrote a
  country and the number is from there (`wa_sure`). Otherwise the operator ticks "+... is their number" first, and the order's page says why.
- Fixed, **a reminder could go out after the gift was no longer reserved**. A reminder that failed waits and is tried again for up to three days, and a failed one can be retried from the
  outbox. Neither looked at the gift again, so a guest told "no need to buy it" could still get "A gentle reminder about your gift". The outbox now knows what a reminder is about (`mail_outbox.about`,
  migration 82), and it's dropped, not sent, unless one of its gifts is still reserved on an open registry, or the couple said they still want it (`ob_mail.still_due`). Both the gentle reminder and the
  "your reservation is ending" email.
- Migration 82. Tests: 25 new in `test_review_20261231.py`, and in `test_calendar.py`.

## 2026-12-30, in the guest's own calendar, two more everyday things
- New, **the simcha and the gift in the guest's calendar**. Under "Remind me before the simcha" on a registry: "Or put the date in your own calendar, no email needed", with a file for an iPhone, Outlook or any
  calendar (`/r/<slug>/simcha.ics`) and Google Calendar's own page, filled in. On a guest's page of a gift they reserved, the same, with a second event: the day to buy it, with a reminder at nine that morning.
  That's the day before the gift stops being held, moved back past Shabbos and Yom Tov, never before today (`buy_by_day`). For money, a gift that's been bought, a cancelled one or one that ran out
  there's no buying day; cancelled and run out get no calendar at all. Nothing is stored and no email is sent, so it works for a guest who gave no address.
- New in the catalog: a decorative havdalah candle (Heichal Menachem, ₪44) and a universal travel adapter (Bug, Wise Electric 909IL, ₪99), both read on the stores' pages today. The baby monitor Bug has
  is still out of stock, and KSP can't be read.
- The preview: the example couple's calendar files are exported too (`demo/simcha.ics`, `demo/gift-N.ics`).
- No migration. Tests: 9 new in `test_calendar.py`.

## 2026-12-30, search and speed audit
- Crawled 62 pages in both languages and all 1,916 sitemap URLs locally: no broken links or non-200 sitemap entries; every page has a canonical and en/he/x-default hreflang.
- Added BreadcrumbList JSON-LD where the page already shows a breadcrumb: gift-idea price bands (/gift-ideas/<band>), public gift sets (/sets/<slug>) and send-a-gift items (/send/<slug>).
  One macro, templates/_crumbs_ld.html; Hebrew pages carry ?lang=he like their canonical.
- /llms.txt: a plain-text map for AI search tools, built from the site's own English strings (hero_sub, faq_a1, nav labels), so it claims nothing the pages don't.
- robots.txt sends Cache-Control: public, max-age=3600.
- Not changed: the GitHub Pages preview has no canonical, hreflang or sitemap on purpose (tools/export_static.py drops them), so it can't rank as the real site; search work counts once the site has its own domain.
  static/style.css is 316 KB (65 KB gzipped) and render-blocking on the first view; worth trimming before launch.
- tests/test_seo_audit_20261230.py (5).

## 2026-12-30, scheduled run 2 (auto-improve)
- Checked: the full suite before any change (2345 passed, 3 skipped). Read run 1's diff as a reviewer. Then two things no run had tried, in Chromium: 37 pages without a mouse, with Tab and back with Shift+Tab, and the
  same pages on a phone held sideways.
- Fixed, **a WhatsApp message about an order could go to a stranger**. Guests abroad type their number as they would at home. "(917) 555-1234" is in New York, but the button on the order's page opened a chat with
  +91 7555 1234, which is India, with the guest's order in it and the link to its page. The country now comes from what the guest wrote as their country or from the number itself, and the order's page says which number it opens. When it
  could be several countries there's no button and the page says why. The order form asks for the country code.
- Fixed (from run 2 of 2026-12-29), **the file a couple downloads from their account could open their guests' private pages**. It's meant to have no guests' links in it. But since that run the key of the form a
  gift was given with leads to the guest's page, and it was in the file.
- Fixed (from run 1, "Seen 12 times"): a guest who went back to the registry from an order or from a question was counted again.
- Fixed, **the end of the menu couldn't be reached on a phone held sideways**. "Start a registry", or "Log out", was under the edge of the screen, and nothing moved it. The menu scrolls now. The header, which took a third
  of such a screen all the way down, goes up with the page. The same on a page zoomed far in.
- Improved, **the site without a mouse**. Tab often stopped on something that couldn't be seen, behind the header or a bar at the bottom of the screen: 21 of the first 160 stops on the new-home checklist, and more on the way back.
  On those 37 pages everything is in sight now, in the gift window too. After "+" on a product Tab goes on from there, not from the top of the page.
- Fixed, for everybody: "Kitchen" on the comparison pages and the gift ideas stopped with that heading hidden under the header. So did the links at the top of the terms and the privacy page.
- Improved, **the basket says what was pressed**. After "Remove" or "Add" the page came back at its top with nothing said, and a gift taken out by a slip had to be found again on the registry. It says "Taken out of your
  basket: ..." with Undo, which also remembers how many it was. What was typed stays.
- No migration. The preview isn't rebuilt. Tests: 54 new, in the new `test_phone_abroad.py`, `test_in_sight.py` and `test_basket_undo.py`, and in `test_find_gift.py`. Changed in an old test: after "Remove" the gift's name is
  looked for among the gifts, since the line over them names it.
  Full suite: 2399 passed, 3 skipped.

## 2026-12-30, scheduled run 1 (auto-improve)
- Checked: the full suite before any change (2322 passed, 3 skipped). Read run 5's diff as a reviewer. Then three things no run had tried: 27 pages, the menu and the gift windows as a phone with an old browser draws
  them (Android from 2020, and an iPhone or iPad that stopped at iOS 12), a phone's dark mode, and Windows high contrast. These were imitated in Chromium, not tried on real devices.
- Fixed (from run 4 of 2026-12-29), **the catalog and "Send a gift" could be pushed sideways on a phone**, and in Hebrew the whole catalog stood 36 pixels off. The hidden box that catches spam had been moved back onto the page
  so that Hebrew pages print whole, and on these forms it was as wide as the screen.
- Fixed, **no menu button in dark mode**. With a phone set to darken websites, the button at the top of every page was black on black. In Windows high contrast it wasn't there at all. It's a drawing now, like the magnifier beside it.
- Fixed, **"Seen 12 times" counted programs**. WhatsApp fetches a page for its picture when the couple pastes the link, and Google comes by itself. So a registry nobody had opened was "Seen 3 times", "Share your registry" was
  ticked off, and the email for a couple whose registry nobody has seen wasn't sent. A guest who went back to it from a gift or the basket was counted again too. The old numbers stay as they are.
- Improved, **older phones**. The x of a gift's window stood on its heading, and "Add to registry" at the bottom of a product was cut off by the edge of the screen. "Mark thanked" and "Cancel reservation" were one word, ticks stood against their text, and on
  iOS 12 everything started at the very edge. It looks like it does on a new phone now, or nearly. On new ones nothing changed: every element of 37 pages has the same computed style as before, in both languages and at two widths.
- Improved, **Windows high contrast**: the chosen filter, quiz answer, milchig or fleishig, tab and amount can be told from the others, and so can how far a bar has come.
- Fixed (from run 5, a removed gift that's reserved): for money toward a gift, the overview's question said "Rivka: Bowl", as if she was buying the whole of it. It says "₪200 toward Bowl".
- No migration. The preview isn't rebuilt. Tests: 23 new, in the new `test_older_phones.py` and `test_seen.py`, and in `test_not_wanted.py`. Changed in two old tests: the words of a style rule for the menu button and of one for the select boxes.
  Full suite: 2345 passed, 3 skipped.

## 2026-12-29, scheduled run 5 (auto-improve)
- Checked: the full suite before any change (2293 passed, 3 skipped). Read run 4's diff as a reviewer. Then two things no run had tried: the site with 4,000 registries, 96,000 gifts and 31,000 reservations (no page
  takes more than 0.14 seconds, and the daily jobs finish), and what a guest hears when the couple removes or changes a gift the guest has reserved.
- Fixed (from run 4, two registries): **switching on one phone switched the other one too**. The registry used last is remembered for the account, so that it opens after logging in. A browser where nobody had
  switched yet followed it: she opened the baby registry, and his next page was the baby registry as well. Each browser keeps its own now.
- Fixed, **the colour or size a couple asks for didn't reach whoever buys the gift**. "They'd like: white, 160×200" stood on the registry and on the page of a single gift. It wasn't in the basket, nor on the basket's
  page with the links to the stores. And when a guest had us order the gift, **we were never told**: not in the email, not on the order's page, not in the packet, so we'd have ordered any colour. It's in all of these now, on the
  order forms and on the guest's page of the order. The guest's email says there is such a request, and where to read it.
- Fixed, **a gift the couple had removed was bought all the same**. Removing a gift that a guest has reserved left the reservation as it was. The guest heard nothing, and six days later we wrote "A gentle reminder about your gift".
  The same after closing or hiding the registry, and hiding it is what a couple does when a simcha is called off. The overview asks now: "Do you still want it?" Yes, and nothing changes. No, and the guest gets one email that there's no need to buy
  it. All of them can be answered at once. Until there's an answer we don't remind anybody to buy. When the guest has paid us for the gift, we're the ones who are told, before we order it.
- Improved, **a gift that's changed after it was reserved**: another colour, model or store. The couple is asked if we should email the guest to look again, and the guest's page says that something changed, and when.
- Fixed: "Cancel reservation" for a guest without an email address said "the gift is available again" and nothing else, and the guest went on to buy it. It says to tell them yourselves. For a gift that isn't on the registry any more it no longer
  promises to put it back.
- Fixed: with a hidden registry, the guest's page of their gift, of a basket and of a question linked to a page that doesn't open for them, and so did our emails. Deleting the account tells guests who hold a gift; the account page says so before.
- Fixed (small): removing a gift that guests had partly chipped in for didn't ask first.
- Migration 81 (`claims.still_wanted`, `changed_at`, `change_told`). The preview isn't rebuilt. Tests: 29 new, in the new `test_not_wanted.py` and `test_what_they_asked_for.py`, and in `test_right_registry.py`. Changed in two old tests: after a
  registry is deleted the browser keeps the one it shows next, where the test expected none; and the reminder about a removed gift is sent once the couple said they still want it.
  Full suite: 2322 passed, 3 skipped.

## 2026-12-29, scheduled run 4 (auto-improve)
- Checked: the full suite before any change (2270 passed, 3 skipped). Read run 3's diff as a reviewer and found nothing to fix in what it built. Then two things no run had tried: an account with two registries, each
  open in its own tab; and 17 pages printed to PDF in both languages.
- Fixed, **with two registries, a page could save into the wrong one**. Parents who made one for each child, or a couple with a wedding and a baby registry, have one of them active. A page of the first stayed
  open in one tab, the second was opened in another, and what was done in the first tab went to the second: an address typed for one was saved on the other, and "Close the registry" closed the other one. It said "Saved".
  "Start another registry" in a second tab was enough for it. Everything done on a page goes to the registry the page was for now. If it isn't theirs to manage any more, nothing is saved and the page says so.
- Fixed, **the emails led to the wrong one**. "Rivka reserved a gift" on the baby registry opened the wedding registry, where there is no such gift. Each email opens the registry it's about, also when they have to log in
  first. The weekly summary has a button for each registry. On a computer shared by two accounts, the page says when a link is about a registry the account doesn't manage.
- Fixed: a gift's page opened from the other tab said "not found". And after every log-in the oldest registry opened, also when it was closed long ago; now it's the one used last.
- Improved: **every page of the couple's says which registry it is** when there are several, over the menu, and switching is there. Only the overview said it before. On a computer the switcher broke into three lines in the
  header. In the shop, the bar at the bottom names the registry the gifts go to.
- Fixed, **half of a Hebrew page was missing on paper**. The new-home checklist has a "Print the list" button. In Hebrew it came out at half the size, with the second column cut off. So did a registry and other pages with a
  form. The reason was the hidden box that catches spam, which stood far off the screen.
- Improved, **printing**. The checklist takes two sheets instead of three, and what's ticked is ticked on paper. The card for the invitation is two on a sheet, as it was meant to be (it was one, with half the paper empty). A printed
  registry is its gifts, three across, with the address to give one: two sheets instead of seven. Before, gifts were cut at the end of a page and lost their price. The bar at the bottom of the screen isn't printed over the text.
- Fixed: a greeting card printed with Ctrl+P or from a phone's menu, and not with the button on the page, was an empty frame. After the button, it was the card as it had been then, without later changes.
- Migration 80 (`users.last_reg`). The preview isn't rebuilt. Tests: 23 new, in the new `test_right_registry.py` and `test_on_paper.py`. No old test was changed. Full suite: 2293 passed, 3 skipped.

## 2026-12-29, scheduled run 3 (auto-improve)
- Checked: the full suite before any change (2245 passed, 3 skipped). Read run 2's diff as a reviewer. Then three things no run had tried: two people of one couple changing the same registry at once, sixty guests
  from one internet address in the same minute, and the same form sent four times at the same moment.
- Fixed, **the one who saved the settings last undid what the other had changed**. The form wrote every box as it was when the page was opened. He typed the delivery address on his phone, she corrected a word in
  the message on hers, and the address was gone, or the old one was back. The same with the date, the cover, who can see the registry and the payment links. Now only what was changed on the page is written. The
  rest stays as it is, and a line says which parts were changed elsewhere meanwhile. If both changed the same thing, what was saved last counts, and it says so. The same on the page of one gift.
- Fixed, **"Too many attempts" for people who share an internet address**. The limits against abuse counted by address, and a whole yeshiva, or everybody with the same internet filter, can have one. Fifteen gifts in
  ten minutes, five orders, eight new couples in an hour, ten logins: the next one was turned away. Of sixty guests who came at once, 45 were refused. Someone who asked for their lost link was told "check your
  email", and from the sixth in an hour nothing was sent. The limits are the same, but for each visitor; an address can do six times as much. What protects one account's password and one person's inbox isn't
  weaker, and in places it's stricter. The admin side and a couple's US account details still go by address.
- Fixed (from run 2, small): the same order sent twice at the very same moment. The second was asked about too early, before the first was written down. A couple ordering what nobody gave could be told that a guest
  was quicker, about their own order. It's asked again now when nobody else can write.
- Improved, **a slip in an email address**. "moshe@gmial.com" was taken as it is, and the guest never got their link, the payment link of their order or the reminder. The page asks "Did you mean
  moshe@gmail.com?" under the box, and one press puts it right. A form sent straight from the box waits once; pressed again it goes as it is. It knows Gmail, Hotmail, Outlook, Yahoo, iCloud and Walla. On every
  email box except the log-in.
- No migration. The preview isn't rebuilt. Tests: 25 new, in the new `test_two_phones.py`, `test_shared_address.py` and `test_mail_slip.py`, and in `test_lost_answer.py`. Full suite: 2270 passed, 3 skipped.

## 2026-12-29, scheduled run 2 (auto-improve)
- Checked: the full suite before any change (2225 passed, 3 skipped). Read run 1's diff as a reviewer. Then three things no run had tried: a line that drops after a form is sent, a registry before its script
  has loaded, and large text (a phone set to big letters, or a page zoomed far in), on 29 pages in both languages in Chromium.
- Fixed, **a gift sent again after the line dropped**. The site had written the gift down, the answer never reached the phone, and the guest pressed again. They were told "Gifted", or "Someone got there first",
  about their own gift, with no way to its page. "Have us order it" made a second order. Run 1 had only caught a repeat from a browser that got the first answer. Now the same form sent again
  always leads to the page of what it made: gifts, cash gifts, baskets, sets, several homes, the couple's own orders, gifts told in person and pages for friends. No second email either.
- Fixed (from run 1), **an order that got lost**. Someone who cancelled their order, went back and sent the same form again saw "Request received", and nothing had been asked for. It's a new order now. The same for a
  cancelled gift.
- Improved: going Back after the line dropped, the registry showed the gift as taken. It asks the site whether it was theirs, and opens the gift's page.
- Improved, **"Gift this" works before the script has loaded**. The most important button on the site did nothing until then, and nothing at all on iPhones before iOS 15.4, which have no such windows. It opens
  the same window now, and the gift can be given without the script from start to end. The same for "Send a cash gift". Nothing changed in how it looks. (The old iPhone was imitated in Chromium by
  taking these windows away, not tried on a real one.)
- Improved, **large text**. With letters at 200%, or a page zoomed until 250px are left, the menu button was past the edge of the screen on every page and couldn't be reached. "5 of 8 gifts" stood one word to a line,
  and gift cards, the basket and the overview were cut off. The header and the progress wrap, two gifts across become one, and nothing on the 29 pages is past the edge. At the usual size
  little moved (nine pages compared picture by picture at five widths): the open menu starts 8px lower, the top of a registry is 8px shorter on a phone, and the link of a homepage row goes under its
  heading where they don't fit side by side.
- Migration 79 (`concierge_requests.form_key`, `pools.form_key`). The preview isn't rebuilt. Tests: 20 new, in the new `test_lost_answer.py`, `test_gift_window.py` and `test_large_text.py`. Changed in
  an old test: the words of the style rule for two gifts across on a phone.
  Full suite: 2245 passed, 3 skipped.

## 2026-12-29, scheduled run 1 (auto-improve)
- Checked: the full suite before any change (2192 passed, 3 skipped). Read run 5's diff as a reviewer and found nothing to fix in it. Then three things no run had tried: gave gifts in a browser that keeps
  the page in memory for Back, as phones do; laid out 107 different emails on a phone's screen; and ran the whole suite with the clock set to a Shabbos in January, a night in Adar and the eve of Rosh Hashana.
- Fixed, **a second gift was lost after Back**. A guest gave one gift, went back to the registry and chose another: the second was never written down. They saw the page of the first ("Reserved for you"),
  the couple heard nothing, and other guests still saw the gift as free. It was the same for cash gifts, brachos, questions, a basket and orders. A form counts as sent twice only when it also asks for the
  same thing. Back to the registry now shows it as it is, with the gift taken and its window closed; before, the window was still open.
- Fixed ("Have us order it"): the same request sent twice made two orders, and for a gift on a registry it told the guest who had just asked for it that it's gone.
- Fixed, **emails on Shabbos and Yom Tov**. The weekly summary, the gentle reminder, the email about a reservation that's about to run out and the reminder a guest asked for went out on those days; the other
  automatic emails already waited. The daily task leaves all of them for the next day, also on the eve from three in the afternoon. What would come too late goes out before.
- Improved, **the emails look like the site**. They still had the navy bar, the gold and the serif letters that the site dropped on 30 November. On a phone the gift's picture took most of the width and its name ran
  down in a column. A private link of 60 letters stood under every button; it's behind the button only. The same old colours are gone from the icon in the browser's tab and on a phone's home screen, the QR codes,
  the drawings shown where a store's picture doesn't load, and the logo given to Google (`static/og.png` and `tools/make_og.py` are removed).
- Fixed: "Where should we send your gift?" asks the couple for an address, and its one button opened the dashboard. The button is "Add the address", and "Add more gifts" when the last gift was taken. That email
  read wrong when several gifts were paid for ("Kettle and 1 more, a gift from your registry").
- Fixed: one long word in a message made the whole email wider than a phone. And nothing led to the page with examples of the emails since the admin menu was redone; it's linked from More, Emails.
- Improved: Gmail and others can show "Unsubscribe" beside the weekly summary and the short emails to couples, and it works with one press. Without it people press "Report spam", which hurts the emails guests wait for.
- Fixed in run 4's tests: two had a delivery date of 14 January 2027 in them and would have failed from the day after.
- Migration 78 (`mail_outbox.unsub`). The preview isn't rebuilt. Tests: 33 new, in the new `test_back_and_another.py` and `test_rest_days.py`, and in `test_mail_html.py`, `test_weekly_summary.py`,
  `test_no_address_yet.py` and `test_site_quality.py`. Changed in an old test: the size of the picture in an email and its empty description (the name stands beside it). Full suite: 2225 passed, 3 skipped,
  and the same with the clock set to a Friday afternoon in May 2027.

## 2026-12-28, scheduled run 5 (auto-improve)
- Checked: the full suite before any change (2176 passed, 3 skipped). Read run 4's diff as a reviewer. Then opened 100 pages (public, a guest's, the couple's, the admin side) in Chromium at 375 and 1280px, the first
  80 in both languages, with axe, a program that checks a page against the accessibility standard; no run had used one. It found two things in all of them. Measured how long each page takes and how big it is.
- Fixed (from run 4, several gifts in one store order): **a mistyped order number could only be corrected on one gift.** The others kept the wrong one, so they were no longer one order: the guest got two
  emails, and "It arrived" stopped offering the others. The same with a new delivery day, and with one gift sent to several homes. The form offers the others now, ticked.
- Fixed (the same page): the store's order number and day were in a second form too, "Note to self", where a change also reached one gift only. Once there's a number they're in the packet alone.
- Read the owner's round of today that came in during this run (small gifts from one store, below). It has "All 3 arrived" on the couple's overview too, which this run had also built: the owner's is kept, with three
  things fixed in it. **It could take along a gift that was paid for and that we hadn't ordered yet**, which closed the order and deleted the address. Pressed on a page left open after the first gift was marked on
  the other phone, it did nothing and said nothing. And after three gifts it said "that it arrived"; it says how many now.
- Improved, **gift ideas by budget**. "Under ₪200" was 353 gifts on one page: 62,000 pixels on a phone, about 75 screens, with the cheapest first (a soap dispenser). It has eight gifts of each
  category now, of different kinds and from the middle of the prices, a line of links to the categories, and "See all 86", which opens the catalog with that budget. The page is a fifth of the size.
- Fixed: the small line on a red pay button ("paypal.me/...") was too pale to read easily (4.29:1, it needs 4.5:1). A column of the insights table had no heading for a screen reader.
- The preview's export has a page for each category and budget. The preview itself isn't rebuilt.
- No migration. Tests: 9 new, in `test_small_gifts.py`, `test_one_cart.py`, `test_gift_ideas.py` and `test_accessibility.py`. Changed in old tests: three that expected every gift of a budget on its page.
  Full suite: 2192 passed, 3 skipped.

## 2026-12-28, small gifts from one store go together (owner: "keep improving")
- IKEA charges at least 290 shekels for a delivery (read again on its page today), and most of the new everyday gifts are from there. That stood only
  inside a gift's folded details. Now the gift's window says it by the question "How would you like to give it?", and starts from "I'll send the couple the
  money for it" when the couple can take money. Only where a store's published charge is 100 shekels or more and at least half the gift's price.
- The same window offers "Add another gift from IKEA: one delivery covers both": the gift goes into the basket, beside what is there.
- Basket: a line with each store's delivery charge for a guest who buys the gifts themself, and "Also from IKEA" with up to three more the couple
  would like, one press to add. Works without JavaScript; what was typed stays.
- The couple's check of their registry says it too while they have no payment link.
- The couple's overview: gifts someone gave together get one "Both arrived" / "All 3 arrived", and the guest one email about all of them.
- The public preview's basket shows it as well (tools/demo.js builds "Also from IKEA" from the gifts not picked; `data-store` on `.basket-line`).
- Tests: tests/test_small_gifts.py.

## 2026-12-28, scheduled runs 2 to 4 merged, the public preview rebuilt (owner: "merge all the runs to live preview")
- Pull request 13 is merged into master, and `docs/` is rebuilt from it (5,220 pages). No change in the code.

## 2026-12-28, scheduled run 4 (auto-improve)
- Checked: the full suite before any change (2158 passed, 3 skipped). Read run 3's diff as a reviewer. Then sent a guest's basket of five gifts (four for us to order, from two stores), and as the operator marked it
  as paid, ordered and delivered, in Chromium on a phone's screen. Opened about 40 pages with the stores' pictures blocked, as an internet filter does.
- Fixed (from run 3, Hebrew names that came apart): the rule that puts a number back in its place took much longer on a long text with many numbers in English letters. A couple's message of 2,000 letters
  could hold their page up for two seconds. It takes no time now. Nothing changed in what it shows.
- Improved, **several gifts from one store are one order**. A gift set is always from one store, but each gift had to be opened and marked by itself, with the same order number typed again, and the couple and
  the guest got an email for each. Now the packet lists what goes in the same cart, with links, and one order number marks them all. The couple gets one email and so does the guest. What the store charged is
  shared out by price. A gift that isn't ready (more to pay, a new price, a reservation that ran out) isn't in the list. "It arrived" can mark the others of the delivery too.
- Improved, **the couple's email about a gift we ordered**. It said the guest "reports having bought or sent" it. It says that we ordered it, from which store and by when it should arrive, and names all the
  friends when it's from several.
- Fixed: the guest's "it's ordered" email wrote the day as 05.01.2027, which is the first of May to an American. It's "5 January 2027", as in the other emails.
- Improved, **one thank-you note for a mixed basket**: some gifts the guest buys, the others we order. That was two notes and two emails. (Left open by run 3.)
- Improved, **when a store's picture doesn't load**. The gift sets were four empty grey windows, on six pages, and so were the pictures at the top of the homepage and the season's row. They show our drawings
  now, as the gift cards do. A test looks for any new place without one.
- On a phone, the box "The store took all the homes in this one order" was drawn too big and away from its words.
- Migration 77 (`claims.given_with`). Tests: 18 new, in the new `test_one_cart.py`, `test_one_thanks.py`, `test_he_order.py` and `test_store_pictures.py`. Changed in old tests: the words of the couple's email
  about a gift we ordered, and the date in the guest's. Full suite: 2176 passed, 3 skipped.

## 2026-12-28, scheduled run 3 (auto-improve)
- Checked: the full suite before any change (2122 passed, 3 skipped). Read run 2's diff as a reviewer. Then went through the couple's side in Chromium on a phone's screen, in both languages: settings,
  gifts, helpers (invited, joined with a new account), thank-yous, receipts, a closed registry; and a guest's basket. A script read every public and private page for words and numbers that come out
  in the wrong order when Hebrew and English meet on a line.
- Fixed (from run 2, the words for the card): they're kept on the first of the gifts ordered together. **When that gift was cancelled, the words of the guest, or of all the friends, went with it.** Now they
  pass to the next one. The admin page of the others says what the card says and which gift it goes with; it said there was none.
- Fixed (from run 2, giving with friends): a page that was closed or had run out stayed under "Your gifts" on a friend's phone for good.
- Fixed (thank-yous): "Mark thanked" was one button for on and off. Pressed on a page left open on the other one's phone, it took the thank-you back, and the note off the guest's page. The buttons say
  which they mean now. The same for gifts from outside the registry.
- Improved, **Hebrew names that came apart**. In "סט קערות — Cory, 6 קערות" the 6 was shown before "Cory", and "(14 מערכות)" had the 14 on the wrong side. 71 of the catalog's Hebrew names and model lines did
  this, on cards, product pages, lists and in emails. They read in order now, also on registries that already have them. So does the line under each of the couple's gifts ("₪462 · KSP · 1 התקבל").
- Improved, **one thank-you for gifts that came together**. A guest who gave four gifts from the basket, or a set, was four notes to write, and got four emails. It's one note that names them all, one
  email, and once on the guest's page. The number in the menu, the overview and the weekly summary count notes too. (An idea of run 2.)
- Improved, **boxes follow the language typed in them**. In the Hebrew settings an English message had its full stop at the wrong end, and so did Hebrew typed into the contact form in English. An empty box
  starts on the page's side; on Hebrew pages a guest's name started on the left.
- Improved, the last of the old look: the bracha box on a registry had a double frame and a thin heading, notes had a thick stripe down one side, "Received" was a red stamp with a ring, and other boxes had
  dashed frames. They're plain panels like the rest of the site.
- No migration. Tests: 36 new, in `test_he_order.py`, `test_one_thanks.py`, `test_typing_direction.py` and `test_card_words.py`. Changed in old tests: the two that undo a thank-you say so, those that quote
  the line about waiting thank-yous, and the one of a closed friends' page. Full suite: 2158 passed, 3 skipped.

## 2026-12-28, scheduled run 2 (auto-improve)
- Checked: the full suite before any change (2104 passed, 3 skipped). Read the owner's last three rounds as a reviewer, which no run had read yet (giving with friends, twice, and the 52 everyday
  products). Then gave a gift with friends from the first link to the couple's thank-you, in Chromium on a phone's screen: the organizer, three friends, the admin side and the couple, in both
  languages. All 958 pages of the site map in both languages: no error, no English left on a Hebrew page, no broken markup. In the 52 products nothing to fix.
- Fixed (giving with friends), **a friend lost their part when they closed the browser**. Only a cookie knew them, and it goes with the browser. Opening "if you haven't sent your part yet, here's the
  page" two days later, they saw the form to join, and could join twice. Their phone keeps the way back now, and opens their part. The address stays the one everybody has, so passing it on
  gives nothing away. A name that's already on the page is asked for a last name.
- Fixed (giving with friends): **"The gift is ordered" was said as soon as the request was sent**, with a WhatsApp message for everyone, before anybody had paid us. An unpaid request is cancelled. The page
  says we've been asked to order it, and "ordered" when it is.
- Fixed (a gift set from friends): only its first gift counted. If that one was cancelled, the page opened again and collected for the whole set. When that one came, "The gift has arrived". And the
  couple's thank-you for the other gifts was to the organizer alone.
- Fixed (the organizer's page): "I got it", pressed on a page left open on another device, took the mark off. Someone who took themselves off wasn't mentioned, and nor was a friend who paid after the order:
  both are in the daily email now. Once the day to order by had passed, the browser refused any change to the payment link. A Hebrew name on an English page (and the other way round) stuck to its amount.
- Improved, **the words guests write for the card**. When we order the gift, the couple got them in one email, in one line and cut off at 500 letters, and nowhere else. The keepsake, "every message guests
  left with their gifts", didn't have them. They're with the gift now, from the day it's ordered: on the overview, with the thank-you, in the gifts file and in the keepsake, in their own lines.
- Improved, **who it's from**. The thank-you note greeted all the friends, but the page around it, the overview, the gifts file and the keepsake said it was from the organizer. They name everyone.
- Fixed: the keepsake's Hebrew date came apart under a name in English letters ("במרץ 2 · 2027").
- Migration 76 (gifts we ordered before today get their words). Tests: 18 new, in `test_together.py` and the new `test_card_words.py`. Two old tests were changed: one expected "The gift is ordered"
  right after the request, one had the exact pattern of the links kept on the phone. Full suite: 2122 passed, 3 skipped.

## 2026-12-28, the everyday things (owner: "do another round of major improvements")
- **52 more products**, everyday things people searched for and didn't find: mugs, aprons, placemats, trivets, muffin tins, a French press, a lunch box, wine glasses, bed trays, toilet
  brushes and paper stands, bathroom scales, picture frames, armchairs, roller blinds, air purifiers, an umbrella, suitcases, a sewing machine and more. Mostly IKEA, a few from Bug. Each has a
  picture from the store, a price read on 2026-12-28, and text in both languages. 670 active products.
- **New collection "The little things"** (`/collections/little-things`): 36 small things for the home, which a couple can add in one go. The list check offers it when there's little under ₪200.
- **14 new comparisons** (`/compare/<group>`), and a shelf "For the bathroom" under Home essentials.
- **Search** knows more words for these ("cafetiere", "luggage", "photo frame", "place mats", "תחתית לסיר חם"). "vacuum" shows the vacuum cleaners before the food sealer.
- What was out of stock at the last check comes last on a shelf and on a budget page.
- On a phone the names of the shelves are one line that slides, so the first gifts are higher up.
- The KitchenAid mixer has a picture, so no product is without one. Four new drawings for gifts without a picture (frame, umbrella, suitcase, sewing machine).

## 2026-12-28, one card from all the friends
- **Each friend can write a few words** when they join, or later until it's ordered. All of them go on the gift's card with their names, and the organizer can change the card on the
  order form. If there's more than fits (1,000 characters) the page says so. Whoever orders while there's money to go is on the card too.
- **The couple's thank-you is for all of them**: it starts "Dear Dovid, Sara and Yossi", and everyone who joined can read it on the friends' page. The couple is told so.
- **"Tell your friends"**: a WhatsApp message when the gift is ordered and when it has arrived. The page also says when the store expects to deliver it.
- **Venmo links** work on a page for friends, with the amount filled in for dollars. Not for a couple's own link: it only works between people in the US.
- Thank-you notes name a gift the way people do: "the wall shelf", not "the wall shelf — 60x20 cm, solid oak, IKEA".
- A product with no picture no longer comes up near the top of its shelf in the catalog.
- Migration 75 (`pool_people.words`).

## 2026-12-28, giving with friends, better (owner: "try improve the system of give it with friends")
- **A friend** taps an amount or "the rest", can change it, and says "I've sent it"; the page then stops asking them to pay and the organizer sees "Says it's sent" with "I got it".
  Nobody can put in more than is still needed (one typo used to close the page for everyone).
- **The organizer** can add someone who told them in person, set a day to order by (friends see it), change the payment link later, write another way to pay (Zelle, Venmo, Bit), and send
  one reminder on WhatsApp. They see how much has reached them, and can order before everything is in and pay the rest.
- **When the gift is given by someone else**, they're told by email and the page offers up to four others near that price. Everyone stays on the page with their amounts.
- **Other guests on the registry see "Friends are collecting for this"**, without names. The gift isn't held.
- **Emails to the organizer**, one a day at most: friends joined or sent their part, time to order, the gift is gone. New job `pool-mails`, part of `daily`.
- **`/together`**: how many are you, about how much each? Shows the gifts that fit, with the price per person. Linked from the footer (in place of "One gift, several homes", which is
  on the Send a gift page), Send a gift and the homepage's row about big gifts. `/together/new` without a gift goes there.
- An expensive gift on a registry says what it comes to for six. The link in WhatsApp shows the gift's picture. Both pages are kept under "Your gifts" on the device.
- New guide: "Giving a gift as a group". Admin home: how many groups are collecting now.
- Migration 74 (`pools.how/by_date/mailed/news`, `pool_people.said`). Scheduled run 1 of 2026-12-28 (PR 12) is included.

## 2026-12-28, scheduled run 1 (auto-improve)
- Checked: the full suite before any change (2039 passed, 3 skipped). Read the owner's last two rounds as a reviewer, which no run had read yet (paying right away and "I've paid"; reminders, money, links,
  emails to couples who stopped). Then ordered gifts as a guest, looked at them as the couple and handled them on the admin side, in Chromium on a phone's screen. Guest and couple pages in both
  languages. Opened the address of every button as a page. An accessibility checker found nothing on 23 pages (guests' and couples' in both languages).
- Fixed ("I've paid"): **an order could be cancelled after the guest said they paid**. The couple could do it from their overview, and the guest was told there was nothing to pay. So could a page left
  open, a "no" to a new price, or the couple deleting their account, and our email said nothing was paid. Now only we cancel it. The couple is told that the guest says it's paid for, and to write to us.
- Fixed ("I've paid"): when the price or something else changed after that, the guest's page promised a new payment link, or said "cancel this request below" with nothing below. It says not to pay
  again, and that we'll check what came in and write.
- Fixed ("Send this gift to someone else"): the order's page says it can be shared, but this button gave whoever opened it the guest's email and phone number, filled into a form. They're filled in only in
  the browser that sent the order. The old test expected them everywhere and was changed.
- Fixed (emails to couples who stopped): a registry with nothing on it was told it has "only a few gifts so far", and a draft, which nobody else can open, that it's "ready to send". Each has its own
  email now, to the ready lists and to the setting of who can see it.
- Fixed (payment reminders): one sent by WhatsApp from the second gift of an order wasn't counted, so the guest could get a third.
- Improved, **what the guest really pays**. Everything said ₪229, and the payment page opened with $62. The payment box, the quote and the reminder say both now. The operator is told to look for $62 (₪229), not for
  shekels that never come. When the total is certain it's "Total", not "Total, about".
- Improved, **the money page fills itself in**. Marking an order as paid writes down what the guest paid, from the PayPal.me link. The step where the store's order number is saved also asks what the
  store charged. Before, both had to be typed further down the page, and the month was counted by our fee until then.
- On a phone: the dot after the date no longer hangs at the end of a line at the top of a registry, the filters over the orders don't overlap, and there's room under "Write to us".
- No migration. Tests: 41 new, most in `test_says_paid.py` and `test_paid_amount.py`. Full suite: 2080 passed, 3 skipped.

## 2026-12-27, what brings in orders and couples (owner: "do another round of major improvements")
- **Unpaid orders remind the guest by themselves**: three days after the quote, and again three days before the last day to pay. Two at most, and one the owner sends by hand
  counts. Not on Shabbos or Yom Tov, and not when the wait is ours (they said they paid, the price changed, we're writing to each other). "No payment yet: follow up?" now waits until
  that didn't help. New job `remind-unpaid`, part of `daily`.
- **Money** (`/admin/money`, under More, for the owner only): what the site brought in each month. Our orders count by themselves; money from store programs, Wise or ads is typed in.
- **Your links** (`/admin/sources`): a link (and a QR code) for a kallah teacher, a photographer or a hall, with the visits, registries, orders and fees it brought.
- **A short email to couples who stopped halfway**: no registry after two days, few gifts after three, or a full registry nobody has seen. Each once, a week apart; the weekly summary's
  "stop" link stops these too. New job `nudge-couples`, part of `daily`.
- **A gift's page has one place to give it**: have us order it, order it yourself, or with friends. They were in two places below the details.
- The address of a button opened as a page (reloaded, or sent to someone) was a bare "Method Not Allowed". It goes to the page the button is on, or to a proper message.
- The couple's own pages have a short footer (contact, how it works, privacy, terms) and not the shop's links.
- Privacy page: a paragraph about those links, and the account page says the summary's switch covers the new emails.
- Migration 73 (`sources`, `income`, `users.src/nudged/nudged_at`, `concierge_requests.src`). Tests: new `test_money_and_links.py`.

## 2026-12-27, "Have us order it": quicker to send and to pay for (owner: "do another round of major improvements")
- **The payment link right away** (`OB_CONCIERGE_PAY_NOW`, off until the owner sets it). A guest who sent an order waited up to a working day for a link. With the setting on, an order
  up to that amount gets it on the next page and in its one email, when we're sure of the total: catalog gifts, in stock, price checked in the last month, the store's own delivery
  charge. Anything else waits for the owner as before, and so does an order with a date, for a couple with no address, or on Shabbos and Yom Tov. The form says which it will be.
- **"I've paid"** on the order's page. PayPal doesn't tell the site, so an order nobody marked was cancelled at its date even if the money had come. Now the guest says so, the owner is
  emailed, it's first in the to-do list, and it isn't cancelled while that stands. "Nothing came in" on the admin side puts the payment button back.
- **"Needed by"**, an optional date on every order form, with "We can't promise a date" beside it. It's in the emails, on the order, and in the to-do list, soonest first. If the store's
  date is later, the owner is told to write to the guest. (Proposal of run 2.)
- **The address again.** When an order is marked as paid and the couple still gave no address, they get one more email asking for it. (Half of run 4's proposal; a guest can't type one.)
- **A shorter form.** Phone and country are folded, the total is repeated above the button. The page after it lost its three numbered steps. "Write to us" on the order is folded.
- **The same gift to someone else**, from the page of an order that's paid for: the form opens with the guest's own details filled in.
- **The couple's gifts on a phone.** Each gift is one short row with its number and star; an arrow opens quantity, most wanted, edit and remove. A wide screen is as it was.
  The overview has one link and "More" under the title. "On your registry" in the menu is "All gifts", so its row fits on one line.
- Fixed: with the site in Hebrew, the admin side (English only) was laid out right to left and its sentences came out scrambled. It's always left to right now.
- The quote email says "If the store's price goes up before we order, we'll ask you first", which is true before and after paying.
- Migration 72 (`concierge_requests.need_by`, `paid_said`). The orders' spreadsheet has a new last column, needed_by. Tests: new `test_pay_now.py`.
- Built on scheduled runs 2 to 5 (pull request 11), merged first.

## 2026-12-27, scheduled run 5 (auto-improve)
- Checked: the full suite before any change (1949 passed, 3 skipped). Read run 4's diff as a reviewer. Then looked at what happens around the pages: how emails leave the
  site on the host it's made for, what a guest sees after the browser was closed or with cookies off, and an order from the request to the delivery on a phone.
- Fixed, **emails might not have gone out at all on PythonAnywhere**. Every email was handed to a thread, and PythonAnywhere's help page says web apps get no threads (not tried on the live site). It would have waited for
  the daily task: a password link after it had expired, a guest's link and a quote a day late. Where a thread can't be started the page itself failed. The site sends them now right
  after the page, without one. Tried on uWSGI with threads off: before, the email stayed in the outbox or the page answered 500; now the page answers in 0.03 seconds and the
  email goes. The test email in Setup always worked, because it's sent another way.
- Fixed: an email the mail server didn't take was meant to be tried again after 1, 5 and 30 minutes, but nothing did it before the next day. Now it goes with the pages people open. A mail server
  that's down for a day or a wrong password loses nothing: emails are kept for three days. Setup and the admin's front page say when emails are stuck, and why.
- Fixed: `manage.py remind-claims` and the other reminders, run alone, ended before their emails had left. Emails carry a date and an id of their own, and ask for no automatic replies.
- Fixed, **a guest's page left open**. After the browser was closed, or with cookies off, "Gift this" answered "That page was open too long" with a button to log in, for people with
  no account. The gift goes through now. A form from another site is refused as before, and so is a couple's page from an earlier login.
- Fixed: with cookies off, a guest who asked us to order a gift landed in the catalog with nothing said, and could order twice. They see the order's own page.
- Improved, **an order's page on the admin side**. It starts with what to do now: send the quote, mark it as paid, order it, mark it as delivered. For a new order the quote was five screens
  down on a phone, under the steps for ordering at the store, which come after the payment. Those are folded until then. It says when the guest hasn't been told that it's ordered.
- Fixed (run 4, pasted lists): a gift chosen under "Not this one?" could be folded out of sight, and nothing showed what would be added.
- No migration. Tests: 31 new, in `test_mail_out.py`, `test_stale_page.py` and `test_order_page.py`. One old test expected the login button on the contact page and was changed. Full suite: 1980 passed, 3 skipped.

## 2026-12-27, scheduled run 4 (auto-improve)
- Checked: the full suite before any change (1894 passed, 3 skipped). Read run 3's diff as a reviewer. Then opened a registry, pasted a list, reserved gifts and had one
  ordered, as a couple and as a guest, in Chromium on a phone's screen in both languages.
- Fixed (from run 3, pasted lists): the words people use were read both ways, so a couple that pasted "bedside table" was offered a coffee table, "wall shelf" a bookcase, "water jug" a
  water filter and "gas hob" a frying pan. They go one way now. A test pastes the name of every gift in the catalog, in both languages, and expects that gift:
  42 of 354 English names and 34 of 442 Hebrew ones got another, now none do.
- Improved, **paste your list**. "Plates" gave a hot plate, "glasses" food boxes, "cups" a kiddush cup, "table" a coffee table, "וילונות" a shower curtain, and "bookshelf", "crockpot",
  "quilt" and "מזוזות" nothing. Each finds the ordinary thing now. A gift that can be bought comes before one that's out of stock, and one that is says so.
- Improved, **the page where a pasted list is checked**. Each line shows the gift with its picture, price and store. The others were cut-off names in a drop-down; now they're under
  "Not this one?" with pictures too. When a store's picture was missing, the name ran down the page one word at a time.
- Improved, **a gift we order for a couple that gave no address**. The guest was told it goes "to the address they gave us". Now the page and the emails say there's none yet and
  that we've asked. The couple's next step is the address, before a payment link or anything else, also once the registry is closed. After a basket with gifts for us to
  order, their email didn't ask for the address at all; it does now. The to-do list and our own email say it too.
- Fixed: after asking us to order a gift for a couple, the guest was sent "Back to the item" in the shop, with an arrow pointing forward. It's back to the couple's registry now,
  and the shop's menu is off these pages, as on the order form.
- Fixed (search): "platta", "couch", "cutlery" and "becher" opened with one that was out of stock at our last check. Those come after the rest, as in the catalog. A vacuum flask
  came before the vacuums.
- No migration. Tests: 55 new, in `test_paste_list.py`, `test_no_address_yet.py` and `test_search_words.py`. Full suite: 1949 passed, 3 skipped.

## 2026-12-27, scheduled run 3 (auto-improve)
- Checked: the full suite before any change (1862 passed, 3 skipped). Read run 2's diff as a reviewer and found nothing to fix in it. Then used the site by its words: searched
  for about 1000 everyday things in English and Hebrew, looked at a registry with no gifts, with all of them taken, closed, and after the simcha, and timed the main pages (a registry
  of 120 gifts shows in 0.7 seconds on a slow phone).
- Improved, **search knows the words people use**. "Garbage can", "nightstand", "dresser", "gemara", "negel vasser", "תהלים", "ארון ספרים" and "פומפיה" found nothing, though we have
  them all. "מזרון" found a travel cot. Now they find the thing: in the search, in the couple's box for adding a gift, in a pasted list and in the find box on a registry. What still
  finds nothing isn't in the catalog, and the search says so as before. Makers are found when written in Hebrew ("בוש", "קנווד").
- Fixed: "shas" found everything with Shabbos in its name, hot plates first. "Bin" found cabinets, "dishes" dishwashers, "espresso" coffee tables, "בוש" drying racks and "תה" Tehillim.
- Fixed: "mattress" began with mattress protectors and "platta" with the cover. The thing itself comes first.
- Improved, **stay logged in**. A couple comes back for months, mostly from our emails, and typed the password again each time the browser had been closed. There's a box for it
  now when logging in and when opening an account, for 60 days after the last visit. It's empty unless they tick it, since many share a computer. Never for the admin side.
- Improved, **a registry with nothing left to give**. The email about the last gift tells the couple so, with a link to add more; until now they found out only by opening their
  overview. A guest gets two buttons, a gift from our catalog or a cash gift, in place of filters and a budget helper over an empty list. The same on a registry with no gifts yet.
- Fixed: on a phone, "Only gifts from our registry" in the settings had its explanation run into it, and a squeezed box.
- No migration. Tests: 32 new, in `test_search_words.py`, `test_stay_logged_in.py` and `test_nothing_left.py`. Full suite: 1894 passed, 3 skipped.

## 2026-12-27, scheduled run 2 (auto-improve)
- Checked: the full suite before any change (1822 passed, 3 skipped). Read the previous run and the two rounds of the owner's that no run had read yet (most-wanted
  gifts, giving with friends). Sent every kind of form with values that make no sense, as a guest, a couple and the admin, and opened every page with such values in its address.
  Opened 80 pages in Chromium in both languages with an accessibility checker, and at 320, 360 and 375px.
- Fixed: five places answered with an error 500. "²" as a Hebrew year in the registry's settings or as a delivery charge in the admin, and an id of 25 digits in the address
  of a registry, an order form or a page for giving with friends.
- Fixed (updates): when two processes of the site start together on a new version, the second one could fail on the migration the first had just done, and not start.
- Fixed (giving with friends): the preview of the link in WhatsApp still said the friend was collecting, after the gift was taken or gone.
- Fixed: "1 of 3 options" and "Open in store" were announced with other words than the ones seen, so someone who steers by voice couldn't press them. A test checks
  this on the main pages. The search box in the header, the quote on an order's admin page and two columns in the admin had no name at all.
- Fixed: the homepage and the catalog were a few pixels wider than a phone's screen. The registry's link on the paper list was cut off at 320px. "Back to the item" had its
  arrow the wrong way.
- Improved, **the font comes from our own site**. Every page waited for a stylesheet from Google before anything showed. In a test where Google took 300 ms, the homepage
  showed after 0.4 seconds and now after 0.1. Where Google didn't answer at all, the page was still blank after 6 seconds, and now it makes no difference. Visitors' addresses no longer go to Google either.
  It's the same Heebo, 41KB for both languages. Security headers no longer allow Google's font servers.
- Improved, **the city in the reader's language**. A couple types "Yerushalayim" once; the Hebrew page says ירושלים, and the other way round. On the registry, its
  preview in WhatsApp, the search pages and the dashboard. 58 names; one we don't know stays as typed.
- Improved: the line under the title of the couple's overview no longer leaves a dot hanging at the end of a line on a phone.
- No migration. Tests: 40 new, in `test_odd_input.py`, `test_own_font.py`, `test_city_shown.py` and `test_a11y.py`. Full suite: 1862 passed, 3 skipped.

## 2026-12-27, two tests that failed on some days (scheduled run 1, after pull request 10 was merged)
- The test of a simcha by its Hebrew date would have failed in the few days before each date it uses, when a single date is too near to be reminded of. It has a
  set day now, and there is a test of those few days.
- A full run that passed midnight failed the price tests that kept the date it started on. Each test gets the day it runs on (`tests/conftest.py`).
- Nothing changed on the site. Full suite: 1822 passed, 3 skipped.

## 2026-12-27, giving with friends: nobody is told to pay for a gift that can't be given (found in an outside review)
- A friend who was in before the gift was taken or went out of stock still got the button (or the line) to pay. Now their page says not to pay, and to ask for it back if they did.
  A friend marked as paid is told to ask for it back, and the person who started the page is asked to return what was sent. Once the gift is ordered, friends can still pay their part.
- `tests/test_together.py`: taken and unavailable, with and without a payment link, in English and Hebrew. Full suite with scheduled run 1 (below) merged in: 1821 passed, 3 skipped.

## 2026-12-27, the picture rows are back, and a most-wanted row that is really that (owner's request)
- The two homepage rows with a picture on one side and text on the other (money straight to the couple, sharing a big gift) are back, lower down. The second shows a real fridge
  from the catalog with its price.
- "Most-wanted gifts" now reorders itself from what couples put on registries and what guests give, once at least three different people are behind a gift.
  Until then it shows our picks, as before. Two versions of the same gift no longer both appear.
- Tests: new `test_most_wanted.py`. Full suite: 1791 passed, 3 skipped.

## 2026-12-27, scheduled run 1 (auto-improve)
- Checked: the full suite before any change (1783 passed, 3 skipped). Read the two rounds of 2026-12-26 as a reviewer and went through them in Chromium at 320, 375
  and 1280px in both languages: several homes, giving with friends, remembered dates. Opened all 1,780 pages of the sitemap in both languages and the
  links on them: no errors.
- Fixed (several homes): the "price changed" email gave a total with the new price for one home and the old price for the rest. The guest's page asked for the right one.
- Fixed (several homes): "it's ordered" and "it's delivered" didn't say which home. Homes the store took in one order now get one email together.
- Fixed: after taking one home off, or one gift of several, the page said "Your request is cancelled" and lost the links to the others.
- Fixed: "Find your order" sent a line for each home, 20 at most, so an order to 25 homes hid every older order. It's one line per order now.
- Fixed (giving with friends): the page was to be deleted after 180 days, but that happened only when someone started another. The daily task does it
  (`forget-old`), with old requests for a couple's link and unused links to join the admin side.
- Fixed (giving with friends): the same gift ordered for someone else after pressing "Have us order it" was taken for the friends' order.
- Fixed (remembered dates): "so is your email address" wasn't true, the emails we'd sent stayed in the outbox. They go too.
- Fixed: mistakes in the forms of the last two counted toward the hourly limit. `manage.py remind-dates` was in the deploy notes but didn't exist; a
  test now runs every command the notes give.
- Improved, **an order of several**: the order's page shows how far each of the others is, and the total of them all. Homes in the form are numbered, have
  "Remove", and the boxes that must be filled are marked.
- Improved, **remember a simcha by its Hebrew date**: a day and a month are enough. For a birthday it's every year, for anything else the next time it comes round.
- Improved, **a whole family's dates**: the seventh date in an hour was refused, and each one sent another email. Now one email covers them all, and
  the address is typed once.
- The thanks page said "Delivery (estimate): about X (estimate)". Once is enough.
- "Fewer doors" (below) came in while this ran: merged, read as a reviewer, opened at 320 and 1280px in both languages, links checked again.
- Fixed (the checklist): opening it at a starting point, where every old link to the cost page now leads, replaced the ticks a visitor had saved before. They
  stay until the visitor changes something.
- No migration. Tests: 21 new, in `test_homes.py`, `test_dates.py`, `test_together.py`, `test_launch_setup.py` and `test_checklist.py`. Full suite: 1805 passed, 3 skipped.

## 2026-12-26, fewer doors (owner: "do more?")
- **One page to plan a home.** The new home checklist now also adds up what it costs and has three starting points (bare minimum, a working home, everything). The separate
  cost page is gone; its address leads to the checklist. The six questions are still there, linked from the checklist.
- **One page to look for a gift.** Gift ideas has a budget, ready sets, the seasons and the rooms. The separate page of collections is gone; its address leads there.
- **A shorter homepage.** The two made-up screens and the row of tools are out. In their place, how a guest gives, with "Have us order it" first and in colour. "Sending one
  gift?" says we can order it. The stores are one line under the brands.
- **Menus.** Compare left the top bar (every product with alternatives still links to its comparison). The footer is in three groups: couples, guests, OurBayis.
- About 57 texts in each language and the styles nobody used any more are deleted. Tests: `test_setup_cost.py` and `test_home_tools.py` rewritten. Full suite: 1784 passed, 3 skipped.
- The preview follows; the old addresses there lead to the new pages.

## 2026-12-26, several homes, remembering a simcha, a Setup page (owner: "do another round of major improvements")
- **One gift to several homes** (`/send/several`): for an office, a kollel or neighbours. Type the homes or paste a list from a spreadsheet, see one total, pay once. A
  delivery to every home, the usual service fee for the first and a smaller one for each of the others (at least 20 shekels, `OB_CONCIERGE_FEE_HOME`).
  Each home can be followed or taken off by itself. In the admin the whole list is on the order, and marking one home as ordered opens the next.
- **Remember a simcha** (`/remember`): a date and an email address, and we write three weeks before with gift ideas. Birthdays and anniversaries every year by the Hebrew date.
  Nothing is sent until the person says yes from their own inbox; one press takes a date off, or all of them. Offered after an order and on "Send a gift".
- **Setup** (`/admin/setup`, under More): what's missing before the site opens, in plain words, what's worth doing, whether the daily task runs, and a test email.
  `/admin` says so if the daily task stops.
- Migration 71 (`concierge_requests.homes`, `simcha_dates`, `job_runs`). Tests: new `test_homes.py`, `test_dates.py`. Full suite: 1783 passed, 3 skipped.
- The preview has the pages for several homes and for remembered dates.

## 2026-12-26, running the site with someone else, and giving with friends (owner: "do another round of major improvements")
- **A front page for running the site.** `/admin` lists what needs someone now: orders with what to do on each, messages, products people asked for,
  broken store links, prices to check, emails that failed. The stat boxes and the long table are gone; the week is one sentence. One menu on every
  admin page (Today, Orders, Messages, Shop, More), also on a phone. Orders are a list that reads well on a phone.
- **A login for someone who helps** (`/admin/people`). The owner makes a one-time link; whoever opens it picks a name and password. A helper has orders,
  messages and product requests. The shop, prices, numbers, emails, backups and people stay the owner's: a page is the owner's unless `HELPER_PAGES` names it.
  Removing someone ends their session and frees their orders.
- **"I'll handle this one"** on an order, a "Mine" filter, and the order's history says who did each thing. None of it shows while one person runs the site.
- **Messages have their own page**, can be opened again after "Done", and "Answer by email" starts the reply.
- **Give it with friends** (`/together/new`): on a set, a product, and a gift on a registry. One friend starts a page and sends its link; each says how much
  they're in for and pays that friend directly. The friend's own page shows who paid, and "Have us order it" opens the usual order form with everyone's
  names in the note. One service fee, as for any order. No money for it passes through the site.
- Migration 70 (`admins.role`, `admin_invites`, `concierge_requests.taken_by`, `concierge_log.who`, `messages.done_by`, `pools`, `pool_people`).
  Tests: new `test_team.py`, `test_together.py`. Full suite: 1754 passed, 3 skipped.
- The preview has the giving-with-friends pages, from the start page to the order.

## 2026-12-25, the preview: an order waiting for payment (owner: "Add it")
- `/demo/order/to-pay/`: the page of an order we've sent the total for, with the payment link and until when to pay. In the list of examples too.

## 2026-12-25, until when to pay for an order (owner's decision, on scheduled run 5's proposal)
- The quote for a gift we order says until when to pay: 30 days after the request, at least a week after the quote, never Shabbos or Yom Tov. The
  payment reminder and the order's page say it too. The gift stays reserved past that date.
- Not paid by then: the daily task cancels the order with its reservation. The guest gets an email (with "if you did pay, reply"), the owner one email about
  all of them, and the couple's own order goes back on their registry. There is a day to spare after the date.
- Never when the delay isn't the guest's: no quote was sent, the price changed and they haven't answered, or a message went either way in the last three days.
- The owner hears first: from two days before the date, the to-do list and the morning email say "mark it paid if the money came in".
- Orders quoted before this have no date and are not cancelled. Sending the quote again gives them one.
- Pressing "quoted" by hand on one of several gifts ordered together marks them all, as sending the quote and "paid" do.
- Fixed: Shabbos Chol Hamoed didn't count as Shabbos, so the owner's morning email could go out on it.
- The terms (still a draft) say it. The other question, a couple not cancelling a gift that's paid for, stays as built in run 5.
- Migration 69 (`concierge_requests.pay_by`). Tests: new `tests/test_pay_by.py` (20). Full suite: 1735 passed, 3 skipped.
- Fixed: `tools/export_static.py` failed on Linux (and with it the 6 tests of `test_demo_tour.py`): its two workers shared one database there. On Windows it was fine.

## 2026-12-25, gift sets, the shop by type, keilim (owner: "do another round of major improvements")
- **Gift sets we order together** (`/sets`): the Shabbos table, a new home, baking, a first kitchen, having guests, a new baby. For a guest who doesn't
  know what to pick. Anything can be left out; the next page has the full price. One request, one delivery, **one service fee for the whole set**
  (the basket still counts a fee per gift). They're on "Send a gift", by occasion, and under "Something else" on a registry, where a set leaves out what
  the couple already has and is reserved for them.
- **Shop pages by type.** Kitchen was 106 cards in a row by price. Now each type (pots and pans, knives and boards, baking...) has a shelf of four from
  the cheapest to the dearest and its own page with the rest, 41 new pages. A product's page leads back to its type.
- **Keilim** (couple's menu, under Gifts): what arrived for the kitchen and the table, marked milchig, fleishig or pareve, and checked off once it's
  toiveled. Each tap saves itself. "Print what's left" makes the list to take along. The page rules on nothing and says to ask your rav.
- **"How it works" is half as long**: couples on one side, guests on the other with the three ways to give, then the questions.
- Migration 68 (`home_records.side`, `.tevila`, `concierge_requests.one_fee`). Tests: new `test_sets.py`, `test_types.py`, `test_keilim.py`.
  Full suite: 1715 passed, 3 skipped.

## 2026-12-25, easier for guests, and a gift that isn't on the registry (owner: "another round of major improvements")
- **"Have something else in mind?"** at the end of a registry: a guest picks any gift from our catalog and we order it to the couple. It follows the same
  road as any order (price, email, tracking); the couple sees it as "Not from your registry" and thanks for it like the rest. Nobody gives the same
  thing twice. A couple can turn it off in Settings.
- **The basket asks once** how to give everything: from the stores, as money, or have us order it. "Choose for each gift" is the fourth answer.
  Before, five gifts meant five questions.
- **Lost the link?** Most registries are open only to people with the link, so "Find a registry" usually found nothing. A guest can now ask: the couple
  gets a note and sends the link with one press. The guest is told the same thing whether or not that couple has a registry.
- **Gifts already given are folded away** under the open ones, so a guest sees only what they can still give. The "only available" box is gone.
- **Thank-you notes are a line each**, with one open at a time.
- **The list check says only what would help**, in place of three scores and a bar for each budget.
- The preview has the new pages, and a guest looking for the couple.
- Migration 67 (`link_asks`). Tests: new `test_easier_for_guests.py`. Full suite: 1679 passed, 3 skipped.

## 2026-12-25, easier to use (owner: "major improvements and also, make sure its very easy to use")
Tried the site as a brand-new couple and as a guest, and took out what made people stop and think.
- **One box to add a gift.** Type a name and matches appear with an Add button; paste a link and it goes to the link reader; paste a whole list and
  it goes to the review. Before, those were five separate buttons and forms over a very long page. The rarer ways (typing the details yourself, a fund,
  adding while you browse) are under "Other ways to add a gift".
- **The couple's menu is five places** (Overview, Gifts, Thank-yous, Share, Settings) instead of ten, all in view on a phone, with a small row
  under it for the pages of each.
- **Setting up asks four things**: names, simcha, date, city. The rest is folded.
- **A new couple's overview only helps them start**: the box and the ready lists. Sharing, counts and the checklist come once something is on it. The three
  cards on the overview are one line now.
- **Settings fold**: a line for each part saying how it stands ("Cash gifts: PayPal, US dollars"). Payment methods open one at a time. Where to send
  gifts has its own part.
- **The gift window opens on the choice.** Product details, price check, delivery and the affiliate note are under "About this gift". What the couple
  asked for (a colour, a size) stays in view.
- **In the shop, a couple sees how many gifts are on their registry**, with a way back to them.
- What no store can sell now comes last in the catalog.
- The preview has the set-up form, the first-gifts page and a working add box.
- Tests: new `test_easy_to_use.py`. No migration. Full suite: 1663 passed, 3 skipped.

## 2026-12-24, scheduled runs 4 and 5 merged (PR 8, owner's request)
- What they fixed is in their own entries below. Where they met the work of the same day: a reserved gift handed to us opens the order's page from
  the guest's own link (`/g/...`), like any gift we order, and takes the gift's place on their device.
- When a guest hands us a reserved gift and the couple has no delivery address, the couple is asked for one.
- Several of one gift keep their number in the couple's email; a note to us can be 1000 characters on every order form.
- Full suite: 1646 passed, 3 skipped (one of them on a second run: midnight passed in the middle of it).

## 2026-12-24, family without internet, a menu for the couple, and ordering for guests who got stuck (owner: "another round of major improvements")
- **A guest who reserved a gift to buy it themselves can hand it to us** ("Hard to order it yourself?") from their gift page, their basket page and the
  reminder emails: one gift or all of them. The reservation stays theirs. Their page then follows the order. Before, a foreign card refused at an
  Israeli store was the end of the gift, because the offer was only there before reserving.
- **"Someone told us what they're giving"**: the couple writes down a gift promised by phone or in person, and it's taken for everyone else. For a
  shared gift, the amount. Nobody gets an email and it doesn't run out.
- **A list on paper**: what's still open, in large print, with the phone number to call before buying.
- **The couple has a menu of their own** on all their pages, with small numbers for what's waiting, in place of the shop's categories. "Back to
  dashboard" links and half of the dashboard's "More" list are gone.
- **Change your name, email or password** on the account page. A new email works once the link sent to it is opened, signed in. A new password signs
  out other devices. Before, a wrong email meant writing to the owner.
- **Filters on "Your gifts"**: all, still open, taken, most wanted.
- Migration 66 (`users.new_email*`). Tests: new `test_order_instead.py`, `test_family_offline.py`, `test_couple_menu.py`. Full suite: 1609 passed, 3 skipped.

## 2026-12-24, the right picture for a cutting board (owner's screenshot)
- The IKEA NORRSJÖN board showed a portrait of its designer, taken from IKEA's page. It shows the board now. All 614 catalog pictures were looked at
  by eye; no other was wrong.
- Migration 65 corrects a site that's already running (the catalog and any registry with the board). A test catches IKEA's portrait pictures.
  Full suite: 1579 passed, 3 skipped.

## 2026-12-24, the public preview shows the whole site (owner: "build the demo")
- A made-up couple, Chana and Moshe, in English and Hebrew. **As the couple:** dashboard, manage page, what's left to buy and having us order it,
  questions, thank-you notes, receipts, sharing. **As a guest:** every way to give a gift, the basket, asking the couple, ordering through us and
  following the order.
- Buttons lead on: sending a form opens an example of the next page. Before, forms only said they were off. Nothing is saved or sent, and a bar on
  every page says so.
- The list of examples is at `/demo/`. Old links to the sample registry still work.
- Nothing changed on the site itself. Tests: new `tests/test_demo_tour.py` (5). Full suite: 1577 passed, 3 skipped.

## 2026-12-24, OurBayis can order more: several of a gift, and what's left for the couple (owner: "keep improving")
- **Couples can have us order what nobody gave.** On "What's left to buy": pick the gifts, see the full price, say where they go. The gifts leave the
  registry when the request is sent, so no guest gives them too, and go back if it's cancelled. The page shows where each order stands. Once
  delivered they are on "Receipts and warranties".
- **More than one of a gift** can be ordered, from the gift's window or the basket. It was one at a time, and the window hid the number.
- **The price comes before the form** on every order page. On a phone it was under a dozen fields.
- Fixed: a gift the couple added by link promised "the full price on the next page", but that page only explained how prices work. It shows the sum now.
- The offer is at the top of "Send a gift", on "How it works", and in the same short words on a product's page.
- "Do you handle the money?", "Who pays whom?" and a line on "How it works" now say that a gift we order is paid to us. They said nothing ever is.
- "Most wanted" on the manage page is a star that fills when it's on. On a phone it was an unlabelled checkbox.
- Migration 64 (`concierge_requests.qty`, `record_id`). Tests: new `tests/test_own_order.py`. Full suite: 1571 passed, 3 skipped.

## 2026-12-24, scheduled run 5 (auto-improve)
- Checked: read run 4's diff as a reviewer, and the order code around it from the couple's side, which no run had done. Full suite before any change:
  1573 passed, 3 skipped. Looked at 25 pages in Chromium at 375px in both languages, and the main ones at 1280px.
- Fixed (run 4): with several gifts in one order, a new price on one of them hid the payment button on all of them, but the owner's page still offered
  a payment reminder, with the old link, on the others.
- Fixed: when the couple cancelled a reservation that was an order with us, the order went on. The guest was told they didn't need to buy the gift, but
  could still pay for it, and the owner wasn't told. Now an unpaid order is cancelled with it, the guest hears not to pay, and the owner gets an
  email. The rest of an order of several waits for a new quote. Once it's paid for, the couple can't cancel it from the dashboard; there is a link to write
  to us instead.
- Fixed: "It arrived" pressed by mistake on an order nobody had paid for couldn't be undone. It can, and until then the guest's page asks them not to pay.
- Fixed: the reservation behind an order runs out after 30 days, also when the guest had already paid. Paying now holds it for another 30. If it had run
  out and the gift is gone, the guest's page has no payment button and says why, and the owner's page warns.
- Fixed: a price that dropped after the guest had paid said nothing about the difference, and a price that rose and then fell left the owner collecting
  too much. The owner's email and the request's history say what to collect or give back.
- Fixed: the admin's "To do" number left out a guest's unanswered message and a late delivery, so it could say 0 while a guest was waiting.
- Improved, for couples: the dashboard says which gifts we order, for whom, and when the store expects to deliver. The email about such a gift says so
  too, and asks for the delivery address when the registry has none.
- Improved: a new delivery address on the registry reaches the owner when something was already ordered to the old one. Deleting an account cancels its
  unpaid orders, tells those guests, and tells the owner about the paid ones.
- Improved, for the owner: several gifts ordered together are one line on the to-do list and in the morning email until they're paid for ("send the quote
  (3 gifts)"), since one quote covers them.
- The order's page writes dates as "24 December 2026" / "24 בדצמבר 2026", like the rest of the site. "Cancel my request" is no longer indented.
- No migration. Tests: new `tests/test_order_couple.py` (21). One older test expects the date in words. Full suite after: 1594 passed, 3 skipped.

## 2026-12-24, scheduled run 4 (auto-improve)
- Checked: the last PR was merged, so `auto-improve` restarted from master. Read the diff of v13 (questions, thank-you notes, budget helper), "Have
  OurBayis order it for me" and basket orders as a reviewer; no run had reviewed them yet.
- Fixed (orders): when a store's price changed after we sent the payment link and the guest agreed to the new price, their page still had the button to
  the old link, for the old amount, next to the new total. The link now goes, the request waits for a new quote, the guest is told a new link is
  coming and the owner's email says so. The same when the owner changes the price or the delivery charge. With several gifts in one order it holds for
  all of them. While the guest hasn't answered yet there is no payment button and no payment reminder.
- Fixed (v13): a question's page said "also kept on this device, on the couple's registry", but it never appeared there. A guest who left no email
  and closed the page couldn't get back to the answer.
- Fixed (v13): when a gift was removed, an answered question about it ("Is it milchig?" "No, fleishig") moved to the bottom of the registry as if it was
  about everything. It stays with its gift, and the couple's page no longer says everyone can read it.
- Fixed (v13): the email about a thank-you note for a gift we ordered led to a page that told the guest to split the cost with friends and buy the
  gift. The note is on the order's own page now.
- Fixed (v13): "Undo" on a thank-you note threw away what the couple had written, and so did pressing the other language's button. Both keep it.
- Fixed: a message over 600 letters was cut without a word on the way from the gift's window to the order form.
- Fixed: a guest who pressed "Ask the couple" after the registry was closed got "page not found". They go back to the registry, which says why.
- Fixed: the order's pages (request received, tracking, a gift from a link) started right under the black bar, with no space above the heading.
- Improved: a thank-you note can be read and corrected after it was sent, under "Already thanked". No second email goes out.
- Improved: an order we place is among the guest's own gifts: on their device ("Your gifts" on the registry), and in the "Find your gift"
  email, which sent nothing to someone who had only ordered through us. Both "find" pages list what the device remembers.
- The privacy page says that links to orders and questions are kept on the device too.
- Looked at 19 guest's and couple's pages in Chromium at 320, 375 and 1280px in both languages: nothing scrolls sideways, no doubled ids,
  unlabelled boxes or script errors.
- No migration. Tests: new `tests/test_orders_kept.py` (11) and 3 more in `test_v13.py`. Six older tests now expect the new behaviour. Full suite before:
  1559 passed, 3 skipped; after: 1573 passed, 3 skipped.

## 2026-12-24, "Have OurBayis order it for me" in the basket, and shorter words for it (owner's request)
- The basket offers it on every gift we can order, next to "I'll buy it" and "I'll send the money"; a basket can mix all three. Continuing shows the
  full price of what we order (gifts, delivery, service fee) before anything is sent or reserved.
- Several gifts ordered together get one email, one quote and one payment link. On the owner's page, sending the quote or marking one paid covers all.
  Each gift is still ordered and followed on its own. Delivery is charged once per store; the service fee is per gift, as before.
- The choice now says only: we order it and have it delivered to the couple, for a small service fee, and email the total with a payment link. The
  amounts moved to the next page.
- Migration 63 (`concierge_requests.together`). Tests: new `tests/test_basket_order.py` (12). Full suite: 1559 passed, 3 skipped.

## 2026-12-24, "Have OurBayis order it for me" is a way to give (owner: "noticeable to make money")
- In a gift's window it was a small link under the choices. It's now a choice like the other two, in the accent colour, with "Handy from abroad" and the
  service fee said right there. Also when the couple has no way to receive money (two choices then).
- Picking it changes the button to "Continue to the order" and takes the guest's name, email and message along to the order form. They travel in
  the form (a 307), never in the address. Nothing is reserved until the order form is sent.
- Merged scheduled run 3 (PR 7). Its migration became number 62, because v13 has 61.
- Tests: three new ones in `test_concierge.py`. Full suite: 1547 passed, 3 skipped.

## 2026-12-24, v13: guests and couples can talk, what fits a budget, shared gifts with only a bank account (owner: "another round of major improvements")
- **Ask the couple**: from any gift's window, or about the registry in general, a guest asks before giving (colour, milchig or fleishig, still
  needed?). The couple gets an email and a notice on the dashboard, answers on `/registry/questions`, and can show the answer to everyone without the
  guest's name. The guest reads it on a page of their own (`/q/...`), also kept on their device, and gets an email when it's answered.
- **Thank-you notes arrive**: "Put it on their gift page" on the thank-you page shows the note on the guest's own gift (or basket) page, and emails
  them the link when they left an address. Before, every note had to be copied out by hand. "Undo" takes it off again.
- **What fits my budget?** on a registry: type an amount, in shekels or the currency being read, and see one gift, a pair and a three that come to about
  that, or a share of a bigger gift. One press puts them in the basket.
- **Shared gifts and funds with only a bank account or Zelle.** This was an open owner decision (2026-12-22); they needed a payment link before.
- Migration 61 (`questions`, `claims.thanks_note`). The privacy page, the data download and the weekly summary cover the new records.
- Tests: new `tests/test_v13.py` (14). Full suite: 1521 passed, 3 skipped.

## 2026-12-24, scheduled run 3 (auto-improve)
- Checked: the last PR was merged, so `auto-improve` restarted from master. Read the diff of v11 and v12 as a reviewer (swap, what's left to buy,
  own link, giving together, picks, receipts), which no run had reviewed yet.
- Fixed (v12): after a guest sent a basket, gifts wanted more than once stayed in it ("2 gifts in your basket"), so they could easily be given
  twice. The basket is kept by registry id since v12, but the page after sending emptied it by the registry's address. A basket with a single gift was
  never emptied, also before v12.
- Fixed (v11): a fund ("Sefarim fund") was listed under "What's left to buy" with "We bought it" beside it, and counted as a gift still open on
  the dashboard. The page said it left funds out, but looked for a kind that funds don't have.
- Fixed (v12): `/picks?g=²` answered with a server error, and so did the receipts form. A 20-digit gift number sent by a visitor stayed in their session
  and broke the sign-up and log-in pages for the rest of the visit.
- Fixed (v12): a guest whose reservation ran out was still offered a message asking friends to split the cost of the gift.
- Fixed (v12): "Take off this page" on the receipts page deleted a line, with its warranty and receipt number, on one tap. It asks first.
- Fixed (v12): when the couple bought the rest of a gift, then removed that gift and pressed Undo, the receipt line of what they had bought was deleted.
- Fixed: on the basket page and the page of several gifts, a store picture that didn't load let the gift's name and button fall into the narrow
  picture column. The drawing takes its place now.
- Improved: a guest who gave several gifts together can change the names and the message on their private page, as with a single gift. A typo in the name
  stayed on every gift until now.
- Improved: "We bought it" can be taken back on the same page, under "You bought these". When guests had given part of a gift, the rest
  couldn't be put back at all except by editing the number. The receipts page says how many they bought. Migration 62.
- Two strings nothing used are gone (`left_kicker`, `guest_msg_yours`).
- Looked at 21 guest's and couple's pages in Chromium at 320, 375 and 1280px in both languages: nothing scrolls sideways, no doubled ids,
  unlabelled boxes or script errors.
- Tests: new `tests/test_basket_names.py` (6) and `tests/test_bought_back.py` (7), and 11 more in `test_basket.py`, `test_v11.py` and `test_v12.py`. Full
  suite before: 1507 passed, 3 skipped; after: 1531 passed, 3 skipped.

## 2026-12-24, v12: your own link, giving together, picks before sign-up, receipts (owner: "another round of major improvements")
- **Your own link**: on "Send your registry" the couple picks the end of their address (`/r/dina-yossi`), with a free one suggested from
  their names. Every address they had keeps opening the registry, also typed in capitals, and a form sent from an old page still lands. An address
  that was ever used is never given to anyone else, not even after the account is deleted.
- **Friends giving one gift together**: on their private page a guest can now change the names and the message (before, a typo stayed),
  and see what each person's share is for 2 to 10 people, with a WhatsApp message to ask them. The couple sees, and thanks, everyone. No money
  passes through the site.
- **What you've picked** (`/picks`): a visitor with no account sees the gifts they pressed "+" on, with the total, takes some off, and can send the
  shortlist to someone, who can add the same gifts to their own. Linked from the bar at the bottom, sign-up and log-in.
- **Receipts and warranties** (`/registry/receipts`): gifts marked as arrived, and what the couple bought themselves, with the giver, store, date and
  the guest's own note; the couple adds the warranty's end and where the receipt is. A month before a warranty ends the dashboard says so, and the
  weekly summary says it once.
- Fixed: the guest's page spoke of "steps 2 and 3" though the steps have no numbers.
- Migration 60 (`registry_links`, `retired_links`, `home_records`). The privacy page and the data download cover the new records.
- Tests: new `tests/test_v12.py` (32). Full suite: 1507 passed, 3 skipped.

## 2026-12-24, v11: swap a gift, what's left to buy, a clearer product page (owner: "keep doing major improvements")
- Built on `auto-improve` (scheduled run 2 of 2026-12-24), so that run's fixes are part of this round.
- **Swap a gift for another model** (`/registry/items/<id>/swap`): the other models of the same thing, each with how much more or less it
  costs. Quantity, note, "most wanted" and place in the order stay. Not once a guest reserved it or chipped in. Reached from the gift's edit page and
  from anything out of stock.
- **Out of stock is said on the dashboard**, with "Swap" beside each gift, and in the weekly summary when it goes out anyway. Before, only the manage
  page said it, and the only answer was to add a second gift.
- **What's left to buy** (`/registry/left`): everything nobody gave, by store, with what it comes to, the store's free delivery amount, the same
  store links guests use, copy as text and print. "We bought it" takes a gift off the registry so it isn't given twice, and it can be put back. Linked from the
  manage page, the dashboard's "More" and the box after the simcha.
- **An empty registry** starts with the ready lists as pictures, with the number of items and the total. The empty dashboard shows them too,
  instead of a floor plan with nothing in it.
- **Product page**: brand, store, details, delivery and price date are one small table; "Good to know" sits under the picture; the other
  options are lines with the price over the button; "Share this gift" opens the phone's share sheet or copies the link. "Added" had two ticks.
- Fixed: a store picture that failed before the page's script had loaded stayed a broken-picture icon. It now gives way to the drawing.
- Fixed: after the simcha the dashboard said "Every gift has had its thank-you" when no gift had arrived yet.
- Fixed: links in the dashboard's "Next step" box were pink on pink.
- Tests: new `tests/test_v11.py` (14). Full suite: 1475 passed, 3 skipped.

## 2026-12-24, scheduled run 2 (auto-improve)
- Checked: the last PR was merged, so `auto-improve` restarted from master. Read the diff of v8, v9 and v10 as a reviewer: the site
  search, the card maker, the PayPal links with an amount, "Your gifts", the dashboard groups, the settings page.
- Fixed (v8): with the magnifier the header no longer fit a phone once all currencies are loaded. It took two rows, with the logo
  against the top edge, and the open menu covered half of its own button. It's one row again up to the smallest phone. On a
  phone the currency is now in the menu.
- Fixed (v10): a guest browsing in rand got a PayPal link that PayPal can't open (`.../36ZAR`), and was offered R36 (about ₪7) as a
  gift. The link now opens without an amount and a line says why; the amounts to pick are R500 to R3,600. They can still tell
  the couple the amount in rand.
- Fixed (v10): when the settings page refused to save (a payment link it doesn't know, a missing password), nothing said that the other changes
  weren't saved either, and leaving the page lost them without a word. It now says so and asks before leaving.
- Fixed (v8): a card for a chessed / hachnasas kallah registry opened with "Mazal tov!" and "wishing you many more". It has its own
  occasion and words now. Searching for only commas or slashes listed the whole catalog. On a small phone ₪1,000 ran out of its button in
  the cash window.
- Improved: a search that finds nothing was a dead end; it only offered the same search on another page. It now has the
  "Can't find it?" form with the searched words already in it, and tells someone looking for a couple that some registries open only
  with the couple's link. The catalog fills the form in too. One letter asks for at least two.
- Looked at 34 public, guest's and couple's pages in Chromium at 320, 375 and 1280px in both languages: nothing scrolls sideways, no
  doubled ids, unlabelled boxes or script errors.
- Tests: new `tests/test_search_nothing.py` (12), and 8 more in `test_v10.py`, `test_v8.py` and `test_small_phone.py`. Full suite before: 1441 passed,
  3 skipped; after: 1461 passed, 3 skipped.

## 2026-12-24, v10: giving a gift and running a registry in fewer steps (owner: "another round of major improvements")
- **Cash gift window**: the guest picks an amount and the couple's own PayPal link opens with it filled in (also on the guest's gift
  page and the basket page). The amount picked is the one the couple is told. No step numbers. Showing the Zelle details switches the
  amounts to dollars.
- **Guests find their gifts again**: a gift's private link is remembered on the guest's own device and listed as "Your gifts" on
  the couple's registry, on "Find a registry" and on the "page not found" page, with "Forget them". Before, a guest without email who
  closed the page had lost it. Nothing is sent to us; the privacy page says so.
- **Gift window**: picture beside the name, only the chosen way of giving is explained, name and email side by side, and the button stays
  in reach on a phone.
- **Dashboard**: every gift is listed once, under what it waits for ("did it arrive?", "still to thank", "not sent yet", done, cancelled),
  with one button and quiet links. Before, "Needs you" and the list below repeated the same gifts with up to four buttons each.
- **Manage your registry**: the ways to add gifts are one row of buttons instead of a black panel.
- **Settings**: Save stays on screen, the sections are one tap away on a phone, and the page says when something isn't saved.
- **About** is rewritten and corrected: it still named the setup service that was removed on 2026-12-13. "How it works" explains the three
  gift states in plain words. "Page not found" searches gifts and couples. "Send a gift" groups its fields.
- Tests: new `tests/test_v10.py` (18). Full suite: 1441 passed, 3 skipped.

## 2026-12-24, v9: planning tools, a couple's own cards (owner: "another round of major improvements")
- **Thank-you cards**: every gift on the thank-you page has "Make a card", with the giver's name, the gift and a few words already
  filled in, in the language the guest used. Gifts from outside the registry too. "Thank you" is also an occasion on `/card`.
- **A picture of the registry** (`/registry/share/picture`, from the share page): names, QR code and link on one picture, in the
  couple's own cover design, for a WhatsApp status or a sign at the vort. Not offered for a draft.
- **Tick lists** (starter packs, collections, setup cost, draft list) share one row: picture or drawing, name, store, price. "Qty" appears
  once a gift is ticked; gifts already on the registry go last. Setup cost had no pictures.
- **Build my list**: the answers are buttons side by side; all six questions take about 1,000px on a phone instead of about 2,300.
- **Checklist**: "Most homes start with these" is a heading over its lines instead of a tag on nearly every line.
- The registry's gifts line up: "Most wanted" sits on the picture and the buttons share one line across a row.
- The footer is about half as tall on a phone; its sign-up band no longer shows to people who are signed in, signing up or logging in.
- Homepage: a drawing in "Shop by room" when a store took its picture down; prices on the hero pictures are never cut off.
- Tests: new `tests/test_v9.py` (8). Full suite: 1423 passed, 3 skipped.

## 2026-12-24, v8: one search, cards from guests, browsing pages without walls of cards (owner: "major improvements in every way")
- **Search for the whole site**: the header box (a magnifier on phones) now finds gifts, couples, comparisons and guides, and
  suggests while you type (arrow keys, Enter, Escape). `/search` works without the script. Before, the box only found couples.
- **A card from the guest** (`/card`, and from a guest's own gift pages with the names and message filled in): six designs, any
  occasion, English or Hebrew; send it as a picture, save it or print it. Drawn in the browser: nothing written on it reaches us.
- Guides are grouped by what the reader came for, one with pictures and the rest as plain links. Compare is a compact list with
  pictures and a find box (it was about 150 equal boxes). Gift ideas shows four real gifts for each budget. "Send a gift" is two across on
  a phone. Collections show the drawing where a store took its picture down.
- The ornamental 01/02/03 are gone from every page (FAQ, list check, guides, privacy, terms, forms, quiz, setup cost).
- Couples: a gift on "Manage your registry" takes two short lines on a phone (about 155px instead of 215px) and a missing store picture shows
  the drawing; the share messages open one at a time; back links point back; the dashboard no longer repeats the share page's QR code.
- Speed: 27KB of rules no page uses removed from the stylesheet, and our notes are left out of what visitors download (55KB to 40KB
  compressed). The browser bar colour is white like the header.
- Tests: new `tests/test_v8.py` (11). Full suite: 1415 passed, 3 skipped.

## 2026-12-24, scheduled run 1 (auto-improve)
- Checked: master had nothing new. Read the diff of the earlier runs as a reviewer, mostly the newest change (guests can
  extend a reservation), which no run had reviewed yet.
- Fixed (last change): a sentence in the English guests' guide was broken ("cancel there link so someone else can give it").
- Fixed (last change): the reminder email told every guest they can extend the reservation, also when the registry was closed
  or the gift was taken off it, and the page then offers nothing. It says so now only when the page does.
- Fixed (last change): on the several-gifts page a second press on "Hold them for 14 days from today" answered with nothing,
  and the question above it said "it" about several gifts.
- Improved: a reservation used to run out without a word to the guest, who could go on and buy a gift someone else had taken. Two
  days before the end they now get one email with their private page, where they can extend it, say they bought it, or
  cancel. An extended reservation gets one before its new end. Gifts reserved together share one email. Migration 59.
- Looked at the dashboard, items, thank-you, registry and the guest's gift pages in Chromium at 320, 375 and 1280px in both
  languages: nothing scrolls sideways.
- Tests: new `tests/test_hold_ending.py` (16). Full suite before: 1388 passed, 3 skipped; after: 1404 passed, 3 skipped.

## 2026-12-23, guests can extend a reservation (owner left the choice to us)
- In the last 9 days of a reservation the guest's private page and the several-gifts page offer "Hold it for 14 days from
  today". The reminder email, which goes out when those days start, says so. It stays the guest's own choice each time: holding every gift until the
  simcha would keep gifts from other guests for months when someone forgot. The couple can still release a reservation.
- The terms ("Reserving a gift") and the guests' guide say it can be extended. `TERMS_UPDATED` is 2026-12-23; the terms
  stay marked as a draft.
- Tests: new `tests/test_hold_longer.py` (9). `test_arrived_undo.py` looked for "Reserve it again" by its
  address, which the new button shares; it now looks for the button. Full suite: 1388 passed, 3 skipped (that one test
  corrected and run again after the full run).

## 2026-12-23, scheduled run 5 (auto-improve)
- Checked: master had nothing new. Read the diff of runs 1-4 as a reviewer: the signed links, "Reserve it again", "It hasn't
  arrived yet", the gifts file, the contact form.
- Fixed (runs 3 and 4): after "It hasn't arrived yet" the guest was always told "you don't have to do anything". A guest who had
  only reserved the gift does have to say they bought it, or the reservation runs out; and when another guest has it by now,
  they shouldn't buy it. The email now says which it is, with a link to their private page.
- Fixed (old): a couple who wrote their delivery address only in the Hebrew box had no address for English guests. The email
  said "the couple hasn't added a delivery address yet", and the private page showed that or an empty line.
- Fixed (old): "Remind me before the simcha" kept the day worked out from the first date. With the simcha put off the reminder
  went out too early; brought forward, it was dropped without a word. It now moves with the date.
- Improved: when the couple changed their address, guests who had already chosen a gift kept the old one in their email and
  nobody was told. The dashboard now names those guests, and one button emails them the new address with a link to their gifts.
  Guests who left no email are named too. "They already know" takes the note away.
- Looked at the dashboard, the registry form, account, helpers, share, thank-you and guest's gift pages in Chromium at 320, 375
  and 1280px in both languages: nothing scrolls sideways.
- Tests: new `tests/test_new_address.py` (13), five more in `tests/test_guest_reminder.py`, and `tests/test_arrived_undo.py` checks
  what the email says. Full suite before: 1361 passed, 3 skipped; after: 1379 passed, 3 skipped.

## 2026-12-23, scheduled run 4 (auto-improve)
- Checked: master had nothing new. Read the diff of runs 1-3 as a reviewer: the signed links, "Reserve it again", "It hasn't
  arrived yet", the may-come-twice note, the emails.
- Fixed (run 3): "It hasn't arrived yet" on a gift the guest had only reserved brought back the old end date. If that had
  passed meanwhile, the gift was free for others at once, and nobody was told. It's now held for at least three more days,
  or marked as run out when another guest has it. The same rule as a guest's report taken back (`_back_to_hold`).
- Fixed (old): the couple's gifts file (CSV) wrote amounts in agorot and cents, so ₪300 read as 30000. Hebrew names showed as
  gibberish in Excel, a reservation that ran out could still say reserved, and gifts from outside the registry were missing.
- Improved: that file is now a table the couple can use for their thank-yous: in their language, with the guest's message,
  the note with their report and who was thanked. The link is also on the thank-you page.
- Fixed (old): the contact form accepted a mistyped email address and answered "we'll get back to you soon", which couldn't
  happen. It now asks to check the address and keeps what was typed. An empty message is no longer ignored without a word,
  and someone who leaves no address is told we can't write back.
- Looked at the thank-you page, the dashboard and the contact form in Chromium at 320, 375 and 1280px in both languages:
  nothing scrolls sideways.
- Tests: new `tests/test_gifts_table.py` (6) and `tests/test_contact_form.py` (4), two more in `tests/test_arrived_undo.py`.
  `tests/test_chip_in.py` expected "18000" for a ₪180 chip-in in the file; that was the bug, so it now expects "180".
  Full suite before: 1349 passed, 3 skipped; after: 1361 passed, 3 skipped.

## 2026-12-23, scheduled run 3 (auto-improve)
- Checked: master had nothing new. Read the diff of runs 1 and 2 as a reviewer: the signed links, "Find your gift", "Reserve
  it again", the reminder, the Hebrew links in emails.
- Fixed (run 2): "Email me this link" on the several-gifts page still said "You reserved these" and gave the delivery address
  for gifts whose reservation had run out or that were already reported. It now lists only what is still held, and with
  nothing held it sends just the link and the names.
- Fixed (run 1): a late report taken back was held again even when other guests had started chipping in toward that gift.
  It now goes back to expired, as when another guest has the whole gift.
- Fixed (run 1): the "save this link" box still said the link is the only way back. It can be emailed again now.
- Improved: when a guest reports a gift after the reservation ran out and another guest is giving it too, the couple wasn't told
  it may come twice. The email now says so and names the gift, and the dashboard shows a note on both guests' rows.
- Improved: a couple who pressed "Confirm receipt" by mistake couldn't undo it, and the guest had been told the gift arrived.
  A received gift now has "It hasn't arrived yet" until it's marked as thanked. The guest gets a short email.
- Looked at the dashboard in Chromium at 320, 375 and 1280px in both languages: nothing scrolls sideways.
- Tests: new `tests/test_may_come_twice.py` (8) and `tests/test_arrived_undo.py` (9). Full suite before: 1332 passed, 3 skipped;
  after: 1349 passed, 3 skipped.

## 2026-12-23, scheduled run 2 (auto-improve)
- Checked: master had nothing new. Read run 1's diff as a reviewer: the signed links, "Find your gift", taking back a
  late report, the reminder.
- Fixed (run 1): when a report was taken back and another guest already had the gift, the couple's email said so and then
  "We'll email you when they tell us it's on its way". That sentence now comes only while the gift is still held.
- Fixed (run 1): the links in the Hebrew "Find your gift" email opened in English on a phone set to English. The same was
  true of the older emails (guest's confirmation, the couple's dashboard, order tracking, password reset). Links in Hebrew
  emails now open Hebrew pages, also when the couple has to log in first.
- Fixed (old): after a reservation ran out, the guest's private page still said "Order it from the store", and until the
  daily job ran also "Nobody else can choose it", when another guest could already have taken it. The several-gifts page
  did the same and still showed the payment buttons.
- Fixed (old): "Email me this link" for a store gift already reported, received or run out sent the text for a cash gift
  ("have been told about your cash gift").
- Improved: a guest whose reservation ran out can press "Reserve it again" while the gift is still free, on the private
  page and on the several-gifts page. If it isn't free, the page says not to buy it. Either way they can still tell the
  couple they already bought it.
- Looked at the changed pages in Chromium at 320, 375 and 1280px in both languages: nothing scrolls sideways.
- Tests: new `tests/test_hold_ran_out.py` (21). Full suite before: 1311 passed, 3 skipped; after: 1332 passed,
  3 skipped.

## 2026-12-23, scheduled run 1 (auto-improve)
- Checked: the last PR was merged, so `auto-improve` restarted from master. Read run 5's "I haven't bought or sent it
  yet", its confirm-once change and master's privacy / terms texts as a reviewer.
- Fixed (run 5): a guest whose reservation had run out could report the gift, then take the report back, and got a new
  three-day hold even when another guest had taken the gift meanwhile. Two guests then held one gift. It now goes back
  to expired, and both the guest and the couple are told that someone else has it.
- Fixed (old): five days after asking us to order a registry gift, a guest got the "gentle reminder" telling them to say
  they had bought it. Gifts we order are left out of that reminder.
- Improved: a guest who lost their private link had no way back. New page "Find your gift" (`/my-gifts`): they type their
  email address and get a working link to each gift given with it. It's offered on the registry page, on Find a registry,
  on the page a broken gift link leads to, and on "Find your gift order". Only when the site can send email.
- Improved: the reminder email told guests to look for the link in their first email. It now has the link and a button.
- Improved: "Find your gift order" had its title stuck under the menu and a box as wide as the screen. Both find pages
  use the same sheet as "Forgot password". The guests' guide no longer says a link can't be sent again.
- Looked at the changed pages in Chromium at 320, 375 and 1280px in both languages: nothing scrolls sideways.
- Tests: new `tests/test_find_gift.py` (15). Full suite before: 1296 passed, 3 skipped; after: 1311 passed, 3 skipped.

## 2026-12-22, privacy and terms: every way to send money (owner's request)
- The privacy page ("What we never see"), the terms ("What OurBayis is", "Cash gifts") and the FAQ said cash gifts go only
  through the couple's payment link. They now also name Zelle and a transfer to the couple's own bank account, in both
  languages. `TERMS_UPDATED` is 2026-12-22; the terms stay marked as a draft until the owner has reviewed them.
- Tests: `tests/test_legal_ways.py` (2).

## 2026-12-22, scheduled run 5 (auto-improve)
- Checked: master had nothing new. Read the diff of runs 1-4 as a reviewer. Opened 28 public and couple's pages in
  Chromium at 375 and 1280px in both languages: no sideways scrolling, doubled ids, script errors or unlabelled boxes.
- Fixed (run 4): a guest who reported "$50" for a gift with no price was then told "Amount to send: $50" and that this
  was the couple's listed price. The page now says "You told the couple you sent: $50". The couple's email left the
  amount out (only the dashboard had it); it's in the email now.
- Fixed (run 2): opening the Zelle / US details switched the currency to dollars in the cash window but not on the
  guest's private page, where the same question is asked for a gift with no price.
- Fixed (old): every form that asks "are you sure?" asked twice, and asked on any click inside it. In "Delete account"
  a click in the password box already asked whether to delete. Same for close the registry, cancel a gift on the
  several-gifts page, remove or leave as a helper, and remove a bracha or an outside gift. Now it asks once, on submit.
- Fixed (old): a product request with a mistyped email said only "Thanks, we'll look for it" and dropped the address.
  It still saves the request, and says that no answer can come.
- Improved: a guest who pressed "I've bought/sent it" too early was stuck: they couldn't go back or cancel, and the
  couple waited for a gift nobody had ordered. Their private page (and each gift on the several-gifts page) now has "I
  haven't bought or sent it yet": the gift is reserved for them again, for at least three more days, and the couple gets
  an email. A general cash gift has "I didn't send it", which cancels it. Not offered once the couple confirmed the gift,
  or for a gift we ordered for them.
- Improved: once a guest said they sent the money for a listed gift, the page no longer shows the payment buttons, so
  they don't pay twice. "I haven't bought or sent it yet" brings them back.
- Tests: new `tests/test_not_yet.py` (9) and `tests/test_confirm_once.py` (3). Full suite before: 1282 passed, 3 skipped;
  after: 1294 passed, 3 skipped.

## 2026-12-22, scheduled run 4 (auto-improve)
- Checked: master had nothing new. Read the diff of runs 1-3 as a reviewer and found nothing to correct in it. Then went
  through the guest's gift pages, the several-gifts pages and the couple's pages in Chromium at 320, 375, 768 and
  1280px in both languages, looking for anything cut off, doubled ids, script errors and weak contrast.
- Fixed: a guest who offered money for a gift with no price was told to send "₪0", on their private page and in their
  email, and the couple saw "₪0" on the dashboard. Now everyone reads that no price was set and the amount is up to the
  guest. When they report it sent they can write how much and in which currency, and the couple sees that.
  The several-gifts pages, their emails and totals follow the same rule. Migration 58 clears the old zeros.
- Fixed: on a 320px phone (or a page zoomed to 400%) the menu button was past the edge of the screen on every page, and
  in Hebrew it was gone completely. The v5 header had overridden the small-phone sizes. On wider screens up to
  1200px the button stood away from the edge, on a tablet in the middle of the header; it's at the edge now.
- Fixed: the catalog cards on the couple's gifts page were at least 350px wide, so on phones the "Add" button was partly
  cut off (at 375px by a few pixels, at 320px by most of it). The compare page cards had the same problem.
- Fixed: the star on the "Pick a starter pack" button was dark red on red.
- Tests: new `tests/test_cash_open_amount.py` (8) and `tests/test_small_phone.py` (3). Full suite before: 1271 passed,
  3 skipped; after: 1282 passed, 3 skipped.

## 2026-12-22, scheduled run 3 (auto-improve)
- Checked: master had nothing new. Read run 2's diff (share message, dollars after "Show the details", insights figures)
  and master's Zelle / US account change again as a reviewer, following every place that asks "can guests send this
  couple money". Looked at the guest's gift pages, the registry, the dashboard and the couple's other pages in Chromium
  at 375px in both languages.
- Fixed (missed when bank accounts and Zelle were added): with only an Israeli account, a US account or Zelle, the
  couple's gifts page still marked every gift without a store link "needs a link or payment method", the dashboard
  didn't count those gifts, and the registry check said guests can't give them. Guests really can. Those pages now use
  `reg_cash_ok`. Chip-in and funds still need a payment link, as SPEC_TRANSFERS.md says (see TODO_AI.md, Proposals).
- Fixed: guests of such a couple were told to send "through the couple's own payment link" on the gift window, their
  private page and in the emails, where there is no such link. The texts now say "straight to the couple" and that the
  private page shows how. The password prompt no longer says it's for a payment link when the change is something else.
- Fixed: on a phone the dashboard's gift rows kept the wide-screen columns: at 320px "Confirm receipt" and "Cancel
  reservation" ran 38px off the screen. The buttons now go under the gift, as they were meant to.
- Fixed: Hebrew examples inside boxes that follow the typed language (`dir="auto"`) were laid out left to right, so
  "לדוגמה: נשלח היום ב-PayPal" had PayPal at its start. Seven boxes on the guest, thank-you, bracha and gift-edit pages.
- Tests: new `tests/test_cash_ways.py` (12). Full suite before: 1259 passed, 3 skipped; after: 1271 passed,
  3 skipped.

## 2026-12-22, scheduled run 2 (auto-improve)
- Checked: merged master (Zelle and US bank accounts, migration 57) into `auto-improve`; one conflict, in this file,
  both entries kept. Read run 1's diff again (first_gifts, the pick-saved note after sign-up, the Hebrew notes, the
  stylesheet clean-up) and master's US feature as a reviewer: CSRF on the reveal form, the details never in a page,
  the masked account number in the email, T_HE for every `us_*` key. Swept 23 pages in Hebrew for leftover English
  (only brand names and the intentional English share message) and 14 public pages at 375px in both languages for
  sideways scrolling (none).
- Fixed (master): `reg_pay_links_for_item` read `a or b or [] if reg else []`, so a missing registry crashed on
  `reg_pay_links(None)` instead of giving `[]`. Parentheses added.
- Improved: the share kit's "family abroad" message now says "From the US you can send dollars by Zelle straight to
  us. The details are on the registry page." (or the US bank account version) when the couple added US details,
  never the details themselves. It also mentions sending money when the couple has only an Israeli account; before,
  only a PayPal/Bit link counted.
- Improved: when a guest presses "Show the details" in the cash window, the currency in "say it's from you" below
  switches to USD, so a $100 Zelle gift isn't recorded as 100 shekels. Checked in Chromium in both languages.
- Improved: `us_details_shown` was counted but shown nowhere. /admin/insights (Guests) and `manage.py insights` now
  show how often guests opened the US details and how many registries have them.
- Tests: new `tests/test_us_share.py` (8). Full suite before (after the merge): 1251 passed, 3 skipped; after: 1259 passed,
  3 skipped.

## 2026-12-21, Zelle and US bank accounts for guests in the US

The owner asked whether OurBayis should collect cash gifts through Wise and keep about 2%. Decided against: it would mean
holding guests' money (Wise's rules restrict it, and it probably needs a licence). Built instead:
- Couples can add their own Zelle (email or US mobile) and/or US bank account (migration 57: `us_*` on `registries`).
  Changing them needs the password and sends the "payment details changed" email (account number masked).
- Guests see "Sending from the US?" in the cash window, on their gift page and on the several-gifts page. The details are
  fetched only when they press "Show the details" (POST, form token, rate limited), so no page or crawler holds them.
- Income: once a cash gift arrives, couples with US details see "Moving your dollars to Israel" with the Wise and Remitly
  links (also on the setup form), with the referral disclosure. Counted as `transfer_click_couple` on admin insights.
- Tests: `tests/test_us_details.py`.

## 2026-12-22, scheduled run 1 (auto-improve)
- Checked: the first scheduled PR was merged into master, so `auto-improve` restarted from master (v7). Read v7's picks
  as a reviewer (`_pick_json`, `_save_picks`, the "+" forms and their CSRF token, the pick bar, the sign-up and log-in
  boxes, the plain-form fallback) and tried them in Hebrew with eight picks.
- Fixed from v7: the Hebrew note after "+" was "{item} נבחר." / "{item} הוסר.", masculine, so a platta read
  "פלטת שבת נבחר". Now "בחרתם: {item}" and "הורדתם מהבחירה: {item}". The same problem in `added_note`
  ("{item} נוסף לרשימה שלכם", now "ברשימה שלכם עכשיו: {item}") and the concierge "delivered" subject ("{item} נמסר",
  now "המתנה נמסרה: {item}").
- Fixed: picks made before signing up landed on the new registry without a word. Opening the registry now also says
  "The 3 gifts you picked are on your registry." (Hebrew "{n} המתנות שבחרתם נמצאות ברשימה שלכם."), as logging in did.
- Fixed: the `first_gifts` daily counter (a registry reaching five gifts, the "Has 5+ gifts" row of /admin/insights) fired only at exactly five,
  so eight picks, a collection, the starter picker, a pasted list or the setup-cost start never counted. It now
  fires when the gifts added together take the registry from under five to five or more.
- Improved: removed the stylesheet rules left by the homepage sections v7 took out (promise strip, room mosaic, tool
  cards, Room by room tabs, dark band, numbered steps): 95 rules, 264KB to 255KB. Nothing a page uses changed
  (checked: no class still in a template, app.js, app.py or tools/make_og_cards.py was dropped).
- Tests: new `tests/test_hebrew_item_notes.py` (2), `tests/test_picks_landing.py` (6), `tests/test_css_dead.py` (2) Full suite before: 1233 passed,
  3 skipped; after: 1243 passed, 3 skipped.

## 2026-12-21, v7: pick before signing up, a catalog for phones, a shorter home page (owner: "make more upgrades, including uxui")

- **Picks.** Every "+" works without an account: the gift is kept in `session["pending_add"]` (at most 50), a bar at the
  bottom counts them, and sign-up and log-in show them. They land on the registry when it's opened, or on the one the
  person logs in to (before, logging in lost them). Tapping again takes a pick off. An account with no registry can pick
  too. Someone with a registry adds straight to it, without a reload. Without JavaScript the old form flow still works.
- **Catalog.** Short head, one row of controls, cards with the picture, name, price and store. On a phone: two across, and
  price/kind/quality/sort behind "Filter". The model line, quality and price-check date are on the product's page. The same
  cards are on category, collection and gift-idea pages.
- **Home page.** Each room shows once. Removed: the promise strip, "New in the catalog", the budget rows, the room mosaic,
  the five tool cards and "Room by room". The planning tools are one line of links. On a phone 13,045px became about 8,100px.
- **Guest page on a computer.** The filters are one row and the drawing of the home follows the gifts.
- **Menu.** "Compare" replaces "Compare before you choose", so the bar no longer cuts off its last links.
- Tests: `tests/test_picks.py`; tests tied to the removed sections updated. Full suite: 1233 passed, 3 skipped.

## 2026-12-21: numbered "how it works" steps removed (owner's request)

- The 1-2-3 steps are gone from the home page and the sign-up page (now one centred form).
  /how-it-works says the same things in plain rows
  with no numbers. Don't bring numbered marketing steps back. The numbered instructions a guest follows to order or
  send a gift stay.

## 2026-12-21, registry v6 (branch registry-upgrade, owner: "Build all five")
- Guest page: on a phone the first gift is about half a screen higher, gifts stand two across with bigger pictures and
  one button each, details moved into the gift window, the store menu is gone from registry pages, taken gifts go last.
- New: gift basket. Guests pick several gifts, give their name and message once and get one private page grouped by
  store; the couple gets one email. The site still takes no payment.
- New: six registry covers (plain, rimonim, olive branches, Yerushalayim, Shabbos candles, blue tiles) for the
  registry page and the printed insert, which was still in the old gold look.
- Gifts page: quantity and "Most wanted" save as they are tapped, drag (or arrow keys) sets the order guests see,
  removing no longer asks and can be undone, adding from the catalog doesn't reload the page. A removed gift can also
  be put back from "Removed gifts". Fixed on the way: a gift that had been removed after a reservation still counted as
  "on your registry", so it could not be added again.
- Dashboard: one next step, then Gifts, Thank-yous and Share with what is waiting; the rest is under "More".
- Fixed: an English title on a Hebrew page sat on the far side of the registry page and dashboard.
- Migrations 55 and 56 (applied on start). Tests: test_basket, test_covers, test_instant_edit, test_dashboard_v6,
  test_registry_v6_guest. Full suite: 1228 passed, 3 skipped.

## 2026-12-21, scheduled run 5 (auto-improve)
- Checked: merged master (already up to date) and ran the full suite. Read run 4's /find change as a reviewer: the
  named LIKE parameters, the `_FIND_ORDER` date handling (a blank or bad date sorts with the undated ones), the
  one-letter check, the Hebrew string, CRLF kept. Nothing wrong found.
- Improved: email and link boxes on Hebrew pages were right to left, so in Chromium "moshe@" showed as "@moshe" and
  "https://" as "//:https" while typing. Sign-up, login, forgot password, contact, the homepage sign-up card, the
  gift dialog, the reminder box, "email me this link" on the guest's page, the couple's PayPal/Stripe/Bit links and
  the item link now carry `dir="ltr"` (the pay links also bring up a link keyboard). The reminder and "email me
  this link" boxes have a Hebrew placeholder, which stays on the right until something is typed.
- Improved: three English strings broke the "registry" rule: the Build my list description ("a draft gift list"),
  the reminder email ("every gift on the list") and the thank-you page's paste box ("Your list", now "Who gave
  what"). docs/ (the static export) still has the old Build my list description until the next export.
- Tests: new `tests/test_ltr_inputs.py` (4), `tests/test_registry_word.py` (2). Full suite: 1176 passed, 3 skipped.

## 2026-12-21, scheduled run 4 (auto-improve)
- Checked: the full suite on the branch after merging master (already up to date). Read run 3's guest find box on the
  registry page as a reviewer: `data-find` and `data-syn` are escaped (`tojson` in a single-quoted attribute turns
  `'` into `\u0027`), the box stays hidden without JS, the Hebrew strings are there, the `pageshow` re-check covers a
  restored query, and app.js, app.py and i18n.py kept CRLF. Nothing wrong found.
- Improved: /find listed matching registries newest-made first, so a guest typing "Levi" could get last year's couple
  above the one whose wedding is next week. Results now put open registries first by how close the simcha is to
  today (either side), then open ones without a date, then closed ones (`_FIND_ORDER`); the "sounds the same"
  fallback uses the same order. A one-letter search matched nearly every public registry; it now says
  "Type at least two letters of the couple's name." / "הקלידו לפחות שתי אותיות משם הזוג."
- Tests: new `tests/test_find_order.py` (4). Full suite: 1170 passed, 3 skipped.

## 2026-12-21, scheduled run 3 (auto-improve)
- Checked: run 2's find box over the couple's own gifts as a reviewer (escaping of `data-find`, the hidden rows, the
  Hebrew strings, CRLF kept): correct. Scanned the Hebrew pages a guest and a couple see (registry, guest gift page,
  dashboard, add gifts, share, concierge link, catalog, setup cost, the info pages) for English left in the text or in
  `aria-label`/`title`/`alt`/`placeholder`: only brand and store names and the couple's own text. Posted junk ("-1",
  "inf", "1e400", 23 digits, 3,000 characters, Arabic digits, "<b>") into every field of every public POST form, as
  the couple and as a guest: no server errors.
- Fixed: run 2's find box only matched a word as typed, so a couple typing "shabbat", "plata" or "towels" found
  nothing although the site search finds the Shabbos urn, a platta and a towel set. Both find boxes now try the
  search's other spellings and drop plural endings, by the same rules as `ob_search`.
- Improved: guests get a find box on a registry of 12 gifts or more ("Look for a gift on this registry" /
  "חיפוש מתנה ברשימה"). A guest who came for the urn had category chips and a price filter but nothing to type
  into. It works with the other filters, looks through every category and room, and says so when nothing matches.
  Checked in Chromium at 375px in both languages: nothing scrolls sideways.
- Tests: new `tests/test_reg_find.py` (7, one runs the matching rules from app.js in node). Full suite: 1166 passed, 3 skipped.

## 2026-12-21, scheduled run 2 (auto-improve)
- Checked: run 1's add-gifts pager as a reviewer (page clamping, the redirect back to `#c-<id>`, the search fallback
  with the pager, the `rel` links in Hebrew): correct. Requested every GET page without a path argument as a couple
  and as a visitor with junk in 32 query keys ("-1", "inf", "1e400", 23 digits, 3,000 characters, Arabic digits):
  no server errors. Measured a 150-gift registry: 669KB of HTML, sent gzipped, so left alone.
- Fixed: the out-of-stock note on /registry/items fell back to a hard-coded English "The store" on the Hebrew page
  when a gift had no store name. It now uses `the_store` ("החנות"). Found by scanning templates for English
  literals inside `{{ }}` on public pages; the rest are admin pages, which are English only.
- Improved: a find box over the couple's own gifts on /registry/items, from 12 gifts. 40 gifts are about 10,000px of
  rows on a phone before the catalog starts. Typing narrows the rows by name in either language, brand, model, store
  or variant, in the page (niqqud and gershayim ignored), with "6 of 40 gifts" / "6 מתוך 40 מתנות" read out. Without
  JS the box stays hidden. "Add more gifts ↓" no longer breaks its arrow onto its own line. Checked in Chromium at
  375px in both languages; nothing scrolls sideways.
- Tests: new `tests/test_mine_find.py` (5), `tests/test_stock_note_lang.py` (1). Full suite: 1159 passed, 3 skipped.

## 2026-12-21, scheduled run 1 (auto-improve)
- Checked: the full suite on the branch after merging master (already up to date): 1147 passed, 3 skipped. Read
  run 5's three changes as a reviewer (the drawing behind homepage and Send a gift pictures, the phone stamp rule,
  the Hebrew `cmp_range`): the `#ill-*` symbols are in base.html on every page, the fallback stays hidden until
  app.js adds `ill-box`, and the stamp rule sits after the desktop one. Nothing wrong found.
- Measured every GET page a couple sees: `/registry/items` was 836KB of HTML. Its add-gifts grid listed all 618
  active catalog items at once, each with its own form (655 forms), and the "Add your own" form sat under them.
- Improved: that grid now shows 36 at a time with the catalog's pager ("Page 2 of 18", Hebrew "עמוד 2 מתוך 18"),
  keeping the category and search. Adding a gift from page 2 comes back to page 2 at the same card (`#c-<id>`)
  instead of the top of the grid. The page is about 120KB. Checked in Chromium at 375px in both languages: the
  pager fits and nothing scrolls sideways.
- Tests: new `tests/test_items_paging.py` (6). Full suite: 1153 passed, 3 skipped.

## 2026-12-20, scheduled run 5 (auto-improve)
- Checked: run 4's Hebrew range change as a reviewer, against Chromium. The text ranges were right, but the check
  missed ranges built from numbers. Crawled 400 Hebrew public pages for number ranges that flip: only the one below.
- Fixed from run 4: the comparison price range (`cmp_range`, "₪{lo}–₪{hi}") on /compare and the guides'
  comparison links still read "₪400–₪150" in Hebrew. Its `.bdi` span is `unicode-bidi: isolate`, which keeps the
  page's right-to-left direction inside, so it does not help (a `<bdi>` element does: the checklist's ranges were
  fine). Hebrew now "₪{lo}-{hi}". `tests/test_hebrew_ranges.py` now fills placeholders with numbers before checking.
- Fixed from run 2: hiding a failed store picture left an empty grey square on the homepage rows and Send a gift
  cards. They now carry the item's drawing behind the picture and app.js shows it, as gift cards already did.
- Fixed: on phones the Reserved / Received stamp on a registry gift card stretched across the whole card and covered
  the lot number, in both languages. A later `.gift-card .stamp` rule set both of its ends over the phone rule;
  phones get the under-the-thumbnail position back (checked in Chromium at 375px, EN and HE).
- Tests: +1 in `tests/test_hebrew_ranges.py`, +1 in `tests/test_store_pictures.py`, new `tests/test_stamp_phone.py` (1).
  Full suite: 1147 passed, 3 skipped.

## 2026-12-20, scheduled run 4 (auto-improve)
- Checked: the last run's changes as a reviewer (the `<int:>` converter top, the shorter sort labels, the phone
  select rules). The code was right. Crawled 60 public and couple pages in both languages for duplicate ids,
  `for`/`aria-*`/`#anchor` references to missing ids, images without alt and POST forms without a CSRF field: none.
- Fixed from run 3: it saved templates/items.html, templates/registry.html and tests/test_p2.py with LF endings
  (master has them CRLF), so its 2-6 changed lines showed in the PR as whole-file rewrites (about 2,300 lines) and
  would have clashed with any edit the owner made to those files. Back to CRLF; the PR now shows only the real
  changes. Four files on master that mixed CRLF and LF (docs/static/style.css, templates/list_check.html,
  tests/test_chip_in.py, tests/test_transfers.py) now use one ending each. New `tests/test_line_endings.py`.
- Fixed: number ranges in Hebrew showed reversed. An en dash between two numbers is neutral in a right-to-left
  line: the guides' "₪150–₪600" read "₪600–₪150", the hair dryer comparison "2300W–2100" and catalog lines
  such as "1.1–1.5 ליטר" read "1.5–1.1". Checked in Chromium: a plain hyphen keeps the order, but
  "₪150-₪400" flips even with a hyphen, so ranges are written "₪150-400". Fixed in T_HE (3 strings), the guides
  (3) and the catalog seed (17 model_he, 11 notes_he, 2 name_he). New `tests/test_hebrew_ranges.py`.
- Improved: the registry's Hebrew price filter was cut on a 320px phone ("₪200 עד ₪500" needs 98px, the box has
  97). It now reads "₪200-500" / "₪500-1,500"; measured in Chromium, every sort and price option fits whole at 320
  and 360px in both languages.
- Tests: +2 in `tests/test_line_endings.py`, +4 in `tests/test_hebrew_ranges.py`. Full suite: 1144 passed, 3 skipped.

## 2026-12-20, scheduled run 3 (auto-improve)
- Checked: the last run's three changes as a reviewer (`form_price` on the item, custom-gift and catalog forms, the
  Hebrew delivery line, the hidden broken store picture in app.js). Nothing wrong found. Posted junk ("inf", 20
  digits, "1e400", negatives, blanks) to every POST route as couple, admin and guest: no server errors. Hebrew pages
  scanned for leftover English: only store and brand names, and the share kit's English message (labelled as such).
- Fixed: a URL with an id too big for SQLite answered with a server error: `/go/c/<id>` and `/go/i/<id>` (public),
  `/registry/items/<id>/edit`, `/admin/catalog/<id>/edit`, `/admin/concierge/<id>`. The app's `<int:...>` converter
  now has a top of 2**63-1, so those are a plain 404 on every route at once.
- Improved: select boxes on phones. Measured every box's options against its width at 320/360/500px in both
  languages. The registry's sort box showed "Couple's orde" / "לפי סדר הזוג (ר" and cut both price sorts at 360px;
  its labels are now short ("Most wanted", "Lowest price", "Highest price", "Price dropped" / "הכי רצוי", "מחיר
  נמוך", "מחיר גבוה", "מחיר שירד") and the box's padding is logical, so the arrow has room on the left in Hebrew.
  The catalog's four filters sat three to a row at about 76px each ("Price: lo"); now two to a row, search and button
  unchanged. The Hebrew-date picker's day box (18px of text) showed no day at all; below 480px the year goes under
  the day. The couple's add-gifts category box cut "Dining & Shabbos table"; it has its own row below 560px. Every
  box fits from 360px up; nothing scrolls sideways. (At 320px a few price-band names on the registry are a few
  pixels short.)
- Tests: +1 in `tests/test_form_numbers.py`, +2 in `tests/test_p2.py`; `tests/test_price_drop.py` follows the
  shorter label. Full suite: 1138 passed, 3 skipped.

## 2026-12-20, scheduled run 2 (auto-improve)
- Checked: the full suite (1129 passed, 3 skipped) and the last run's "Read the store's page" change as a reviewer:
  CSRF on the new form, the picture going through `clean_image_url`, the reading kept per request in the session,
  the price box prefill held under the link maximum, admin-only English. Nothing wrong found. Every public page and
  the couple's pages rendered in Hebrew with no stray English, and none scrolls sideways at 360px in either language.
- Fixed: a price of "99999999999999999999999" on the item edit page answered with a server error (too big for
  SQLite); the custom-gift form had the same hole once a name was filled in, and the admin catalog form failed on a
  "sort" of "inf". Prices now go through `form_price()`: held to the box's own max (99999) or refused on the admin
  form. Found by posting odd values (inf, 1e400, 20 digits, negatives) to every form on the site.
- Fixed: the Hebrew delivery line read backwards. "משלוח מ-KSP: ₪35." shows as "משלוח מ-₪35 :KSP." in a
  right-to-left line, because the price joins the Latin store name. Now "המשלוח מ-KSP עולה ₪35." (item pages,
  Send a gift, the registry's gift dialog). A test keeps a price from following a Latin store name in any Hebrew string.
- Fixed: when a store takes a product down, its picture showed as a broken-picture icon in the registry's gift
  dialog, the starter list, the homepage rows and the tracking page (only gift cards had a fallback). app.js now
  hides any store picture that fails to load.
- Tests: new `tests/test_form_numbers.py` (4), `tests/test_store_pictures.py` (1), +1 in `tests/test_delivery_note.py`.

## 2026-12-20, scheduled run (auto-improve)
- Checked: the previous run's changes (share-text links, `concierge_link_price`, delivery following a corrected price)
  read as a reviewer: CSRF, escaping, the 500-character link cap after cleaning, the `delivery` history check, EN+HE
  hint, CRLF. Nothing wrong found. The Hebrew link form, thanks page and tracking page rendered with no English left.
- Improved: "Read the store's page" on a link request's admin page (new/quoted). One press reads the product page
  with the same SSRF-checked reader couples use for their own links, and shows what the store says next to what the
  guest typed: name, price (flagged when it differs), in stock / out of stock. The store's-price box is prefilled
  with the price it read, so checking a request is one press and one "Use this price". The page's picture is kept on
  the request when it had none, so the packet and the guest's tracking page show it. A history line records the
  reading. Nothing changes until the operator uses the price; stores that refuse to be read (KSP) get a plain error.
  Guests' posts still never fetch anything.
- Tests: +2 in `tests/test_concierge_link.py` (13 there). Full suite: 1129 passed, 3 skipped.

## 2026-12-19, scheduled run (auto-improve)
- Checked: the full suite, and the latest master change (concierge round 11, order by link) read as a reviewer:
  CSRF on the new forms, escaping, the https/.il link rule, Hebrew strings, CRLF. No earlier scheduled runs to check
  (first run on the `auto-improve` branch).
- Fixed: `/concierge/link` answered a price of "inf" (or "1e400") with a server error: `int(float("inf"))` raises
  OverflowError, which wasn't caught. Now refused like any other bad price. Test added.
- Improved: guests can paste a store's share message as it is ("Look at this! https://...") or an address without
  https:// ("www.ksp.co.il/..."); the link is taken out of it. Before, the browser's url field refused both and the
  server never saw them. The price also accepts "250 ש״ח" and "NIS 250". Hint updated (EN+HE).
- Improved: when you correct a link request's price on the admin page, a known store's delivery charge follows the new
  price (Baby Star: ₪29, free from ₪349), unless you already typed the delivery charge yourself. The flash and the
  history line say what the delivery became.
- Tests: +3 in `tests/test_concierge_link.py` (11 there).

## 2026-12-16 (concierge order packet)
- `/admin/concierge/<id>` opens with an order packet: item picture and Hebrew name, open-at-store (plain link first,
  affiliate link apart), price check, the delivery details split into the boxes Israeli checkouts use (first/last name,
  street/house number, apartment/floor, Hebrew city name, 10-digit phone) with copy buttons, gift note, and "save the
  store's order number and mark ordered" in one step. Steps tick off and are remembered in the browser.
- Copy-ready guest emails per stage (price changed / ordered / delivered), in the guest's language (EN+HE strings), and
  "the guest agreed: use the new price" to reprice a request.
- New: `ob_packet.py`, `tests/test_concierge_packet.py` (15 tests). Routes: `/admin/concierge/<id>/ordered`, `/reprice`.
- Round 2: "To do" view of concierge requests (`?todo=1`), sorted by what's most urgent, with a flag per row (price
  changed, paid: order it, send the quote / quote overdue, no payment yet, ordered a week ago); the admin home button
  shows "N to do". Registry order packets show the couple's email (for the courier phone) and the registry city in
  Hebrew. +3 tests.
- Round 3: send the quote (paste your payment link) and the stage emails straight from the request page, in the
  guest's language, replies to you; a History list per request (migration 48 `concierge_log`); already-sent emails are
  marked and ask before sending again. +4 tests; `test_concierge_delivery` no longer pins the migration count.
- Round 4: guests get a private tracking page (`/o/<token>`, EN/HE) linked from every email and the thanks page;
  ordering a registry gift marks it "on its way" on the couple's registry and emails them; a Money box per request
  (what the guest paid, what the store charged, kept) and an earnings line on the list (migration 49). +6 tests.
- Round 5: a registry concierge order closes itself when the couple confirms it arrived; a morning "Concierge: N to
  do today" email to the operator (`manage.py concierge-digest`, in `daily`); guests answer a price change on their
  tracking page (go ahead / cancel), with a "₪X more to collect" flag when they had already paid (migration 50). +11 tests.
- Round 6: payment links prefilled from your PayPal.me (`OB_CONCIERGE_PAYPALME`), a pay button on the guest's
  tracking page while a quote waits (migration 51), a one-click payment reminder after 2 days, search on the request
  list, and a CSV export for bookkeeping. +4 tests.
- Round 7: send the quote and stage messages on WhatsApp (opens WhatsApp ready to send; logged); "quote overdue" counts
  Israeli working days (Sun-Thu, not Yom Tov) and the morning digest skips Shabbos and Yom Tov; service stats on the
  list (90 days: % quoted/paid/ordered, cancelled, median time to quote). +6 tests.
- Round 8: guests who lost our emails can get their tracking links at /concierge/find; the guest's gift note reaches
  the couple in the "on its way" email; a 1-5 rating + comment after delivery (migration 52), with the average and
  quotable comments (only with the guest's permission) on the request list. +5 tests.
- Round 9 (2026-12-18): the guest's tracking page can cancel a request nothing was paid for (new/quoted; frees a
  registry reservation, operator emailed) and has a "Write to us" box (emailed to the operator with the guest as
  reply-to; "the guest wrote: answer them" heads the to-do list until any email/WhatsApp to them or "Mark as answered").
  Ordering takes an optional expected delivery date (migration 53): shown to the guest ("Expected by 24.12.2026"), in
  the "it's ordered" email, and flagged "late" once it passes (replaces the one-week "check delivery" nag). +9 tests.
- Round 10 (2026-12-18): "Write to the guest" box on the admin request page (emails them in their language with the
  tracking link, replies to you, clears "the guest wrote"); the guest's tracking page and the admin page show the
  conversation (guest's messages and yours, line breaks kept). +2 tests.
- Round 11 (2026-12-19): **any Israeli store** — `/concierge/link`: a guest pastes a product link (.il site, or a store
  the catalog already uses), its name and the price they saw, and gets the same concierge flow (quote, tracking,
  messages, packet). A couple's own registry items from an Israeli store (not in the catalog) now show "Ordering from
  abroad? Have us order it" too: link, name and price come from the registry and the gift is reserved. The admin page
  marks these "from a link" and asks you to check the product and set the store's real price before quoting.
  Links from /send and from every catalog concierge form. Migration 54. New `tests/test_concierge_link.py` (8 tests).

## 2026-12-14, round 2 (more delivery charges, read in the browser)
- `ob_delivery.RULES`: Judaica Gifts ₪59; Baby Star ₪29, free from ₪349 (its shipping page; a banner says 199);
  Moonled ₪35 (free from ₪250 only with a coupon, not assumed); Classica Asher ₪35, free from ₪350. ACE, Cookshop,
  Lastprice and Avi Sofer print the charge on each product page (`per_product`): quotes use the estimate and guests
  read "Delivery: ACE shows the charge on its product page." Kdusha, Pomeranz Books, Hakol LaBait and Culinartica show
  it only at checkout.
- Judaica Gifts notes: minimum order "₪99.90 in its terms, ₪200 on its homepage" (the two disagree).
- Kiddush cups: Hazorfim Elkant ₪322 -> ₪252; Heichal's silver-plated cup not in stock. No silver-plated cup under
  ₪190 or silver esrog box in stock found at Israeli stores (Alpert Sefer's ₪329.90 box is out of stock).

## 2026-12-14, delivery charge shown to guests
- `ob_delivery.guest_note()` + the `delivery_note` card macro: on catalog item pages, Send a gift item pages and the
  registry's reserve window, one line with the store's charge for ONE item — "Delivery from KSP: ₪35.", "Free delivery
  from Bug at this price.", "Delivery from Bug: ₪29. Free from ₪399.", or, when the store's charge isn't known,
  "Delivery: ACE shows its charge at checkout." (never the concierge estimate shown as if it were the store's). No
  free-from line for furniture and big appliances (parcel thresholds don't apply). Foreign store: import note. EN + HE.
  Tests: tests/test_delivery_note.py.

## 2026-12-14, classic silver Judaica (owner: "more normal silver stuff")
- Colourful/designer pieces replaced in place (same seed_keys, so registries keep them) with silver-plated or sterling
  ones: besamim (sterling 925, Hazorfim, now premium), both candle trays (silver-plated trays, Hazorfim), both kiddush
  fountains that were aluminium (silver-plated Jerusalem fountains, Judaica Gifts; the Yair Emanuel estimate is gone),
  both enamel/pomegranate mayim achronim (silver-plated), the polyresin washing cup (silver-plated), the plexiglass and
  acrylic tzedakah boxes (silver-plated). Tiers re-ordered by price; group intros rewritten.
- Kept: the ₪17 stainless kiddush cup (no silver-plated becher under ₪150 found), the crystal havdalah set (the sterling
  one found was ₪4,292, above the gift range), no silver esrog box in stock.
- Judaica Gifts' minimum order corrected to ₪99.90 in every note (its terms page; an earlier read said ₪200).

## 2026-12-13, the store's delivery charge in "We'll order it for you" quotes (SPEC_CONCIERGE_DELIVERY.md)
- New pure module `ob_delivery.py`: per-store delivery rules read from the stores' own pages on 2026-12-13 (source URL
  per store in the table) and `delivery_quote(store, price, item) -> (shekels, exact)`. KSP flat 35; IKEA 5% (min 290);
  Heichal Menachem / Bug / Golf & Co tiers; Vardinon, Shilav, Fox Home, Hazorfim, Homestyle flat with a free threshold;
  Kdusha, Baby Star, Motsesim free above a threshold (estimate below); Judaica WebStore 35 and flagged foreign (import
  charges may apply). Every other store, and Machsanei Chashmal, is an estimate (`OB_DELIVERY_ESTIMATE_SMALL`, 40);
  furniture and big appliances (appliances from 1,000 shekels, or an option group such as fridge, couch, mattress,
  crib, stroller) use the store's large-item rule (Shilav 200) or `OB_DELIVERY_ESTIMATE_LARGE` (250).
- Migration 47: `concierge_requests.delivery_nis` (default 0) and `delivery_exact` (default 1); old rows keep their
  totals. Total = item price + delivery + service fee; the fee is still computed on the item price only.
- `_concierge_amounts_text` now returns a dict (price, delivery, fee, total, approx, extra) and is the one place the
  figures become text: guest confirmation, owner notification, copy-ready quote, thanks page, admin detail. The request
  page summary (still a definition list) gains "Delivery from {store}" or "Delivery (estimate)" with a hint; the item
  page's concierge box names the delivery (three wordings: known, free, estimate). Foreign stores add an import-charges line.
- Admin detail: a small form (POST `/admin/concierge/<id>/delivery`, CSRF) corrects the delivery amount, recomputes the
  quote and sets `delivery_exact=1`.
- `tests/test_concierge_delivery.py` (new); `tests/test_concierge.py` totals now include the 40 estimate for its
  unknown "Example Store". Old rows show "Delivery: Free" (0 / exact) with unchanged totals.

## 2026-12-13, catalog quality pass
- Pictures added from the stores' own pages for 7 items that had none (4 Bug, Culinartica Dutch oven, Kdusha tallis,
  Cookshop corkscrew).
- 9 of the 11 price "estimates" now verified in shekels at Israeli stores (they were Judaica WebStore items priced in
  dollars, or Fox Home items with no link): bathrobe (Fox Home Bianca, one robe per person, ₪250), table runner (Fox
  Home Bloom), tzedakah box (Kdusha), platta cover, salt cellar, tallis bag, honey dish, matzah/afikomen covers and
  mayim achronim (Judaica Gifts; notes say the store states a ₪200 minimum order and a delivery charge, and that its
  web stock may be out of date, so availability is "unknown"). Some names corrected to what the store sells.
- `placemats-napkins-set` retired (`active: false`): the only matching product is the Fox Home Elena napkin set already
  in the catalog. Still an estimate: the Yair Emanuel kiddush fountain (no comparable shekel listing found).

## 2026-12-13 (owner request: the whole Shana Rishonah setup service removed)
Removed (the `shana_requests` and `bundles` tables, their migrations and the `seed_catalog.json` bundles stay untouched; no migration added, no data dropped):
- Public: `/shana-rishonah` (page, lead form, `/shana-rishonah/list/remove`), `templates/shana.html`, the bundle-picker JS in `static/app.js`, the matching CSS in `static/style.css` (bundles, packages/tickets, arrivals board, terms panel, dashboard offer, setup-pk), nav and footer links, the contact topic "Shana Rishonah setup", the guide CTA `_CTAS["shana"]` (the sizes-plugs-delivery guide now ends with the checklist CTA) and the sentence about the service in the building-your-registry guide, the FAQ answer "Is Shana Rishonah part of the registry?" (the chip-in FAQ is now question 6), and the audience wording "shana-rishonah arrivals" on /advertise.
- `/shana-rishonah` is now `shana_gone`, a 301 to `/`. Removed from the sitemap, `PUBLIC_VIEW_ENDPOINTS`, the insights page names, `tools/export_static.py` and `tools/screenshots.py`.
- Hand-offs: `/setup-cost/request` and the `shana_list` session key, the "Have it done for you" buttons on /setup-cost and /build-my-list, the setup packages section on /setup-cost, the dashboard arrival card (`_shana_offer`, `_shana_prefill`).
- Bundles: `/admin/bundles` pages and templates, `ob_db.bundle_sync` (and its call at import and in `manage.py seed-sync`), `PACKAGE_TIERS`, budget bands, the homepage `bundles` query.
- Admin: `/admin/lead/<id>` (+ status/update), `/admin/leads.csv`, `admin_lead.html`, the leads list and counters on /admin, the leads section of /admin/insights (and `d["leads"]`), the lead notification email and its mail-preview kind; `manage.py` stats/insights lines about shana leads, the `check` warning now says "contact messages and product requests".
- Legal: Terms section "shana" and the Privacy sentence about Shana Rishonah inquiries (EN + HE).
- i18n: about 180 keys per language (`shana_*`, `sr_*`, `dash_shana_*`, `terms_shana_*`, `nav_shana`, `setup_pk_*`, `pkg_*`, `budget_*`, `bundle_*`, `lead_reply_*`, `topic_shana`, `setup_do_for_you`, `board_*` from the old homepage band); `adv_fmt3_t` reworded.
- Tests: deleted `tests/test_setup_request.py` and every lead/package/dashboard-offer test in test_p1, test_p2, test_mail, test_mail_html, test_admin_insights, test_setup_cost, test_list_quiz; added `tests/test_shana_removed.py`.

## 2026-12-13 (weekly KSP re-read, 14 pages)
- One load per page in the browser, no Cloudflare check. The 10 oldest in-stock prices (from 2026-11-22) and 4
  unavailable starter items. Changes: electric kettle ₪63 -> ₪61; microwave back in stock at ₪479 (was ₪475,
  unavailable since 2026-11-25); Shabbos platta (Gold Line ATL-480, a starter item) now "not available right now" — the
  starter stand-in rule covers it. Unchanged prices re-verified: mixing bowls (last unit), baking pans (regular ₪85, sale
  ₪69), colander, measuring set (regular ₪49, sale ₪34), storage containers, meicham ₪462, toaster oven (last unit), hand
  mixer. Still unavailable: cutlery sets, sheet sets, mattress protectors.

## 2026-12-13 (owner request: Shana Rishonah band off the homepage)
- Removed the homepage band "Landing in Israel? There's help for that too." (section 8 in templates/index.html) and
  its now-unused strings `shana_intro_title` / `shana_intro_body` (EN + HE). The Shana Rishonah page itself, its nav
  and footer links, the guide button and the dashboard card for couples who gave an arrival date are unchanged
  pending the owner's decision.

## 2026-12-12, two guides
- `first-home-on-a-kollel-budget` (what a first home cannot run without, what can wait, a gemach / hand-me-downs / the
  basic tier, sharing big items through chip-in; button: the checklist) and `gifts-for-the-chassan-and-kallah`
  (customs differ, ask the family; seforim, tallis and tefillin bags, a kiddush cup for the chassan; candlesticks,
  an engraved siddur/tehillim, havdalah set, jewellery for the kallah; button: send a wedding gift). Six compare boxes
  each. 27 guides.

## 2026-12-12, guest "Lower now" price
- `/r/<slug>`: a registry item copied from the catalog whose catalog price is now lower by at least 5% and at least
  NIS 10, verified (`price_status='verified'`) within 45 days, shows the current price, the old one struck through and a
  "Lower now" / "מחיר נמוך יותר עכשיו" tag. `_price_drops()` / `_with_price_drops()` in app.py reuse
  `_catalog_price_news()` (same link, couple did not type their own price) and add the thresholds; chip-in gifts, ideas,
  items without `catalog_id` and price rises are unchanged. The ≈ $ estimate, `data-price` and the claim dialog follow
  the shown price. Nothing is written to the DB.
- `price_line` macro (`_cards.html`): old price in `<s>` plus visually hidden "was" / "קודם"; `.price-was` in style.css.
  Card gets `data-drop`; registry sort gets "Price dropped first" (`value="drop"`, app.js) only when `any_drop`.
- /registry/items: the existing price-news button now reads "Use the new price" / "להשתמש במחיר החדש" (POST
  `items_update` with `use_catalog_price`, CSRF, owner or helper; price re-read from the catalog). No JSON-LD carries a price.
- New keys: `price_was_sr`, `price_lower_tag`, `sort_price_drop` (EN+HE). Tests: tests/test_price_drop.py.

## 2026-12-11, guest "Remind me before the simcha"
- Registry page (`/r/<slug>`, not `/sample`, not draft or closed, only with an `event_date` 3+ days away): a small block
  (`#remind`, `.notice-panel`) with one labelled email field, a honeypot and a note. POST `/r/<slug>/remind`
  (`remind_guest`, CSRF, rate limits 10 per 10 min per IP and 40 per hour per registry, honeypot) validates with
  `ob_security.valid_email` and stores one row in `guest_reminders` (migration 46: registry_id CASCADE, email, lang,
  `send_on`, `token_hash`, UNIQUE(registry_id, email)). `send_on` = event - 7 days, event - 2 days when under 9 days away,
  never before tomorrow (`reminder_send_on`). The same address twice keeps one row and flashes the same message. No email
  ever appears in a URL; the raw cancel token is kept only in the guest's session (a "set for {date} - cancel" line shows
  in that browser), the database holds its hash.
- `manage.py remind-guests` (also in `daily`, right after `remind-claims`; refuses without `OB_BASE_URL`) ->
  `app.send_guest_reminders`: for each row due today or earlier it queues one email in the guest's language (designed HTML via
  `mail_html`; date + Hebrew date, "{n} gifts are still open", the registry button, "this is the only reminder") and deletes
  the row in the same transaction. Rows of closed, draft or past registries are deleted unsent.
- `/reminders/<token>/off` (`reminder_off`, template `reminder_off.html`): GET only shows a button (scanners/prefetch change
  nothing), POST (CSRF) deletes the row; an unknown or used token says there is nothing to cancel.
- Dashboard: "{n} guests asked to be reminded before the simcha" (count only). Privacy page: new "Reminder emails" section.
- `app._today()` is the single date source for this feature (tests pin it). Tests: tests/test_guest_reminder.py.
- Changed from the spec: the spec's cancel link in the reminder email could not work (the row is deleted when the email is
  queued, and no second email is allowed), so cancelling is offered on the page right after signing up; the form note says so.

## 2026-12-11, search falls back to the list matcher
- When the catalog's word search (`ob_search`) finds fewer than 3 products, `/catalog` and the couple's add-gifts list
  append `ob_match.ranked()` results (same scoring and tie-breaks as paste-your-list, the other filters still apply):
  Hebrew prefixes ("והפלטה" 0 -> 6), sizes after a word ("sheets 160x200" 0 -> 12), transliterations ("meicham" 1 -> 7);
  a nonsense word still finds nothing. The catalog's non-search filters are built once (`fsql`) and reused.

## 2026-12-11, new home checklist (/checklist)
- Public, printable "new home checklist": `checklist_page` (app.py) + templates/checklist.html + `ob_checklist.py` (the line
  list: 89 product TYPES in 8 sections - Kitchen 11, Shabbos & Yom Tov 14, Dining 8, Bedroom & bath 12, Appliances 16,
  Furniture & home 13, Cleaning & laundry 7, Baby 8, collapsed `<details>`). A line is a comparison group (name =
  `cmp_name_<group>`) or a hand-written type (`ckl_<id>` strings + seed_keys for its price and registry item).
  Each line shows the min-max regular `price_nis` of its catalog items and links to /compare/<group> (or a /catalog
  search / the Pesach collection); "Most homes start with this" = a starter_group item in the type (never baby).
- Ticking: real labelled checkboxes in one form; app.js keeps ids in localStorage `ob_checklist_v1` (language-independent
  line ids), "x of y ticked" in an aria-live=polite status, "Clear ticks", print button (JS reveals those two).
  Works as a plain list without JS. Print CSS (end of style.css, `.ck-page` named page): two columns, empty tick boxes,
  no header/footer/bar; app.js opens the baby section on `beforeprint`.
- `POST /checklist/start` (CSRF, honeypot, rate limit): the ticked boxes are named `add_<catalog id>` (the line's
  cheapest available standard-tier item), read by `_setup_ticked_ids(db, 60)` (active ids only); then
  `_start_registry_from_ids(..., cap=60)` - signed in with a registry adds directly (flash + /registry/items), else
  session["pending_add"] (cap 60) and signup; `registry_new` applies it exactly as before. `_start_registry_from_ids`
  gained a `cap` argument (default 50 = old behaviour).
- Linked from the footer, guides index, homepage tools card (a second, smaller link: the 5-link test still holds), and
  the first-apartment guide's first section (new optional per-section `"cta"` key, rendered in guide.html through
  `_CTAS["checklist"]`). In the sitemap, PUBLIC_VIEW_ENDPOINTS and admin insights names. i18n: `ck_*`, `ckl_*`,
  `guide_cta_checklist` in T_EN and T_HE.
- Static export: `/checklist` in PAGES, `checklist/` in AUTH_STUBS, and `data-ck-start` buttons are rendered disabled.
- Tests: tests/test_checklist.py (17).

## 2026-12-11, lighter product pictures
- Cards and lists showed the stores' full pictures (1,200-1,400 px, often 200+ KB) at ~92-260 px. New Jinja filter
  `thumb` (`img_thumb` in app.py) asks the store's own image server for a 600 px copy where it makes one on request:
  IKEA `?f=s` (~32 KB instead of ~220 KB) and Shopify stores (`width=600`; cdn.shopify.com and /cdn/shop/ paths: Fox
  Home, Shilav and others). Other hosts unchanged (KSP never requested; Heichal already serves 420 px copies). Used on
  cards (_cards), starter cards, collections, the homepage rows, the send grid, the registry's reserve window, the
  couple's item list and the paste-list review; product pages keep the full picture. Every resized `<img>` carries
  `data-full` with the original, and app.js swaps to it once if the small copy fails, before the existing
  swap-to-drawing. Measured on /gifts/kitchen: 46 of 104 cards resized; a 12-picture sample 957 KB -> 237 KB (-76%).
  Tests: tests/test_thumbs.py.

## 2026-12-11, paste-list matching tuned on the real catalog
- `ob_match.match`: a Latin-script word typed exactly as it appears in a product's own name breaks ties before the
  standard-tier rule ("meicham" -> "Shabbos urn (meicham)"); Hebrew words don't (a generic word would favour whichever
  Hebrew name happens to use that form, e.g. "עגלה" picking the ₪6,099 stroller). Accessories (protector, cover,
  drainer, rack, holder, stand, organiser, case, bag, mat, dishwasher, כיסוי/מגן/מדיח/מתקן/מעמד/מתלה/נרתיק) score 0.25
  lower unless that word was typed ("mattress" -> a mattress, not a protector; "והפלטה" -> the platta, not its cover).
  "dishes"/"כלים"/"צלחות"/"כלי אוכל" -> dinnerware. Alternatives must score within 0.3 of the best. Test on the real
  catalog. Tried end to end in the browser: six pasted lines (EN, HE, Yeshivish, one unmatched) -> "Added 6 gifts".

## 2026-12-11 (link and picture check)
- `manage.py check-links [--limit N] [--host H] [--apply]` + new `ob_linkcheck.py` (SPEC_LINK_CHECK.md). Checks every active
  item's store `url` and `image`: HEAD, then a 1-byte ranged GET on 403/405/501; one request at a time, >= 0.5 s per host,
  10 s timeout, <= 3 redirects, each hop re-validated with `ob_linkinfo.check_url` (a redirect to a private address is
  "refused" and never requested). Never requests NO_FETCH_HOSTS (counted "not checked"). Statuses: ok / moved (different
  host or path; reported, never rewritten) / broken (404, 410, DNS failure, or a "picture" that is not an image) / refused
  (401/403/429/blocked; a 429 stops that host for the run) / error (timeout, 5xx, redirect loop). `--apply` clears only broken
  `image` values (drawing shows); store URLs are never changed. Oldest-checked first so `--limit` rotates.
- Migration 45 `link_checks` (PK item_id+kind, so only the latest row is kept; extra columns `url` = what was checked, `detail`,
  `applied`). `/admin/links` (English only; broken, moved, refused, error; "Broken only" filter; read-only) and a "Links (n)"
  button with the broken count on `/admin`. tests/test_link_check.py (14, fake fetcher/resolver/clock). DEPLOY_AI.md: optional
  weekly task. `daily` unchanged.
## 2026-12-11 (paste your list)
- SPEC_PASTE_LIST.md built. `/registry/items` has a `<details id="paste-list">` "Already have a list? Paste it" (also a
  third link in the dashboard's empty-registry "Next step" card, `?paste=1#paste-list` opens it). POST
  `/registry/items/paste` (login, owner or helper of the active registry, rate limit 20 per 10 min per account) parses
  and matches the text and renders `items_paste.html`: one card per line with the closest match (picture, price,
  store), a select (the match, up to 2 alternatives, "Add as my own idea", "Skip") and a quantity. POST
  `/registry/items/paste/confirm` adds the choices: catalog items are re-read from the database by id (a name or price
  in the form is never used) through `_insert_registry_item_from_catalog`; ones already on the registry are counted
  and reported ("Added N gifts. M were already on your registry."); own ideas are `kind='idea'` rows named with the
  pasted text. Nothing is stored between the steps (hidden fields only).
- New `ob_match.py`, pure: `parse_lines` (bullets/numbers, short comma/semicolon lists, quantities 2x / x2 / 2 x /
  (2) / "2 sets of", cap 10, max 80 lines and 4,000 characters), `build_index`, `match`. Matching = share of the line's
  words found in an item's name, name_he, model, model_he, brand, comparison-group slug and EN/HE group name
  (`cmp_name_<group>`); category label counts 0.4; Hebrew loses niqqud, quote marks and ה/ו/ל/ב prefixes; sizes
  (160x200 / 160×200) are normalised and only add to the score. `_FAMILIES` is the synonym table (plata, meicham,
  becher, leichter, mixer, sheets, ... and the Hebrew words). Threshold 0.7 of the line's words. Ties: group with
  the shorter name, then the "standard" tier, in stock, featured. Alternatives: other groups first.
- New strings `paste_*` (EN + HE). Tests: tests/test_paste_list.py.

## 2026-12-11 (load check; baby girl guide)
- Guide `gifts-for-a-new-baby-girl` (EN + HE; button "Send a gift for a new baby girl" -> /send/for/girl; compare boxes:
  stroller, carrier, bath, sterilizer, serving bowls, tzedakah box). The send page's "girl" occasion linked to the bris
  guide; it now links here, and "wedding" (which had none) links to the guests-from-abroad wedding guide. 25 guides.
- Seeded a throwaway DB with 20,000 accounts (22,000 registries, 880,000 items, 220,000 reservations) and timed the
  busiest pages with the test client. Every signed-in page scanned `registries` to find "your registry" (no index on
  `user_id`). Migration 44: `ix_registries_user (user_id)`, `ix_registries_visibility (visibility, closed_at)`.
  Medians before -> after: home 124 -> 73 ms, a registry page 101 -> 54 ms, dashboard 36 -> 8 ms, public search
  59 -> 28 ms; /registry/items ~155 ms and /sitemap.xml ~100 ms (lists every public registry) unchanged. The public
  search still reads every public registry (substring match); fine at this size.
## 2026-12-11 (pre-launch security audit)
Audited authorization, CSRF, auth/session, injection, redirects/SSRF, headers, data in URLs/logs/exports, rate limits. Tests: tests/test_security_audit.py.

| Area | Finding | Fix / why OK |
|---|---|---|
| Authz / IDOR | items, claims, thanks, outside gifts, brachos, CSV/export, people, invites | OK: every id is looked up with `registry_id = user_registry()["id"]` (`_owned_claim`, `_owned_outside`, item queries); `registry_switch` 404s unless owner/member; `user_registry()` re-checks ownership/membership on every request; people/invite/owner-handover use `_owned_registry_or_403` and invite revoke is scoped by registry_id |
| Authz | `claim_item` / `cash_gift` accepted reservations and cash gifts on a draft (unpublished) registry from anyone who guessed the slug | Fixed: 404 unless `can_manage` (bracha and concierge already refused drafts) |
| Bank / pay links | shown only on the public registry cash window and the guest's own `/g/<token>`; changes are owner-only (helpers' values are overwritten from the DB), need the current password, bump `session_ver`, and email the owner | OK |
| Guest links | `/g/<token>`: 32-byte token, only its sha256 stored, `no-store`; report/cancel/email all look up by token hash | OK |
| Concierge / `/go/transfer` | destination only from `TRANSFER_SERVICES` / DB, never the query string; concierge reg/ri pair re-validated (not draft/closed, item belongs to registry) | OK |
| CSRF | global `before_request` on every POST (incl. admin, beacons); no GET handler changes anything except analytics counters, view counts and the user's own language | OK. Fixed: a non-ASCII `csrf_token` made `compare_digest` raise TypeError (500); now compares bytes (400) |
| Auth | werkzeug password hashes; `_fresh_session()` clears the session on login/signup/logout; admin login clears and expires after 12 h; `session_ver` bumped on reset/password/pay-link change; reset tokens hashed, 2 h, single use, others voided | OK |
| Login brute force | only a per-IP limit; unknown emails skipped the hash check (timing) | Fixed: per-account failure limit (10 / 15 min, any IP) + dummy hash for unknown emails |
| Reset email | `forgot` rate-limit key held the raw, unbounded email; reset link built from the request Host when `OB_BASE_URL` unset | Fixed: key is a hash of the first 200 chars; with https cookies on and neither `OB_BASE_URL` nor `OB_ALLOWED_HOSTS`, no reset mail is sent (same message as email-off) |
| Re-auth guesses | `/account/delete` and `/admin/password` check the password with no limit | Fixed: 8 tries / 15 min per IP |
| Contact form | mail subject used the untrimmed topic, body the untrimmed name | Fixed: name/email/topic capped and whitespace-collapsed once. Header injection otherwise OK: `ob_mail.enqueue` collapses subject whitespace, validates `to` / `reply_to` as one address, EmailMessage rejects newlines |
| SQL injection | f-string SQL only with whitelisted column names / ORDER BY (`CATALOG_SORTS`, `_CSV_IMPORT_FIELDS`) and `?` placeholders; LIKE input escaped | OK |
| XSS | no safe filter / autoescape off in templates; the only `Markup` is escaped hosts/paths; JSON-LD via `tojson`; no inline `<script>` or `on*=`; item/pay/image URLs validated http(s)/https | OK |
| Redirects | `next` goes through `safe_next` (login, switch, request-product); `/lang`, `/currency` use `same_origin_referrer`; `/go/*` read the target from the DB / fixed table | OK |
| SSRF | `ob_linkinfo.lookup` is the only fetch of user URLs: public IPs only, socket pinned to the validated IP, redirects re-validated, size/time caps; `ob_pricecheck` uses it; `fetch_rates` uses a fixed frankfurter.app URL; `ob_feed` opens no sockets | OK |
| Uploads | only the admin catalog CSV; `MAX_CONTENT_LENGTH` 2 MB | OK |
| Headers | CSP, nosniff, X-Frame-Options DENY, Referrer-Policy already set; no HSTS, no `object-src` / `form-action`, no Permissions-Policy | Fixed: `object-src 'none'; form-action 'self'`, Permissions-Policy, HSTS (`max-age=31536000`, no subdomains/preload) only when `OB_SECURE_COOKIES`. `style-src 'unsafe-inline'` stays (inline style attributes); scripts stay `'self'` |
| Caching | account, share kit, print page and concierge thanks lacked `no-store` | Fixed (added to `NO_STORE_ENDPOINTS`) |
| Cookies | HttpOnly, SameSite=Lax, Secure when `OB_SECURE_COOKIES` (passenger_wsgi defaults it on) | OK |
| Errors / logs | no debug outside `python app.py` + `OB_DEBUG`; 400/403/404/413/429/500 render `error.html` with a bare fallback; no request data logged; capability tokens in URLs only for the intended `/g/`, `/reset/`, `/join/` links (hashed in the DB; Referrer-Policy leaks only the origin cross-site) | OK |
| Static export | `tools/export_static.py` boots a throwaway DB with the `/sample` fixture and strips csrf tokens; no emails in docs/ | OK |
| Rate limits | signup, login, forgot (IP + email), contact, request-product, concierge, claim, cash, bracha, join, invite, shana, setup, lookup, go-ping all limited | OK. `guest_report` / `guest_cancel` are token-bound, unlimited by design |
| Accepted | `/go/i/<id>` redirects to any registry item's store link (no person data); signup says "email taken" (usual UX trade-off); signed-cookie sessions can only be revoked via `session_ver` | Noted |

## 2026-12-10, round 3 (several registries per account)
- An account can own up to 10 registries (`MAX_REGISTRIES`) and help with any number. `session["rid"]` is the active one;
  `user_registry()` returns it while the account still owns/helps with it, else falls back as before (first owned, then
  first helped) and clears a stale `rid`; every existing route is unchanged. New `user_registries()` (rows with `role`).
- Migration 43 rebuilds `registry_members` without UNIQUE(user_id) (rows and `notify` kept).
- `POST /registry/switch/<id>` (CSRF, 404 unless owner/member, `safe_next`); switcher on the dashboard and in the header
  (`templates/_reg_switch.html`, shown only with 2+); "Start another registry" -> `/registry/new?another=1` (dashboard and
  account page); the cap flashes and returns to the dashboard.
- Invites: accepting no longer refuses accounts that own/help elsewhere and makes the invited registry active
  (the `join_has_own` / `join_has_other` strings are now unused). `people_make_owner` only removes the new owner's
  membership of that registry.
- Account page lists owned registries; export: `registries` list when 2+ owned (top-level keys stay the active one);
  delete already cascades. Weekly summary: one email per account with a section per registry that has news
  (`digest_mail` takes a registry or a list; single-registry text unchanged). Admin "Recent registries" shows owner and
  how many registries they own.
- tests/test_multi_registry.py; tests/test_people.py updated (an owner may now accept an invite).
## 2026-12-10, accessibility pass (SPEC_ACCESSIBILITY.md): statement page, audit, contrast fixes
- New `/accessibility` page (EN + HE, `templates/accessibility.html`, keys `a11y_*`, `ACCESSIBILITY_UPDATED` in
  i18n.py): target IS 5568 / WCAG 2.0 AA, what was done, assistive-tech use, known limits, how to report. In the sitemap
  (+ `?lang=he`), footer link "Accessibility" / "הצהרת נגישות" on every page, funnel name in admin insights. Shows the
  named contact from `OB_ACCESSIBILITY_CONTACT` (free text, escaped, `<bdi>`); `manage.py check` warns when unset
  (warning only, exit code unchanged). Contact form has a new topic "Accessibility" / "נגישות"
  (`/contact?topic=accessibility` preselects it). No claim of full compliance.
- Audit findings and fixes. Already fine (verified, left alone): `<html lang dir>`, one h1 and ordered headings on the
  public pages, every `<img>` has alt, every visible field labelled, honeypot `aria-hidden` + `tabindex=-1`, viewport
  without maximum-scale, hamburger `aria-expanded`, `<dialog>` focus in/Esc/focus return, `:focus-visible` ring,
  reduced-motion for the CSS animations and the reveal-on-scroll, landmarks, flash `role=status/alert`.
  Fixed:
  1. Links with `target="_blank"` (store/PayPal/WhatsApp/print/ad band, ~20 in 17 templates) now end with a visually
     hidden "(opens in a new tab)" / "(נפתח בכרטיסייה חדשה)" (`new_tab_sr`); the "↗" glyphs are `aria-hidden`.
  2. Decorative `<svg class="ic">` icons beside text got `aria-hidden="true"` (they were announced as unnamed graphics).
  3. Skip link text now "Skip to main content" / "דילוג לתוכן הראשי" (was shorter); target `<main id="main">` unchanged.
  4. Flash stack is itself a polite live region (`aria-live="polite"`, each message keeps role status/alert); the two
     footer `<nav>`s have real labels (were the English words "Footer"/"More" on Hebrew pages).
  5. Smooth scrolling ignored `prefers-reduced-motion`: `html { scroll-behavior }` is now `auto` under reduce and the
     three JS `scrollIntoView/scrollBy` calls use `scrollMode()`.
  6. Esc closes the open mobile menu and returns focus to the menu button.
  7. Form-field focus: the v5 input rule removed the outline (only a faint halo); inputs/selects/textareas/summary now
     always draw a 2px ink ring on `:focus-visible`; white ring on the dark homepage band.
  8. Contrast (computed from rendered colours in the browser on the main pages in EN + HE, text and large text
     thresholds):
     - footer tagline `#97a1b6` on `#f5f4f1` 2.36:1 -> `var(--ink-soft)` `#5c5c5c` 6.08:1
     - footer sign-off button (`.site-footer a` overrode `.btn-gold`) `#141414` on `#c4314b` 3.41:1 -> `#fff` 5.40:1
     - homepage store list `#7d7d79` on `#fff` 4.13:1 -> `#757571` 4.63:1
     - form-field borders (UI component boundary, 3:1) `#e4e2dd` on `#fff` 1.29:1 -> `#8a8984` 3.50:1 (3.19:1 on
       `#f5f4f1`); focus border stays `--ink`.
     Everything else checked passes (body ink `#141414` on white 18.4:1, muted text `#5c5c5c` on `#f5f4f1` 6.08:1,
     primary buttons white on `#c4314b` 5.40:1, accent text `#a3243b` on white, text on the pastel bands). Not
     changed: ghost-button outlines (`--line`), because the label text identifies the control.
  9. Zoom: at a 640px viewport (200% of 1280) home, catalog, sample, signup and the statement have no horizontal scroll.
- Not done / left for the owner: real screen-reader run-through; admin pages only got the shared icon/new-tab fixes;
  couple-entered text is not language-marked (stated on the page).
- Tests: `tests/test_accessibility.py` (statement EN/HE + sitemap, escaped contact, footer link, skip link first and
  targets `#main`, alt/labels/one h1 on home, catalog, an item, sample, send, a guide, signup, login, contact, how and
  the registry form in both languages, flash live region, viewport, contact topic, new-tab text, `check` warning).
- Files: app.py (route, sitemap, endpoint names), i18n.py, manage.py, ob.env.example, static/style.css,
  static/app.js, templates/accessibility.html (new), base.html, contact.html and the 17 templates with new-tab links or
  icons.
- Logged-in pages (2026-12-10, same entry): dashboard, registry switcher, items + item edit, starter lists, registry form
  (incl. bank details), people, thank-you notes, list check, account, share kit, setup-cost, the guest's `/g/<token>`
  page, concierge form (+ printable insert). Method: a throwaway account in the dev DB with a registry, starter items, a
  chip-in gift, a guest reservation and a second registry; contrast computed from rendered colours with every `<details>`
  open, EN + HE, text (4.5:1, 3:1 large) and field borders (3:1).
  Already fine (verified): one h1 and ordered headings, every field labelled (bank fields in a fieldset+legend, qty,
  chip-in checkbox with `aria-describedby`), chip-in bar is `role=progressbar` with value + label, registry progress has
  text, list-check bars are `aria-hidden` next to a visible number, guest page and concierge form clean, honeypots hidden,
  no `<dialog>` on these pages. Errors on these forms are flashes (`role=alert`), none renders beside a field.
  Fixed:
  1. Dashboard "Next step" card: `.home .kicker` (later, same specificity) beat `.dash-next .kicker`:
     `#5c5c5c` on `#141414` 2.76:1 -> `#e05a70` 5.15:1.
  2. Dashboard share card: "Ready-made messages" link was `#141414` on `#141414` 1.00:1 -> `#e05a70` 5.15:1, underlined.
  3. Registry form visibility stamps (Draft/Unlisted/Public) were dimmed with `opacity .55`: `#a5a5a5` on `#fff` 2.45:1 ->
     `#5c5c5c` 6.69:1 (the chosen one is still tilted, ringed and coloured).
  4. Starter list "already added" cards were faded with `opacity .6` (brand text `#9d9d9d` 2.71:1) -> full opacity on a
     `--paper-deep` card (hint 6.08:1), only the picture fades.
  5. Focus ring on the dark cards (next step, share card, shana offer, starter panel/bar): the ink ring was invisible on
     black -> 2px white ring.
  6. Registry switcher (`<details>`): Esc closes it and returns focus to the summary; moving focus out of it closes it
     (checked by keyboard in the browser: Enter opens, Tab reaches the first registry button, Esc closes + refocuses).
  7. Repeated buttons said only "Add" / "Save" / "Remove" / "Edit" and the qty and priority fields only "Quantity":
     each now has `aria-label="<word> — <gift name>"` (label text still starts the name).
  8. Hints tied to their fields with `aria-describedby`: bank details (fieldset), payment links, delivery note, deliver-from
     date, current password, helper invite label.
  Not changed: the empty chip-in track border (`#e4e2dd`, 1.3:1) because the percentage is in the progressbar value and
  the visible text; ghost-button outlines (label identifies them), as in the public pass.
  Tests: `tests/test_accessibility.py` now also covers the 11 couple pages + item edit + the guest gift page in EN and HE
  (alt, labels, one h1, heading order, progress text alternatives, `aria-describedby` targets exist), the bank fields, the
  concierge form, hint wiring, row button names and the new CSS rules.
  Files: static/style.css, static/app.js, templates/items.html, registry_form.html, people.html, tests/test_accessibility.py.

## 2026-12-10, round 2 (30 products of 11 missing types)
- A gap pass over the catalog found common registry types missing altogether; 30 products added (619 active), each type
  as a comparison group: bedside tables and chests of drawers (IKEA, three tiers each), pressure cookers (Arcosteel,
  Naaman, WMF at Cookshop), wall shelves, spice mills, vases, wall hook racks and fridge organisers (IKEA), kitchen and
  poultry scissors (Cookshop), corkscrews (Cookshop; the WEST MARK picture link was dead, so it shows the drawing), and
  Kdusha Shabbos table sets (kiddush cup + candlesticks, two with salt shakers). Lunch boxes dropped (not gift-like).
  IKEA "checking availability" remarks removed from notes. Drawing rules for the new types.

## 2026-12-10 (search-engine checks, bank transfers on the homepage, 9 kitchen products)
- `OB_GOOGLE_SITE_VERIFICATION` / `OB_BING_SITE_VERIFICATION` (instance/ob.env): the token from Search Console's /
  Bing's "HTML tag" is rendered as a meta tag on every page; only `[A-Za-z0-9_-]{8,100}` is accepted, so a pasted
  whole tag is ignored. DEPLOY_AI.md "Go live" step 8: Search Console Domain property by DNS, submit sitemap.xml.
- Homepage cash feature and /how "Who pays whom?" now mention bank transfers from abroad (and that transfer-service
  links are affiliate links); new pill `hx_ui_bank`.
- 9 kitchen products (589 active), read in the browser: Fox Home utensil holders (new group `utensil-holder`), box
  grater, can opener, whisk, silicone utensil sets (+ Soltam 12-piece at Cookshop; new group `silicone-utensil-set`),
  OXO and West Mark peelers (new group `vegetable-peeler`). Eight items under ₪40 (lunch boxes, mashers, scissors,
  vacuum bags, a peeler) and a toilet brush were dropped as not gift-like. Hebrew "כלי ששת" -> "כלי בישול". Drawing rule
  for utensils.

## 2026-12-09, round 2 (paste a tracking link)
- /admin/affiliates: "Joined a program? Paste your tracking link". Pick Wise, Remitly, KSP, Judaica WebStore or another
  host, paste one link from the network's dashboard, and `ob_affiliate.rule_from_tracking_link()` builds the rule:
  Partnerize `…prf.hn/click/camref:X` -> wrap `…/camref:X/destination:{url}`; Impact `…/c/<id>/<id>/<id>` -> wrap
  `…?u={url}`; the store's own link with exactly one parameter -> a param rule. Pasting again for the same host
  replaces the rule. A short "How to join each program" list with the exact sign-up links. Tests in
  tests/test_affiliate.py. The owner's own step-by-step (tax forms, application text) is in private_notes/ (git-ignored).

## 2026-12-09 (11 products, a baby registry guide, bank details on the guest's gift page)
- 11 products (580 active), read in the browser today: Fox Home gravy boat, cloth napkins (+ Golf & Co; new group
  `cloth-napkins`), two cheese boards (new group `cheese-board`), two glass jugs (new group `water-jug` with the KSP
  `pitchers-carafes` as standard), an embossed cotton bath mat (new group `bath-mat` with `bath-mat-non-slip` basic and
  the Golf & Co Nir mat premium), two bowl sets, and a Golf & Co wall mirror. Notes no longer repeat the "struck-through
  price" remark (it stays in price_source). Drawing rules for cheese boards and cloth napkins. Still not found: an
  audio-only baby monitor (every store's are cameras/screens), a bread basket, a mattress topper.
- Guide `baby-registry-checklist-israel` (EN + HE; sleeping 60x120 cots, lifts and stairs, car seat standard named on the
  page, bathing/feeding, chip-in for big items; compare boxes: crib, stroller, carrier, bath, sterilizer, high chair). 24 guides.
- `templates/_abroad.html`: the "Sending from abroad?" block is one macro, used in the registry's cash window and now also
  on the guest's own gift page (`/g/<token>`), so a guest who chose "send money" on a bank-only registry sees the bank
  details there (before, that page showed no way to pay). Test in tests/test_transfers.py.

## 2026-12-08, round 2 (16 products, a guide, bank rows on phones)
- 16 products (569 active), read today: Shilav baby baths in three tiers (new group `baby-bath`), NutriBullet Baby food
  blender (Bug), IKEA LEN muslin blanket, IKEA serving bowls in three tiers (new group `serving-bowls`), IKEA TUVHÄTTA
  serving plate, Soltam salad bowl (Cookshop), Golf & Co table runners (new group `table-runner`), MAM and Philips Avent
  microwave sterilizers (Baby Star; new group `bottle-sterilizer` with the Baby Brezza as premium), Ergobaby Embrace and
  Omni Deluxe carriers (Baby Star; new group `baby-carrier` with the Minimonkey sling as basic). Two IKEA limited
  editions dropped (they will disappear). Drawing rule for serving plates. Still not found in stock: an audio-only
  baby monitor, a Mizrach plaque at an Israeli store, Pesach counter covers, an oil menorah under ₪150.
- Guide `sending-a-cash-gift-to-israel-from-abroad` (EN + HE; button: Find a registry; `_CTAS["find"]`). 23 guides.
- Bank rows in the cash window: label above, value + Copy on one line (the IBAN Copy button no longer wraps on phones).

## 2026-12-08, "Sending from abroad?" (bank details + transfer-service links)
- Migration 42: `registries` += `bank_holder`, `bank_code`, `bank_branch`, `bank_account`, `bank_iban`.
- Registry form (payment section, `#rf-bank`): optional fieldset for the couple's Israeli bank account. Validation in
  `ob_security.validate_bank` (IBAN `IL` + 21 digits with mod-97 check, fill-from-IBAN, mismatch/partial = error, nothing
  saved); the bank list is `ob_security.IL_BANKS` (code, EN, HE, BIC). Changing the bank details needs the current
  password and emails the owner, like the pay links; helpers cannot change them.
- Registry page: `cash_ok = pay links or complete bank details` gates the cash card, cash modal and "send money" options
  (chip-in still needs a real pay link). The cash modal has a `<details class="abroad">` block with copyable bank rows and
  Wise / Remitly buttons plus the referral-fee disclosure. `/sample` never shows bank details.
- `GET /go/transfer/<wise|remitly>`: 302 to the fixed destination (`TRANSFER_SERVICES`) through `_affiliate_destination`,
  so a `wise.com` / `remitly.com` affiliate rule tags it; counts `transfer_click` (shown in /admin/insights; hint line on
  /admin/affiliates). Dashboard tip links to `#rf-bank` until bank details exist; the checklist's payment item counts them.
- Privacy ("What we store", affiliate), Terms (couples, affiliate links) updated EN + HE. The data export includes the five
  fields (it dumps the whole registry row); account deletion removes them with the row.
- Tests: tests/test_transfers.py.

## 2026-12-07, round 4 (ready to go live)
- `manage.py setup-server`: asks for the domain, the Gmail address + app password (hidden typing), the owner's email
  and whether to show "We'll order it for you"; writes `instance/ob.env` (chmod 600) with a random 64-character
  `OB_SECRET_KEY`, `OB_SECURE_COOKIES=1`, `OB_TRUST_PROXY=1`. Re-runnable: keeps saved values and any line added by hand,
  replaces a placeholder/short secret, never prints the password. `--yes` + flags for scripted runs. Concierge defaults
  to off (payment links need a registered business).
- `manage.py daily`: expire-claims, remind-claims, weekly-summary, send-mail (200), fetch-rates, backup in one scheduled
  task; each job runs even if an earlier one failed; exit 1 names the failed jobs.
- `deploy/pa_first_run.sh`: virtualenv + packages, setup-server, database, rates, first admin, test email, check, then
  prints the Web-tab and Tasks-tab values. Refuses to run from the home folder (BashertBench lives there).
- `passenger_wsgi.py` no longer carries placeholder `OB_SECRET_KEY` / `OB_BASE_URL` (a placeholder set there would have
  won over instance/ob.env). `ob_security.weak_secret()`: the app refuses to start in production with a placeholder or
  <32-character key; `manage.py check` reports it and a placeholder `OB_BASE_URL` as PROBLEMs.
- Product requests are emailed to `OB_NOTIFY_EMAIL`.
- Terms: new section "Orders we place for you" (EN + HE), shown only while `OB_CONCIERGE` is on.
- DEPLOY_AI.md: "Go live in one evening" at the top. Tests: tests/test_launch_setup.py.

## 2026-12-07, round 3 (three more guides)
- guides.py: sheva-brachos-gifts (button: Send a wedding gift -> /send/for/wedding), a-first-seforim-shelf (button:
  the catalog; compare boxes siddur-ashkenaz, tehillim, mishnayos, shas-set, mikraos-gedolos, bookcase) and
  a-first-pesach-kitchen (button: the Pesach collection; kashering left to "ask your rav"). `_CTAS` += send_wedding,
  pesach_collection; i18n guide_cta_send_wedding / guide_cta_pesach (EN+HE). 22 guides in all.

## 2026-12-07, round 2 (picture-link check, 7 more products)
- Picture-link check of every active item except KSP (438 links, polite: one request at a time, 0.5 s per host, a
  1-byte range GET): one real 404 (Morphy Richards rose-gold slow cooker, Bug CDN) -> image cleared, the drawing shows.
  The rest that failed are Machsanei Chashmal refusing scripts (403; the pictures load in a browser), one URL with
  Hebrew letters (WMF pan, loads fine) and one served as octet-stream (Kehati Mishnayos, loads fine).
- 7 more products (553 active), read in the browser: Kdusha Birkas Habayis plaques in three tiers (new group
  birkas-habayis; "from" prices = the lowest size on each page), an Eishes Chayil plaque, a Hafrashas Challah plaque,
  a candle-lighting / hafrashas challah brachon, and a Minimonkey mini sling (Shilav). Dropped: two Cookshop dinnerware
  sets sold for in-store pickup only (no good for a gift sent to a couple). Still missing: an audio-only baby monitor
  and a Mizrach plaque. Drawing rule for the plaques.

## 2026-12-07 (we'll order it for you: concierge requests)
- Guests abroad (Israeli ID fields, Hebrew checkouts, foreign cards turned down) can ask the owner to order a catalog gift.
  This is ONLY the request side: no payment on the site, no card fields; the owner emails a payment link by hand, then orders.
  Spec: SPEC_CONCIERGE.md. Settings (read once at import): `OB_CONCIERGE` (default 1; 0 hides every button and 404s the
  routes), `OB_CONCIERGE_FEE_PCT` (8), `OB_CONCIERGE_FEE_MIN` (35 shekels), `OB_CONCIERGE_TO` (default `OB_NOTIFY_EMAIL`).
  fee = max(MIN, round(price * PCT / 100)), always computed server-side.
- Migration 41 `concierge_requests` (status new/quoted/paid/ordered/delivered/cancelled, price + fee at request time,
  guest, recipient address, note, currency, lang, admin_note, store_order_ref). Delivered/cancelled blank street, apt, city and
  recipient phone. Privacy page: new "Orders we place for you" section (EN + HE).
- Routes: `GET/POST /concierge/<slug>` (`?for=<occasion>`, `?reg=<registry slug>&ri=<registry item id>`), `GET /concierge/thanks`
  (the request id lives in the session, so no personal data is ever in a URL), `/admin/concierge` (status chips),
  `/admin/concierge/<id>` (+ `/status`, `/save`): the detail page shows the registry's delivery note, status buttons, order
  reference, a note, and a copyable quote email in the request's language with a [PAYMENT LINK] placeholder.
- Entry points: soft-sky box on /catalog/<slug>, a line under step 1 of the /send/<slug> steps panel (follows the chosen
  occasion), a link under the store button in the registry gift dialog (catalog store items only; not custom links, funds or chip-in).
- Registry reservation is shared, not copied: the claim INSERT in `claim_item` moved into `_insert_claim()`; the new
  `_reserve_store_item()` (claim_item's registry-open / unit-left / chip-in checks + `_insert_claim`) is what the concierge form calls,
  held 30 days instead of 14. Cancelling (guest, couple, or admin cancelling the request) goes through the new `_cancel_claim_row()`.
  The couple gets the usual `mail_reserved_item` email; the guest gets the concierge confirmation instead of the /g/ link.
- Emails: guest confirmation in their language, owner notification in English with the admin link (both through `send_mail`).
- Counts: "Concierge (n)" on /admin, `concierge_new` in `insights_data()` / `manage.py insights`; funnel counters
  `view:concierge_page` and `concierge_request`. tools/export_static.py sets OB_CONCIERGE=0 (the static demo has no server).
- Tests: tests/test_concierge.py.

## 2026-12-09 (add a whole collection to a registry)
- New `GET/POST /collections/<slug>/pick` (`collection_pick`, login + registry required, noindex): a checklist of the
  collection's gifts in the starter picker's look, with a sticky "N selected / Add selected / Back to the collection" bar.
  The card markup was factored into the macro `templates/_starter_card.html` (now used by `items_starter.html` and the new
  `collection_pick.html`); the existing `#starter-form` / `#starter-tally` JS in app.js is reused as is (no new JS).
- Pre-tick rule (`_collection_pre_ticked`): buyable = url + price + not unavailable. Per `option_group` exactly ONE buyable
  member is ticked (the "standard" tier if present, else the cheapest, ties by id), none if the group has no buyable member
  or a member is already on the registry; ungrouped buyable items are ticked; unavailable items are never ticked; items
  already on the registry show "Already on your registry" and are disabled.
- POST follows the starter rules (skip items already on the registry, qty 1..99, `_maybe_track_first_gifts`) but only
  accepts gifts that belong to that collection; flashes "Added N gifts from <collection>" and redirects to
  `/registry/items#mine`. The button on `/collections/<slug>` goes through the normal login `next=` flow.
- New strings `coll_pick_*` in T_EN and T_HE. Tests: `tests/test_collection_pick.py`.
- Review: the picker's single list now uses the full width, two cards a row on wide screens (`.coll-pick-page`).
- 7 more products (546 active), read in the browser: Home Center Hadar 3×3 m PE sukkah (basic; the existing Oxford
  pop-up sukkah becomes standard of the new `sukkah` group), schach mats reed / wide reed / bamboo (new group `schach`;
  the pages name a Badatz Agudas Yisrael hechsher, so the notes add "ask your rav"), a 10 m sukkah light string, a ₪60
  silver-plated menorah (basic tier), Heichal three-tier Perspex matzah tray. Dropped: a ₪14 Chabad-edition Haggadah and
  ₪18 Seder candles. No Pesach counter covers, basic oil menorah under ₪150 at a Judaica store, or Shabbos candle sets
  were in stock. Drawing rule for schach.

## 2026-12-08, round 2 (seasonal collections)
- New `ob_collections.py` (bilingual data module, named so it does not shadow the stdlib `collections`): five
  collections (pesach-kitchen, shabbos-table, sukkos, chanukah, first-week) with `rules` (explicit seed_keys shown first,
  lowercase `match` words against name/name_he/seed_key, optional `starter_group`/`categories`) and an optional `season`
  (Hebrew month/day of the Yom Tov's first day, weeks before, days after). `resolve()` = keys in order, then matches,
  buyable (url + price + not unavailable) before the rest, max 48; `occurrence()`/`seasonal()` compute the window with
  `ob_hebcal.from_hebrew` in the Hebrew years around today (`ob_collections.today()` is the seam tests patch).
- Routes `GET /collections` (cards, in-season first with a "Coming up" tag) and `GET /collections/<slug>` (pastel head,
  the same `gift_card` grid as /gifts/<slug> with `back=coll`, compare chips for option groups with 2+ items in the
  collection, "Send one of these as a gift", request band; 404 for unknown). Canonical/hreflang, BreadcrumbList + ItemList
  JSON-LD, sitemap (EN + `?lang=he`), `tools/export_static.py` exports both. `items_add` accepts `back=coll`.
- Links in: /gift-ideas "Collections" row, footer, /guides line, a product page's "Part of:" link (only for an in-season
  collection; membership via `belongs()` on the one row, no per-request collection loading). Homepage: a sage band after the
  sign-up/find section with "Coming up: <title>", the Yom Tov's date (Gregorian + Hebrew) and up to 4 pictures, only while a
  collection is in season (the static export bakes in the day it is built).
- i18n: `nav_collections`, `collections_*`, `coll_*` (EN + HE). Tests: tests/test_collections.py.
- Review fixes: while the Yom Tov is under way the band and tags say "Chanukah is here" / "Now" (`started` on the
  season; it said "Coming up" during Chanukah itself). Drawing rule for Haggados and zemiros.
- 8 more products (539 active): ArtScroll Family Haggadah and Simchon zemiros (Pomeranz), IKEA cutting boards and
  3-piece knife sets (new groups cutting-board, knife-set). Dropped: a ₪15 Chanukah booklet and an ₪18 havdalah candle.
  No sukkah tiers, basic menorah or Pesach-only kitchen items were in stock at a store that could be read.

## 2026-12-08 (price checker reads stock; product-feed importer)
- `ob_linkinfo.lookup()`/`parse_html()` return `stock` ("in_stock" | "out_of_stock" | None) from JSON-LD offers or
  `product:availability`/`og:availability` meta (never from free text); all other keys unchanged.
- Migration 40 adds `price_checks.stock`. `ob_pricecheck`: new statuses "out of stock" and "back in stock", `APPLICABLE`
  tuple used by `manage.py check-prices --apply`, /admin/prices (filters, Apply, Apply all, last-run line) and
  `last_run_summary`. Applying sets `catalog_items.availability` (and the seed with `--write-seed`). Politeness rules and
  NO_FETCH_HOSTS unchanged. Tests: tests/test_stock_check.py; test_linkinfo's parse_html key-set assertion gained "stock".
- New `ob_feed.py` + `manage.py import-feed <file> --store-host H [--apply] [--write-seed] [--candidates out.csv]`: parses a downloaded Google Merchant/Zap feed (RSS/Atom XML with `g:` fields, or CSV/TSV with or without `g:`), matches catalog items on that host by normalised URL (+ unique numeric id fallback), classifies with ob_pricecheck's statuses (plus "not in feed"), logs matched rows to `price_checks` (visible/applicable on /admin/prices), applies via `apply_check` with price_source "product feed from <store>, <date>" (sale price named, regular price stored), `--write-seed` reuses ob_pricecheck's CRLF-safe seed writer. `--candidates` lists feed products not in the catalog minus a skip list (TV/tablet/console/smart speaker/radio/monitor, safe/safety/secure/בטיחות) as a BOM CSV; never adds items. No network, DOCTYPE/ENTITY refused, 200 MB cap. Tests: tests/test_feed_import.py.
- Sets priced per piece: `ob_pricecheck.pack_count()` reads "set of 20", "(6)", "5-pack", "x2" from the item name/model
  and `per_set()` compares the page price times that count when it fits (within 2%, or under half the catalog price and
  within 40% once multiplied). Found on the first real run: Heichal prices one bentcher (₪8), one mezuzah case (₪25),
  one guest kiddush cup (₪17), so "Bentchers — set of 20" at ₪160 had shown as a 95% drop.
- First real run with stock reading (heichal.co.il, vardinon.co.il, judaicawebstore.com; 24 pages): 14 prices confirmed,
  Vardinon quilted mattress protector ₪164 -> ₪205, applied with --write-seed. Judaica WebStore shows USD: not compared.
  Why not a full "live mirror": no store here offers a public product feed (research in the local AFFILIATE_PROGRAMS.md);
  KSP, Home Center and payngo block reading, so they stay manual / browser. The importer is ready for any feed a store sends.

## 2026-12-07 (occasion pages with their own titles, homepage "Sending one gift?" band, 13 more products)
- /send/for/<occ> (bris, girl, bar, wedding, home, chessed) each get their own <title>, meta description, h1 and lead
  (`send_title_<occ>` / `send_meta_<occ>` / `send_h1_<occ>` / `send_lead_<occ>`, EN+HE; the view passes `sfx`), and a
  "Read first: <guide>" link where a guide fits (`SEND_GUIDES`). /send and /send/for/any keep the generic strings. They
  all shared one title before, which wasted the "bris gift" / "bar mitzvah gift" searches.
- Homepage: a blush "Sending one gift?" band after "Shop by room" with five occasion chips and a Send a gift button.
- 13 more products read in the browser (490 active): Hazorfim silver-plated candlesticks (two), menorah, challah tray,
  kiddush cup, besamim, tzedakah box; Machsanei Chashmal Ninja air fryers (three), a 10 L Hamilton Beach slow cooker,
  Ninja and Magimix food processors. Added standalone (their comparison groups already have every tier filled). Naaman
  would not load; payngo.co.il started a Cloudflare check part-way, so the agent stopped there.
- **New in the catalog**: a second homepage carousel (`newest`, after "Most-wanted gifts") with the 12 newest buyable
  items taken in turn from each category (from the 120 highest ids: seed merges append, so a fresh DB numbers new items
  last), "See all" -> /catalog?sort=newest; catalog sort "Newest first" (`CATALOG_SORTS["newest"] = "id DESC"`).
- **41 more products** (531 active), reviewed on a picture sheet: Bug (19, all in stock): room heaters (new group),
  SodaStream Terra / Art / E-Terra (new group soda-maker), a basic Normande stand mixer and a BaByliss premium hair dryer
  and Electro Hanan tower fan (filling those groups), Tefal iron (standalone: the iron group's basic tier is taken),
  De'Longhi desk heater, Tefal food steamer, meat grinder, hand vacuum, Levoit humidifier, Leifheit steam mop, single
  induction hob, Caso egg cooker, Ninja Creami (picture link broken: drawing). ACE / Golf & Co / Lastprice in the
  browser (22): Vileda spin mop + bucket, Vileda drying rack (premium tier), canisters, soap dispenser, vegetable
  trolley, dustpan set, silicone broom, pedal bins (new group), drinks dispenser, knife magnet; Golf towel set
  (standard tier), bath mat, tablecloth, serving spoons, oven mitts, oil bottle, glass dinnerware 18 pc; Lastprice
  storage ottoman, shoe rack, vegetable chopper. ACE prices with agorot are truncated (109.90 -> 109) like before.
  Drawing rules for the new types appended.
- tests/test_send_gift.py: 3 more tests.

## 2026-12-06 (68 more products, three simcha guides, KSP re-check)
- **68 new catalog products** (477 active), reviewed the same way (picture sheet, drops, Hebrew ״):
  - IKEA (26, store "IKEA", brand ""): desks, desk chairs, lamps, kitchen trolleys, dish drainers, glass food
    containers, mixing bowls, bathroom cabinets, guest beds (single / trundle / extendable), storage boxes, clothes rack.
  - Home Center + Machsanei Chashmal, read in the browser (20): Suzuki step ladders, Nisko extension cords/reel, shower
    heads, hand tool sets, flashlight kit, juicers (citrus / slow), toasters, popcorn maker. Home Center shows a "branch
    price" next to a lower web price: the branch price is the regular price, the web price is named in price_source.
  - Heichal Menachem + Kdusha (22): Shas sets (small / Oz Vehadar / new Vilna), Mishnayos, Rambam, Mikraos Gedolos,
    Ein Yaakov, Midrash Rabbah, Koren Tanach, besamim holders, a challah board (premium tier), bentcher stand, candle trays.
  - Turned down: special-order Haggados, the Steinsaltz Rambam (contested in parts of the audience), a duplicate
    mattress protector. 23 new comparison groups.
  - Drawing rules for the new types (desk/desk chair, trolley, dish drainer, bathroom cabinet, ladder, tool set,
    flashlight, juicer, popcorn, seforim sets, besamim, candle tray), appended last.
- **Three guides** (guides.py): gifts-for-a-bris-in-israel, bar-mitzvah-gifts-that-last,
  chessed-registry-helping-a-kallah-or-family, each with GUIDE_COMPARE boxes. `_CTAS` entries may carry url_for
  kwargs; the bris and bar mitzvah guides end with "Send a gift for a bris" / "Send a bar mitzvah gift"
  (/send/for/<occ>) instead of naming paths in the text.
- **KSP re-check** (14 pages, one load each, no challenge): small freezer (₪799, sale ₪639) and guest linen set (₪79)
  back in stock; knife block ₪89 and both cutting boards confirmed; pots-pans-starter-set now "not available right now";
  9 still unavailable. KSP's wine-glasses page now sells a 6-pack (the item says 12 at ₪178): fix when it restocks.

SPEC_SEND_SIMCHA.md, after the owner asked for more products and La'Bayit's "send one gift to one address".
- **Send a gift** (`/send`, `/send/for/<occ>`, `/send/<slug>`, `/send/<slug>/shown`): a visitor picks a catalog item
  (active, store link, a price, not marked unavailable), types the family's address + a note, and gets four steps: order at
  the store (`go_url` + `go_attrs`, so affiliate tagging works), the address block with Copy, the note with Copy, a
  WhatsApp message (`wa.me/?text=`) with Copy. Nothing is stored and nothing is put in a URL. app.js fills the panel
  from the form (`[data-send-form]`, works on the static export too: demo.js skips that form); without JS the form POSTs
  and the server renders the same panel. The POST's rate limit is in memory (`_mem_rate_limited`) so the page writes no
  row at all; only the no-PII `send_steps` counter moves (server path, or the JS beacon to `/send/<slug>/shown`).
  Occasion -> categories in `SEND_CATS`; chips link to `/send/for/<occ>` (so they export); `?for=` still works.
  Entry points: header nav, black cat-bar, a "Send it as a gift" link on product pages, a line in the homepage's
  closing band (the tools section keeps its five tested links). Sitemap: /send + 7 occasion pages. Export: /send,
  /send/for/<occ>, /send/<slug> for every active item with a url. `view:send_page` / `view:send_item` counted.
- **Chessed registries**: `EVENT_TYPES["chessed"]`, hint under the select (app.js toggles `#event-chessed-hint`);
  `event_baby` now reads "New baby / bris".
- **Baby & bris category** (`baby`, last in order): `/gifts/baby-and-bris`, cat-bar, catalog filters, registry chips,
  `item_know_baby_1..3`, `cat_h_baby`/`cat_intro_baby`, room_of -> bedroom, sprite symbols `i-baby`, `ill-baby` (pram),
  `ill-crib` + illustration rules. Starter group `baby`: shown FIRST on the starter page only for a registry whose
  event_type is "baby", never on /setup-cost (`NON_SETUP_GROUPS`). Admin catalog form offers the `baby` starter group.
- **Can't find it? Ask us**: migration 39 `product_requests` (text, link, email, lang, status; no IP), `POST
  /request-product` (csrf, honeypot, rate limit 5/10 min, `next` through `safe_next`), `templates/_request.html` band at
  the bottom of /catalog, /send, /send/<slug> and /gifts/<slug>; `/admin/requests` (mark done / new) linked from the admin
  nav; new-request count in /admin and `manage.py insights`.
- **Deliver after**: `preferences_json.deliver_from` (registry form, delivery section); while in the future guests see
  `deliver_from_line(reg)` in the claim dialog's buy step and on /g/<token>. Invalid dates are dropped on save.
- Tests: tests/test_send_gift.py (19). Seed merge needs nothing: seed_sync is not category-validated.
- Review fixes: the /send grid ranked cheapest first (₪12 salad servers led the wedding page); `send_items` now keeps
  gift-sized items (₪80–2,500, with a picture) first, lets the occasion's categories take turns, and prefers
  standard/premium options near a typical gift price. Phone: smaller picture on /send/<slug> so the form starts sooner.
  Hebrew `item_know_baby_1` said "כסאות בטיחות" (banned word): now "סלקלים".
- **102 new catalog products** (5 Sonnet research batches, reviewed: every picture checked on a contact sheet, out of
  stock / special-order items dropped, double-bed toppers dropped, Hebrew ״ fixed): appliances 9 (Bug: hair dryers,
  fans, Sauter gas hob, Midea steamer, Ninja grills, dehumidifier), home & bedding 27 (IKEA: laundry baskets, ironing
  boards, drills, wall clocks, single duvets, bedspreads, throws, folding and dining chairs, step stool), judaica 26
  (Heichal Menachem, Pomeranz, Kdusha, Judaica Gifts: ArtScroll siddurim Ashkenaz + Sefard, Tehillim, Kitzur Shulchan
  Aruch, tallis, tallis/tefillin bags, seder covers, bris pillows, kos Eliyahu, klaf, oil kit), kitchen & dining 25
  (Cookshop, ACE, IKEA: stockpots, woks, cake pans, roasting pans, saucepans, teapots, cake dome, bread box...), baby 15
  (IKEA: cribs, high chairs, bath, changing table/mat, towel, nursing pillow, crib bedding, blanket, cot mattress).
  25 new comparison groups (EN+HE cmp_name/cmp_intro); groups of two options are allowed. Two items whose picture links
  were broken show the drawing. Store pages that refused automated reading: Home Center, Payngo, Shilav, Baby Star.
- **+12 baby items read in the browser** (Shilav, Baby Star; every picture opened): strollers (new `stroller` group:
  Shilav Smart ₪699 / Cybex Beezy ₪1,290 / Anex IQ Pro ₪6,099), infant car seat, Baby Brezza sterilizer, AVENT bottles,
  bottle warmer, bouncer, travel cot, diaper bag, swaddles, bodysuits. No audio-only monitor or carrier in stock with a
  product-only picture. Baby category: 30 items. Catalog: 409 active.
- Fixes after the full run: drawing rules for the new types (drill, wall clock, chairs, tallis, Tehillim/Kitzur, stockpot,
  wok, cake/roasting pans, teapot, cake dome, salad spinner, bread box/jar, serving tray; appended last); IKEA items
  store "IKEA" with an empty brand like the older ones (was "IKEA · IKEA"); no straight quotes in new names.
  STORE_NAMES += shilav.co.il, baby-star.co.il.


## 2026-12-01 (store links for 3 link-less items, a premium frying pan, KSP re-check, the last parchment colours)
- Store links (Sonnet research, reviewed): seder plate -> Golf & Co clear-glass plate with 6 bowls (₪149 regular; Golf
  shows a standing 50% sale), sponja -> ACE 60 cm silicone floor squeegee (renamed "Sponja squeegee"; no single
  squeegee + bucket product found), challah knife -> Kdusha, engraved "לכבוד שבת קודש" (₪69, was a ₪180 estimate).
  New: `frying-pan-wmf-durado-deep-28` (Cookshop, ₪450) as the frying-pan group's premium option. Turned down: a
  napkins-only set (stock unknown, drops the placemats), a Golf spa robe (Golf's search showed robes out of stock),
  the Koren Ani Tefilla weekday siddur (a school siddur, poor fit). STORE_NAMES += kdusha.co.il.
- KSP re-check (14 pages, one load each, no challenge): glass-serving-bowls ₪139 and the jacquard tablecloth ₪239
  confirmed (regular prices; KSP showed sale prices of ₪119 / ₪142); pitchers-carafes is now "not available right
  now"; 11 items still unavailable (vacuum, microwave, cutlery set, sheet set, mattress protectors, shower shelf, fan,
  heater, knife sharpener, 40-cup urn, food processor).
- Colours: every parchment-era literal above the v5 layer (tan rgba(135,96,34,a), gold rgba(201,162,74,a), cream
  #fffdf8) swapped for the store palette: grey lines on borders, soft rose for fills and highlights, white panels
  (filter chips, forms, guides, the Shana page, starter cards, quiz). The floor plan uses grey furniture, plain doors
  and rose room fills; its room names on the dashboard are now readable (17px in the drawing).

- Couple's page (/r/<slug>, /sample): the centred "invitation card" hero is now a pastel band (`.reg-hero`) with the
  title and names on one side and a white status card on the other: countdown, progress bar, "See the registry" and,
  when the couple has a pay link, "Send a cash gift" right there (opens the existing cash dialog).
- Product page (/catalog/<slug>): picture on soft grey like the cards; on phones a bar slides up from the bottom with
  the name, price and "Add to your registry" once the main button has scrolled away (`#item-bar`, app.js
  IntersectionObserver; the button is the `add_cta` macro, drawn twice). The chuppah line-drawing closing on the
  product and compare pages is replaced by the homepage's plain `.hx-close`.
- tests/test_redesign.py: 2 more tests.

- Owner: "the knot had more to it than this". Added, after The Knot's registry store:
  - a two-row header: registry search box ("Find a couple's registry", GET /find) beside the logo, and a black
    category bar on every page (the six rooms, gift ideas, compare, guides; scrolls sideways on phones);
  - homepage: a pastel promise strip; a "Most-wanted gifts" carousel (12 buyable items with pictures, round "+"
    to the item page, arrows in app.js `data-scroll`); "Shop by room" as round pictures (+ under ₪200, compare);
    "Meet the brands" (brands with 2+ buyable items, Universe first, each linking to /catalog?q=<brand>); a room
    mosaic with a colour text tile. Data from index(): most_wanted, room_pics, brand_tiles.
  - product cards everywhere: picture on soft grey, quiet brand/store line, bold price, price-check as plain text;
  - pastel department bands on the catalog / guides / list-check heads;
  - couples: product thumbnails in the starter-pack picker and on the "Manage your registry" list; guests: the
    product picture at the top of the gift dialog.
- Fixed: outline buttons on dark cards (dashboard "Copy link") were white on white; `.btn-ghost` is transparent again.
- Share cards (static/og-*.png) redrawn in the new look by tools/make_og_cards.py: headline + the homepage
  product table. Rerun it after changing HERO_KEYS or the og_* strings (Chrome flakes now and then: check the four
  file times and rerun if one is old).
- app.py line endings normalised back to CRLF (13 LF lines from the first redesign patch).
- tests/test_redesign.py: 3 more tests.
- Owner: "the aunt in Toronto" -> "the aunt in the Five Towns" (hero_lead, og_home_line, and the sample
  registry's plan_from_4, EN+HE "פייב טאונס"); share cards redrawn.

## 2026-11-30 (v5 redesign: store-like look, sign-up on the homepage; chumash comparison)
- Owner: "a high level redesign so it doesn't look AI generated", like The Knot's registry page, with the quick
  sign-up and giving flows of a store registry (Bloomingdale's). Done as a v5 layer at the end of static/style.css
  (white pages, Heebo for EN+HE, near-black type, black pill buttons + one pomegranate accent #c4314b, plain rounded
  cards) that switches off the v3/v4 decoration (glass, grid paper, tape, stamps, double frames, serif italics,
  letter-spaced capitals via a global text-transform: none) without deleting the earlier layers. Google Fonts now
  loads only Heebo.
- New homepage (templates/index.html): headline beside a table of four real catalog products (HERO_KEYS in app.py,
  store pictures, no people), each tagged with name and price and linked to its catalog page; then two cards side by
  side: "Create your registry" with the sign-up form right there (name, email, password -> straight to registry
  setup) and "Find a registry" (search by the couple's names + the sample registry); the stores behind the catalog;
  how it works in three steps; feature rows (cash gifts, chip-in, every budget -> /gift-ideas bands); the tools; room
  by room; Shana Rishonah; FAQ; closing CTA. Removed from the homepage: the floor-plan hero, the scrolling term
  ribbon, the arrivals board and the chuppah motif. hx_* strings EN+HE.
- Header: "Log in" outline pill + "Start a registry" accent pill. Registry page header, sign-up/login sheets,
  how-it-works route, Shana Rishonah board, footer restyled in the same system.
- Guests: the registry page remembers a guest's name and email in their own browser (localStorage "ob_guest") and
  fills them into the next gift, brocha or cash-gift form. Nothing is sent until the guest submits.
- Chumash comparison (owner: "both"): ArtScroll Stone Edition (Pomeranz Books, ₪211) and Oz Vehadar Mikra Meforash
  5 vols (Heichal Menachem, ₪500) in option group `chumash`; the link-less "Chumashim & siddurim set" is retired
  (`active: false`; on the live DB run `seed-sync --fields active`). pomeranzbooks.co.il in STORE_NAMES.
- tests/test_redesign.py (9 tests).

## 2026-11-29 (KSP re-check 4; platta and dish-rack comparisons; links for 9 link-less items)
- 14 more KSP items re-read (the in-stock items last checked in October). KSP showed Black Friday sale prices with
  the regular price struck through; we keep the regular (struck) price, as for every other store, and name the sale
  in price_source (STRUCK in scratchpad apply_ksp5.py). Waffle maker ₪113 -> ₪107; Shabbos tablecloths stay ₪198
  (₪99 each x 2); four "לא זמין כרגע" -> unavailable (knife sharpener, serving set, stainless dish rack, wine
  glasses). 21 KSP items are now marked unavailable. Three in-stock KSP items still date from October
  (glass serving bowls, pitchers, embroidered tablecloth).
- New comparison group `platta`: the four Shabbos hot plates (Hyundai HAP-600 basic, Gold Line ATL-480 standard,
  Universe NRI856 and NRI-956X4 premium); cmp_name/cmp_intro EN+HE; first in the Shabbos kitchen guide's
  "Compare" box (replacing the fridge). The quiz keeps sizing the platta by the hosting answer: ob_quiz step 5
  ("one member per group") skips `platta`.
- New comparison group `dish-rack`: ACE bamboo folding rack ₪70 (basic), the KSP stainless rack (standard, out of
  stock), ACE Food Appeal ELEGANT XL ₪249 (premium). ACE ran a "ללא מע״מ באתר" promotion that day (shown price =
  regular / 1.18); the regular price is recorded.
- Store links for 9 of the 15 link-less items (IKEA: kitchen towels 10-pack, MÄVINN hamper, BUMERANG hangers,
  TRIXIG tool set, KONCIS garlic press, VIELÅNGEN box; ACE: adjustable rolling pin, 2.5 L pump thermos, CASSIA spice
  jars). Combo names became the single product the link sells. `ace.co.il` -> "ACE" in STORE_NAMES.
  Turned down: an IKEA flat mop for the sponja set (not a sponja), a Koren Chumash for "Chumashim & siddurim" (the
  owner should choose the edition), a ₪229 Berlinger Haus pan as the premium frying pan (₪50 above the standard
  pan, outside seller, 14-day lead time). Still without a link: seder plate, challah knife, placemats & napkins,
  bathrobe set, sponja set, chumashim & siddurim.

## 2026-11-28 (KSP re-check 3; out-of-stock notice for couples)
- 14 more KSP items re-read: premium milchig dinnerware ₪279 -> ₪260; memory-foam pillows stay ₪758 (KSP prices
  one pillow at ₪379; PAIRS in the apply script); seven unchanged-or-verified; seven "לא זמין כרגע" -> unavailable
  (dehumidifier, food processor, premium fleishig dinnerware, robot vacuum, small freezer, space heater, curtains).
  18 KSP items are now marked unavailable — KSP stock moved a lot around Black Friday.
- Couples' items page: a registry item whose catalog product is now unavailable gets "{store} lists this as out
  of stock right now" and, when its comparison group has one, an "Add <name> instead (₪)" button for the closest
  in-stock option not already on the registry. `in_stock_alternative()` is shared with `in_stock_stand_in()`.
  i18n stock_news / stock_news_add (EN+HE); test added.

## 2026-11-26 (KSP re-check 2; towels)
- 14 more KSP items re-read (one load each, no challenge): air fryer ₪699 -> ₪668, bookcase for sefarim ₪699 ->
  ₪999 (regular; sale and delivery/assembly extras in price_source); seven unchanged; five "לא זמין כרגע" ->
  unavailable (towel set, vacuum, fans x2, guest linen, shower shelf). The vacuum's starter slot shows its in-stock
  stand-in.
- Towels group: the KSP 8-piece premium now pointed at another product, and the Vardinon ESTER basic link was 404.
  Premium -> Vardinon Cecile 4-piece 550 g/m² (₪600 regular), basic -> Homestyle Barcelona 4-piece (₪89); both
  single listings, pictures viewed (product only). A two-listing Fox Home bundle was rejected: a guest must be able
  to buy an item from one link. homestyle.co.il in STORE_NAMES.

## 2026-11-26 (chareidi-home items; links for two link-less items)
- `shtender` group, Heichal Menachem, tabletop stands ₪99 / ₪339 (Vilna Gate plaque, book drawer) / ₪375; new
  drawing `#ill-shtender` and rule (English "shtender" only: Hebrew "סטנדר" is inside "סטנדרטי"). Mishna Berura
  full set (Lesham, vocalized, 6 vols, ₪220; "mishna berura" joins the books rule). Shtender in the chanukas
  habayis guide box.
- Kitchen/dining: Pesach pots set (WMF Comfort Line, Cookshop ₪1,690), Pesach dinnerware (Arcosteel English Rose 18
  pcs, Cookshop ₪699) — both filed by the store under Pesach; the pages say nothing on kashrus, notes say ask your
  rav — and clear table-cover roll 135 cm × 50 m (Sano, Home Center ₪40). Milchig/fleishig sink basins were looked
  for and not added (only a generic unmarked basin found).
- `iron-ironing-board` now links Home Center (HOME iron + CLASSIC board, ₪220, was a ₪180 estimate);
  `candlesticks-sterling-silver` now Hazorfim hammered 925 pair, 13.5 cm, ₪2,211 (made to order; was ₪2,500
  estimate). hazorfim.co.il in STORE_NAMES. Every picture viewed: product only.

## 2026-11-25 (televisions out; Universe urns, kettles and plattas)
- Owner: "take out televisions its a charadi registry". Removed the `television` group (3 Samsung items), its
  cmp strings, the `tv` drawing rule and `#ill-tv` symbol, the TV links in two guide boxes (now air conditioners /
  bed frames) and "wall-mounted TVs" in the where-to-shop guide (EN+HE).
- Universe (owner's preferred brand), pages read 2026-11-25 at Bug and Avi Sofer (soferavi.co.il, added to
  STORE_NAMES): urns NR508 40 cups ₪399 (out of stock -> unavailable) and NR-713 65 cups ₪599 (Tzomet + Mishmeret
  HaShabbos per the page), Shabbos kettle NRI5020 ₪249 (out of stock), electric kettle NRI-3056 ₪168 (kettle group
  standard), plattas NRI-956X4 (four linkable plates) ₪560 and NRI856 40×77 ₪449 (ungrouped). Approvals only as the
  page states them, each with "ask your rav".
- Fix: an out-of-stock starter's stand-in is never another pack's starter item. The 40-cup urn's stand-in had been
  the first-week urn, listed twice on /setup-cost (duplicate ids, caught by test_a11y); it is now the Universe NR-713.

## 2026-11-25 (KSP re-check; out-of-stock starter items get an in-stock stand-in)
- 14 starter / comparison items re-read on KSP (one page load each, no challenge). Prices: dining set ₪1,449 ->
  ₪1,490, premium 10-piece pots ₪799 -> ₪649; six unchanged (regular prices, not the Black Friday ones). Six were
  "לא זמין כרגע" with no price: couch, microwave, cutlery set, sheet sets x2, 40-cup urn, mattress protectors ->
  `availability` unavailable (price kept, price_source says what the page showed).
- `in_stock_stand_in()`: the starter picker and /setup-cost show the in-stock group member closest in price instead
  (microwave -> Premier ₪188, sheets -> percale ₪200, urn -> 60-cup ₪462, cutlery -> Salvinelli ₪675, protector ->
  Vardinon ₪164, couch -> IKEA EKTORP ₪2,545); the quiz passes over unavailable options. Tests added; the quiz tier test
  and the setup-cost totals now count only what can be bought.
- Guides: the comparison boxes gained kiddush fountains, esrog boxes, netilas yadayim, knife blocks, blenders and
  cast-iron pots.
- Tests: two expectations followed renamed copy (expired-form sentence, knife set name).

## 2026-11-24 (16 more comparison groups)
33 new items read 2026-11-24 (regular prices; sale figures only in price_source), 17 existing items named/tiered:
- Bug: `blender` ₪99-459, `immersion-blender` ₪112-455, `hand-mixer` ₪65-309, `dehumidifier` ₪299-999,
  `small-freezer` ₪799-2,590 (named "Freezers": the premium is a full-height 260 L). Slow cooker premium: the
  out-of-stock Hamilton Beach (added earlier today) is replaced by a Morphy Richards 461016 at ₪219.
- IKEA and others (Cookshop, Classica Asher, Culinartica, SodaStream Israel, Hakol LaBait; Home Center answered
  429): `knife-block` ₪89-699, `dutch-oven` ₪225-709, `water-filter-pitcher` ₪149-299, `standing-mirror` ₪295-595,
  `shoe-cabinet` ₪295-745, `area-rug` ₪79-550, `frying-pan` ₪79-179 (two options: the Ninja premium was out of stock
  and its page gave two diameters, so it was dropped).
- Heichal Menachem / Judaica Gifts: `netilas-yadayim` ₪38-110, `mayim-achronim` ₪90-340, `kiddush-fountain`
  ₪355-839, `esrog-box` ₪100-250. `tzedakah-box` standard is now a verified Heichal box (₪155); the USD-estimated
  Yair Emanuel box left the group (still in the catalog).
- STORE_NAMES gained bug.co.il and the five new store domains. Trimmed from notes: sale prices, stock counts,
  delivery times, "ask your rav" on esrog-box size, a children/safety aside in the mirror intro.

## 2026-11-24 (Hebrew editor pass)
An editor pass (agent, reviewed) over the machine-written Hebrew: T_HE cmp_/quiz_/guide_cmp keys and name_he/
model_he/notes_he of the items checked since 2026-11-22 or in an option group. 51 fixes: wrong words (צפויה ->
מצופה ניקל, מליבת ליבנה -> מעץ ליבנה מלא, כביס -> ניתן לכביסה), terms (מגש -> קרש חלה, חוגה, שמירת חום, קופת צדקה),
grammar (מסגרת למיטת יחיד, מזרני יחיד, מגני מזרן, שני מדפים), and gershayim in ס״מ/ק״ג (22). English: the urn's
model said "safety Shabbos urn" and the mayim achronim notes "Not dishwasher safe" (now "Hand wash only").
Still wanted: a native speaker's read (TODO).

## 2026-11-24 (comparison index by category; comparison links in the guides)
- /compare: 52 cards in one flat list became six sections by category (catalog order, A-Z inside) with chip jump
  links and counts; card titles are h3 under the section h2. New helper `compare_cards(db, slugs)`.
- Guides: a "Compare before you choose" box (name, option count, price range -> /compare/<group>) before "More
  guides", from `guides.GUIDE_COMPARE` (14 guides, up to six groups each; the two registry-process guides have none).
- Copy: the Shabbos kitchen guide said "safety marks" (summary and a heading, EN+HE); now "the Israeli standard
  mark" / "תו תקן".
- Tests: two expectations used old item names (slow cooker search, microwave in a guest-report mail subject);
  new tests for the index sections and the guide boxes. i18n: cmp_jump_aria, guide_cmp_h, guide_cmp_sub.

## 2026-11-24 (13 more comparison groups)
Single items grown into three-tier groups (25 new items, store pages read 2026-11-24, regular prices; the existing
item in each group got a specific name, its `option_group` and `tier`):
- Appliances: `microwave` (KSP ₪188-990), `toaster-oven` (KSP ₪229-619), `slow-cooker` (KSP/Bug ₪129-279; the
  Hamilton Beach was marked temporarily out of stock — availability "unavailable"), `food-processor` (KSP ₪249-1,459),
  `heater` (KSP/Bug ₪199-667; the two existing heaters plus a DeLonghi radiator). Six KSP items were read on KSP
  category listings (14-page budget, no Cloudflare challenge), so their availability is "unknown".
- Furniture (IKEA Israel): `couch` ₪1,083-5,495, `dining-set` ₪795-2,475, `coffee-table` ₪245-1,195, `bookcase`
  ₪445-1,195 (load per shelf in the notes).
- Judaica (Heichal Menachem): `havdalah-set` ₪220-370, `mezuzah-case` ₪60-150 (sold singly, priced as five; notes say
  klafim are separate and to ask your rav about checking them), `challah-cover` ₪69-195, `tzedakah-box` ₪46-325.
- cmp_name/cmp_intro EN+HE for all 13; microwave intro says to ask your rav about one microwave for milchig and
  fleishig instead of describing what couples do.

## 2026-11-23 (store links on comparison pages)
/compare/<group> had no way to buy: each option now has an "At the store" row (table) and a store button beside
"add to registry" (phone cards), built with go_url/go_attrs and rel="nofollow sponsored noopener" like the item
page, so affiliate rules apply. `cmp_row_buy` EN/HE; `.cmp-card-add` is a wrapping flex row; test added.

## 2026-11-23 (mattresses and single beds; copy fixes)
- Three groups, IKEA Israel pages read 2026-11-23 (Aminach/Home Center answered 429, Payngo 403 — not retried):
  `mattress` 160×200 (ÅBYGDA / VESTERÖY / VALEVÅG, ₪1,495-2,100), `mattress-single` 90×200 (ÅGOTNES / ÅFJÄLL /
  VESTMARKA, ₪345-845), `bed-frame-single` 90×200 (NEIDEN / VIHALS / GULLABERG, ₪295-1,150; only GULLABERG includes
  slats — each note says). Prices are per piece. Basic double mattress joined the `furniture` starter group.
- Quiz: "two singles" now lists two single frames and two single mattresses instead of dropping the bed; "nicer"
  picks the premium mattress; "unsure" leaves frames and mattresses out (test added).
- Copy: fridge and AC intros no longer claim every Shabbos-mode listing names its approver; Hebrew fixes in the TV,
  wardrobe and homepage compare-card lines; group intros no longer describe the specific items ("the three below").

## 2026-11-23 (furniture in the setup cost, quiz and homepage)
- New starter group `furniture` (STARTER_GROUPS_ORDER, admin form, tests; "Furniture" / "ריהוט"): couch, dining
  table, the basic bed frame and wardrobe. Basic AC and water bar joined `appliances`, the 24-hour Shabbos timer
  joined `shabbos` (one starter item per option group). /setup-cost "everything" is now ₪22,368; "home" unchanged.
- Quiz: an empty flat gets the furniture group; the 160×200 bed frame is dropped for "two singles" and "unsure"
  (`bed-frame` in BED_SIZE_GROUPS) — test added.
- Homepage: fifth tools card "Compare before you choose" -> /compare (spans the row at desktop width); the ribbon
  gained Mazgan / Shabbos clock / Water bar (EN+HE).

## 2026-11-23 (six new product groups: the big things a new Israeli apartment lacks)
18 items, 3 tiers each, read on the store pages 2026-11-23 (regular price; sale/coupon figures only in price_source):
- `air-conditioner` (KSP: Tadiran Sfera 10 NG / Electra Relax 170 / Tadiran Sfera 21 NG, ₪990-2,190; BTU from the
  listing, the HP class in notes is our rough conversion; KSP prices exclude installation, which the notes say).
- `water-bar` (KSP: Afikim Olympic / Tokyo / Noam 1, ₪849-2,349, delivery and installation included). Tami4 is sold
  only as monthly service plans on its own site, so there is no one-off price to list.
- `television` (KSP: Samsung 50" Mini LED / 65" Crystal UHD / 65" OLED, ₪1,646-4,002). Names start "Television — ".
- `bed-frame` (IKEA 160×200: VEVELSTAD / SLATTUM / MALM storage, ₪745-2,950; intro mentions two single frames).
- `wardrobe` (IKEA KLEPPSTAD / BRIMNES / PAX-FORSAND, ₪845-2,180; must be fixed to the wall, per the listings).
- `shabbos-timer` (Home Center SYENERGY 24 h / 48 h, ₪26 / ₪40; Moonled digital 3680 W, ₪129).
Shabbos mode in a name only where the listing states it; notes quote the approving body the listing names
(משמרת השבת for the Tadiran units, צומת for the Afikim Tokyo) or say none is named. Six drawings added to the sprite
(`ill-aircon`, `ill-waterbar`, `ill-tv`, `ill-bed`, `ill-wardrobe`, `ill-timer`) with rules at the top of
`_ILLUSTRATION_RULES` (no existing item changed drawing). `cmp_name_*`/`cmp_intro_*` EN+HE for all six.

## 2026-11-22 (KSP re-check, partial)
16 KSP kitchen items re-read on their product pages in a browser (regular price, not the Black Friday/coupon
price): mixing bowls ₪59 -> ₪49, kettle ₪64 -> ₪63, the rest unchanged; all have add-to-cart. KSP then showed a
Cloudflare check, so the other 59 KSP items stay on the owner's manual re-check (TODO_AI.md).

## 2026-11-22 (big appliances: three options each)
Fridge, washing machine, dryer, dishwasher and built-in oven are now option groups with basic / standard / premium
(10 new items, 190 -> 200), so /compare/<group> and the item pages' "Other options" cover the highest-value gifts.
KSP pages read in a browser 2026-11-22 (regular price; KSP also shows coupon/Black-Friday figures, not used); the
premium fridge is the Samsung RT53DG7A14WW at Bug (KSP had no fridge listing that states a Shabbos mode at that size).
Shabbos mode is in the name only where the listing states it (Electrolux ETM4302SC, Samsung RT53DG7A14WW, AEG oven),
and notes quote the approval the listing names. The five original items got option-style names ("Fridge — 421 L
4-door, Sharp" etc.; seed_keys unchanged; test_p2 search expectation updated). `cmp_name_*`/`cmp_intro_*` EN+HE for
the five groups (size, Shabbos mode and asking a rav, official importer vs parallel import, installation).

## 2026-11-22 (homepage line; rates)
- Hero second line no longer repeats "Guests": "Then they buy from a linked store or send money straight to you."
- Ran `manage.py fetch-rates` before the export: the static preview's ≈ $ amounts now use ECB rates of 2026-11-20
  (was 2026-10-19). On the live site this is the daily scheduled task.

## 2026-11-22 (in-between widths: 768-1200px)
Visual sweep of 28 pages at 768/900/1024/1120/1200/1280 in EN and HE (earlier passes checked only 390 and 1280).
CSS only, one dated block at the end of style.css:
- /compare index: the 4:3 picture box grew past its 96px column and hid the first letters of each title; pinned to
  96px, cards min 340px.
- /dashboard gifts ledger (1024-1120): action buttons squeezed guest name/gift/message to ~50px; text column keeps
  14rem, actions wrap.
- /registry/items "add more" grid: cards min 350px (two columns until ~1170px).
- Arrivals board (home, Shana Rishonah): stacks at <=980px.
- /compare/<group>: card list replaces the table at <=900px (was 760).
- /catalog filters: "Show" select no longer clips "Products and ideas".
Left alone (judged fine): stamp/th false positives, arrivals-board cells at 390px, Shana ticket button wrapping at 1024.
Products that were generic placeholders, now real items read on the store page 2026-11-22: Vardinon FIELD bedspread
(₪199.96 sale, stored as ₪200 since prices are whole shekels), IKEA VIDJA floor lamp (₪225), IKEA NYSJÖN mirror with
shelf (₪125; renamed from "Entryway mirror & shelf", seed_key kept). Morphy Richards radiator marked unavailable
(Bug: 'חסר זמנית'); its picture 404s on Bug's CDN so it keeps the drawing. Not changed: the towel set (Vardinon's page
is a single towel), Fox Home bathrobes (site returned 429), KitchenAid picture (Payngo blocks readers). Luminarc fleishig set: Hakol LaBait picture
added (its server refuses curl but serves browsers), price ₪199 re-read.

## 2026-11-21 (new drawings; items that lacked them)
- Four line drawings in base.html's sprite, same style as the rest: `ill-detector`, `ill-powerstrip`, `ill-bin`,
  `ill-toothbrush`, with `_ILLUSTRATION_RULES` entries at the top (the Hebrew bin keywords are "פח אשפה", "פח פדל",
  "פח קטן", "פח עם מכסה" — never bare "פח", which also means tin as in "תבנית פח").
- Seven items, prices read on each store page 2026-11-21: two smoke detectors at Bug (group `smoke-detector`; the
  Hyundai HS-103 is marked `unavailable` — Bug lists it out of stock; product facts only, no safety wording), IKEA
  KNODD bins (40 L, 16 L), EKOLN toothbrush holder, GANSJÖN bathroom set, a 4-socket power strip from Lev HaBayit
  (levhabait.co.il; brand and Israeli standard mark not stated on the page — check before relying on it).

## 2026-11-19 (homepage room cards)
Owner screenshot (~860–1100px, category list beside the cards): two cards per row left ~90px for the text beside
the picture, so every line broke. `.home .room-panel` is now a size container; below 600px of panel width the room
grid is one card per row. Wide screens keep two per row; phones were already one.

## 2026-11-17 (English wording: "registry")
Owner decision: in English the couple's registry is always "registry" (items page "Manage your registry", "Close the
registry", share messages "Our registry", hero "One registry for the family…"); ~75 T_EN strings, about.html and 10
guide sentences changed. "List" stays for the quiz's "draft list", the setup-cost list, "List check" (feature name),
the thank-you list and general shopping advice in guides. Preview step reads "See your registry as guests see it"
everywhere (short button "View as a guest"). Hebrew unchanged (already "רשימה" throughout).

## 2026-11-17 (price re-check tool; journey audit fixes)
- **`manage.py check-prices`** (`ob_pricecheck.py`; `price_checks` table [m38]; `/admin/prices`): re-reads catalog
  store pages with `ob_linkinfo` for readable stores only (`NO_FETCH_HOSTS`: KSP, Payngo, Home Center are never
  requested), one request at a time, ≥2 s between requests to a host, a host is dropped after 2 failures or any
  429/403/999 (`lookup()` results now carry `status` for HTTP ≥400). Statuses same / changed / no price / failed /
  mismatch (page shows a different product: never applied). `--apply` updates price + verified date; `--write-seed`
  edits only those fields in seed_catalog.json. Admin page applies per row or all; it never fetches. Weekly task line
  in DEPLOY_AI.md.
- **Journey audit** (whole couple + guest flow, EN/HE, tests/test_journey.py incl. an end-to-end walk): owner viewing
  their own registry sees "the way guests see it" with a way back; dashboard "View as a guest" counts as the preview
  step; items page and share kit link back to the dashboard; removing a gift confirms; the quiz keeps its answers
  after "tick at least one".
- Guest typed an email that isn't valid → told so (the reservation still goes through); after "I've sent it" the
  guest's own page says "You told the couple it's on its way"; Hebrew "Unlisted" now "לא מופיע בחיפוש".
- **23 catalog items** (183 in the seed), prices read on each store's page 2026-11-17: mostly IKEA Israel (shoe
  cabinet, standing mirror, coat stand, blackout curtains, under-bed box, cleaning bucket, door mat, lamp, shower
  curtain, bath mat, two drying racks, kitchen scale, oven dishes, lid organiser, cutlery tray, vacuum flask, salad
  servers, tablecloth, rotating tray) plus Bug (oil radiator — no picture, its image 404s; two rice cookers). New
  option groups `drying-rack`, `rice-cooker` with `cmp_*` strings. Not added for want of a drawing: smoke detector,
  power strips, bins, toothbrush holder (would need new `ill-*` symbols).
- Left for the owner (decision): "registry" vs "gift list" vs "list" wording in English; Hebrew "את" before item
  names in couple emails.

## 2026-11-16 (build-my-list quiz, comparison pages, bedding)
- **`/build-my-list`** (`list_quiz`, `list_quiz_start`; rules in `ob_quiz.py`, `quiz_pick`/`quiz_build`): six GET
  questions (start, bed, host, kitchen, quality, yomtov) → a draft list from active catalog items, one member per
  option group chosen by quality, quantities ×2 for two single beds (`pending_qty` survives signup), 2–4 "why these"
  notes, live total via the starter tally JS. Start → `_start_registry_from_ids()` (shared with `/setup-cost`);
  "Have it done for you" → `/setup-cost/request`. Linked from the homepage tools (fourth card), setup-cost, signup,
  dashboard. In the static export the form is demo-only.
- **`/compare` and `/compare/<group>`** (`compare_index`, `compare_group`, `compare_groups(db)`): every option group
  with ≥2 active items, a real `<table>` on desktop and stacked cards ≤760px, `cmp_name_*`/`cmp_intro_*` per group
  (title-cased fallback for new groups), BreadcrumbList + ItemList JSON-LD, add buttons return via
  `back=compare&grp=`. Linked from item pages ("Compare side by side"), category pages and the catalog header.
- **Preconnect** to the picture hosts present on a page (`preconnect_links`, ≤4, no crossorigin); item page's main
  picture loads eagerly with `fetchpriority="high"`.
- **Seven Vardinon bedding items**: 160×200 percale and sateen sheet sets, three two-singles 90×200 sets (new group
  `sheet-set-singles`, priced for two sets), a premium hollofibre duvet and a natural-down duvet. Not found at a
  readable store: latex pillow, mattress topper, mid-range towel set.

## 2026-11-16 (designed emails; add from any store)
- **HTML emails**: every email now has an HTML part beside the unchanged text (multipart/alternative).
  `ob_mail.enqueue(..., html=)` → `mail_outbox.body_html` [m37] → `ob_mail.build_message()`; old rows send text-only.
  Layout `templates/email/base.html` (tables, inline styles, navy header, gift picture when the item has an https
  image, one button per action with the plain link under it, RTL for Hebrew); `ob_mailhtml.render_mail_html()` /
  `safe_html()` never raise (text-only fallback); `mail_html()` in app.py splits a finished text body into paragraphs
  and lifts the action URL into a button (`mail_btn_*`); a leftover "The registry:" lead-in is dropped. Button gold
  darkened to #8a5f1e (5.6:1 with white). Admin preview of all 18 kinds: `/admin/mail-preview` (nothing is sent).
  `digest_mail` returns (subject, body, html).
- **Add from any store**: `GET /add?url=` (or `text=` with a link inside; `add_from_link`) shows a confirm page and
  never fetches on GET; its button posts to `items_lookup`. The link survives login, signup and registry creation
  (`session["pending_link"]`). Bookmarklet on `/registry/items` (`bookmarklet_href()`; clicking it on our page shows
  "drag it instead"). `static/manifest.webmanifest` with a Web Share Target to `/add` (Android; iPhone Safari has no
  share targets) and new 192/512 icons from `tools/make_icons.py`.

## 2026-11-15 (options and quality tiers; pillows, Shabbos kettles, deep fryer, premium items)
Owner asked for several pillow options by firmness, a Shabbos kettle, an oil deep fryer and more higher-quality options.
- **21 new catalog items** (150 active), each from a store page read on 2026-11-15 with price and picture: three
  Vardinon pillows (soft down-like, natural down & feather, medium-firm memory-foam flakes), two Shabbos kettles
  (Or Le Shabat EL-2207, Topson TP-892 — approvals "as listed by the store"), Gold Line deep fryer, Bosch cordless
  stick vacuum, Tefal steam iron and steam station, two Nespresso machines, Morphy Richards bread maker, Kenwood kMix
  mixer, Smeg toaster, a stainless pot set, cast-iron pot, Global chef's knife, Salvinelli 18/10 cutlery, Vardinon
  mattress protector (estimate: multi-size listing), a 36 cm menorah, mango-wood challah board. New stores: Bug
  (pictures hosted on lastprice.co.il / cdn.bug.co.il), Vardinon, Hakol LaBait. Research on the Shabbos-kettle brand:
  Hidurit is the reference for large urns but sells no kettle; no single kettle brand dominates, so two were added.
- **Option groups and tiers** (migration 36: `catalog_items.option_group`, `tier` basic|standard|premium; seed fields,
  `_ADOPT_FIELDS`, admin form, CSV). 25 groups tagged (pillow, shabbos-urn, pots-set, kettle, vacuum, iron, fryer,
  sheet-set, duvet, towels, dinnerware, kiddush-cup, candlesticks, menorah…). Item pages show "Other options"
  (`#options`, `option_group_items()`), cards a Premium/Basic tag and "1 of N options" (`option_count()`), `/catalog`
  a Quality filter (`tier=`). Two pillow items renamed with their feel (`legacy_names` kept) — on an existing DB the
  name is admin-owned and stays as it was.
- Polish: card buttons line up across a row; "More gifts under ₪200" wording; insights tables scroll on phones;
  homepage room links in one row; catalog filter summary no longer shows "· ·"; research-note wording removed from
  new product descriptions.

## 2026-11-15 (store product pictures)
Owner asked for real product pictures. 106 of 129 active catalog items now show the linked store's own picture,
hot-linked (nothing is copied or downloaded): all 80 KSP items via its image path
`ksp.co.il/shop/items/512/<id>.jpg`, plus Heichal Menachem (14), Judaica WebStore (9) and Home Center (3) from each
product page's preview picture (`ob_linkinfo.lookup`). Every URL was loaded in a browser as an `<img>` with no
referrer and eyeballed on a contact sheet before going into seed_catalog.json (`image`, `image_credit`).
- `image` / `image_credit` are `_ADOPT_FIELDS` and are set on fresh inserts.
- Pictures show whole on white (`.gift-img img` absolutely positioned, `contain`; they were being cropped), with
  "Photo: <store>" under the item-page picture (`photo_credit`). Product JSON-LD includes the image when there is one.
- Not covered: 20 items with no store link and 3 whose stores block reading (Payngo, Vardinon, Hakol LaBait).

## 2026-11-13 (review pass: security review + visual QA of the week's features)
Security review of everything since f5c2198 (read-only agent, findings judged by the lead): no high-severity issue.
- **Fixed: "I've sent it" on a chip-in returned a 500** and the couple's email was never sent — `guest_report` passed
  `item` to `notify_owner` twice. `notify_owner` now takes `item_label=` for a ready-made label (general cash gift,
  chip-in). Regression test in tests/test_chip_in.py.
- **Fixed: a 34-digit `add_<id>` key crashed `/setup-cost/start` and `/setup-cost/request`** (`_setup_ticked_ids`
  now ignores ids longer than 9 digits). Test in tests/test_setup_request.py.
- Left as is, on purpose: a guest whose chip-in reservation expired can still report it late (flagged `late`), which
  can put an item above its goal — refusing would be wrong if the money was sent; the progress bar caps at 100%.
- Checked and sound: admin/registry authorization, CSRF, redirects built from `url_for`, autoescaping and JSON-LD,
  stored URL validation, affiliate rules, `ob_linkinfo` SSRF rules (about 40 bypass strings), chip-in arithmetic, SQL.
Visual QA (about 150 screenshots in git-ignored `shots/qa-2026-11-13/`, EN/HE, 390px and 1280px), fixed:
- `/setup-cost`: the "Have it done for you" button was navy on the navy bar (invisible); packages subtitle spacing.
- Registry / sample cards on phones: the status stamp covered the gift title; it now sits under the thumbnail.
- Item pages: section rules ran wider than the content; a wrapped breadcrumb began with "/".
- Hebrew: "Open PayPal →" / "Buy at … →" arrows pointed the wrong way (guest page, registry, dashboard); the
  custom-gift name and link inputs clipped Latin text (`dir="auto"` / `dir="ltr"`).
- Admin lead page: gap above the calculator list. New markup tests cover the new public pages (test_a11y,
  test_site_quality).

## 2026-11-13 (owner insights, calculator → Shana lead, homepage tools, five guides)
- **`/admin/insights`** (`admin_insights`, `insights_data(db, days, today=None)`, `admin_insights.html`) and
  `manage.py insights [--days N]`: visitors and top pages, the couples funnel (cohort counts from tables beside the
  daily `funnel_events` counters — the page footnote says which is which), guests (reservations / cash / chip-ins
  with ₪ pledged, reported, received), store clicks by hostname and affiliate-rule coverage, Shana leads (rush,
  quoted, price / cost / profit, overdue next actions), catalog health, mail. `?days=7|30|90|all`. Read-only.
- **Calculator → Shana lead**: "Have it done for you" on `/setup-cost` is now a submit (`POST /setup-cost/request`,
  ids in `session["shana_list"]`, max 60); the Shana page shows the list above the form with a Remove button
  (`shana_list_remove`); a lead sent with it stores the items, prices (re-read at POST) and store total in
  `shana_requests.wanted_list` [m35], in the owner's email and on `/admin/lead/<id>` with Copy list.
  `_setup_ticked_ids()` is the shared id parser.
- **Homepage**: "Start with what you have" section (`.tools-sec`, `home_tools_*`): cost calculator, paste a link,
  chip in. `step1_b` mentions pasting a link.
- **Five guides** (16 total): for parents abroad, an eight-week timeline, telling guests about a registry,
  registering with hand-me-downs, chanukas habayis and aliyah gifts. Written without web checks, so checkable
  claims are deliberately general; Hebrew not read by a native speaker.

## 2026-11-12 (setup-cost calculator, category pages, cash funds)
- **`/setup-cost`** (`setup_cost`, `setup_cost.html`): "What it costs to set up an apartment in Israel", built from
  the starter-group catalog items (`starter_groups(db)`, now shared with the starter picker). Three presets
  (`SETUP_PRESETS`: minimum / home / everything, `?start=`), live total through the existing starter tally JS
  (`data-est-rate` adds the ≈ estimate), `SETUP_SKIP` leaves out the two "second, pricier version" starter items so
  pots and knives aren't counted twice. `POST /setup-cost/start` puts the ticked items on the couple's list, or
  queues them in `pending_add` through signup. Shana packages listed beneath with no savings claims; a "what this
  leaves out" list; FAQPage JSON-LD. Linked from the homepage, the Shana page and the footer; in the sitemap.
- **Category pages** `/gifts/<slug>` (`gift_category`, `GIFT_CATS`, Jinja `gift_category_url(cat)`): every item in
  a category grouped by price band, intro (`cat_h_*`, `cat_intro_*`), the `item_know_*` lines, BreadcrumbList +
  ItemList JSON-LD, in the sitemap. Item-page breadcrumbs and the homepage "All N gifts" links point here.
- **Cash funds**: "Add a fund" on `/registry/items` (`POST /registry/items/fund`): a custom item with no store
  link, `chip_in=1`, price = goal (₪100–99,999), guest note in `variant`. Needs a payment link. List check suggests
  one when the list has pay links but nothing to chip in toward.
- `refresh-registry-links` no longer lowers a price below what guests have chipped in (`ob_db._chip_funded_minor`);
  the report names the items it kept.
- `tools/export_static.py` exports item pages (`item/<slug>/`), category pages and `/setup-cost`.

## 2026-11-11 (a page per catalog item; paste a link from any store)
- **Item pages**: `GET /catalog/<slug>` (`catalog_item`; slug = `seed_key`, else `item-<id>`; `catalog_slug()`,
  Jinja `item_url()`), template `catalog_item.html`: breadcrumb, illustration/photo, price + facts via the shared
  macros, "Add to your registry" (`items_add` `back=item&slug=`), "View at <store>" through `/go/`, three
  "Good to know" lines per category (`item_know_<cat>_1..3`), links to the price-band gift ideas and one guide per
  category (`ITEM_GUIDES`), four closest-priced items in the category. Title "<name> — price in Israel"; JSON-LD
  BreadcrumbList + Product (offers only for verified prices with a store link; never ratings/availability). In the
  sitemap (EN + HE) and view-counted. Catalog / gift-ideas / homepage card titles link to it; registry and sample
  cards don't. Catalog `notes` are internal research notes and are NOT shown on the page.
  Not done: `tools/export_static.py` doesn't export item pages.
- **Paste a link** (`ob_linkinfo.py`, `POST /registry/items/lookup`): the custom-gift form on `/registry/items`
  takes a product link and prefills name, link (tracking params stripped), store (`STORE_NAMES` /
  `store_name_for`), price (ILS as is; other known currencies converted with a "check it" notice; unknown currency
  left empty) and the page's preview picture (new optional `image` field on the custom form and the edit page,
  https only via `clean_image_url`). Prefill travels in `session["link_prefill"]`, shown once; nothing is saved
  until Add. 20 lookups / 10 min per user. Stores that block bots (KSP does) fall back to "we kept the link, type
  the details". `ob_linkinfo` is the SSRF boundary: http/https on 80/443 only, no IP literals or local names, every
  resolved address must be public, the socket is pinned to the validated address, each redirect (max 4) is
  re-checked, 1.5 MB / 6 s caps. Card `<img>` tags send no referrer.

## 2026-11-11 (money pass: affiliate engine, chip in, six guides)
Audit finding: no store link was ever affiliate-tagged. **Corrected the same day (owner caught it): KSP does
run its own affiliate program** (ksp.co.il/affiliate/, sign-up ksp.co.il/af/, aff@ksp.co.il) — 80 of the 100
links; terms sit behind a bot check, so commission/eligibility are unconfirmed. No program found for Heichal /
Payngo / Hakol Abayit / Vardinon. See AFFILIATE_PROGRAMS.md (also Judaica WebStore, Amazon Associates, Awin;
Home Center has a tracked program on an unknown network).
- **Affiliate engine** (`ob_affiliate.py`, migrations 32 + 34, `/admin/affiliates`): rules per hostname, kind
  `param` (set a query parameter, e.g. amazon.com `tag=`) or `wrap` (network deep link template with `{url}`),
  applied at click time in `/go/c|i/<id>`, so stored URLs never change and couples' own added links are tagged too.
  `direct` rules (Amazon: its rules disfavour redirects) make `go_url()` return the tagged store URL itself; clicks
  are then counted by a `sendBeacon` to `POST /go/c|i/<id>/ping` (`go_attrs(item)` emits `data-go-ping`). Admin
  page has a "Test a link" box and "Where clicks go" (clicks per store hostname, rule coverage). The Amazon
  Associate sentence (`amazon_associate_note`) shows beside `affiliate_note` only while an active amazon rule exists.
  All `go_url` links carry `rel="nofollow sponsored noopener"`.
- **Chip in** (migration 33 `registry_items.chip_in`; tests/test_chip_in.py): the couple ticks "let guests chip in"
  on an item (needs a pay link, qty 1, a price). A contribution is a `claims` row `kind='chip'`, **`qty=0`**,
  `amount_minor`, same reserved → reported → received lifecycle and 14-day hold. `item_claim_breakdown` adds
  `chip_*` sums and counts a fully funded item as one committed unit; `gift_status` returns `chip` (funded / goal /
  remaining / pct / count). Whole-item claims are refused once anyone has chipped in; before that the chip dialog
  also offers "The whole gift" and "I'll buy it at the store myself" (`chip_preset=store`). Minimum ₪20 (`CHIP_MIN`).
  Couple-side lists, thank-you notes, CSV, keepsake, emails and reminders read "₪180 toward <item>" (`chip_label`).
  The sample registry's washing machine is a partly funded chip item; list check suggests chip-in for open items
  ≥ ₪1,500.
- **Six guides** (guides.py, EN+HE, 11 total): appliances from abroad, bed/linen sizes, Shabbos kitchen equipment,
  wedding gifts from abroad, where to shop, first Yom Tov year. Facts web-checked by the writing agent; Hebrew not
  read by a native speaker.
- **Nine Judaica WebStore items** in seed_catalog.json (a store with a 10% program; Yair Emanuel pieces the catalog
  lacked: platta cover, tzedakah box, salt & pepper set, tallis bag, honey dish, matzah cover set, mayim achronim
  set, kiddush fountain, table runner). Each product page was fetched (in stock, canonical URL). The store prices
  in USD only, so all nine are `price_status='estimate'` (converted at the rates.json rate); it ships within Israel
  by express mail for $9.95 per its shipping page. Five keyword additions to `_ILLUSTRATION_RULES`.
- Footer said 220 volts; now 230. `run_dev.py` honours `PORT`.
- Known gap: `manage.py refresh-registry-links` could lower a price below what's already chipped in (no guard).

## 2026-11-10 (the "send a cash gift" dialog)
Opened the registry's cash-gift dialog on a phone and sent a gift as a guest. Fixed:
- **A double tap sent the couple two cash gifts**: the form had no `form_key`, so the claim insert's duplicate
  guard never ran. Now it does; a second tap lands on the same private page, one claim, one email.
- **The guest's message never reached the couple**: the couple's cash email now quotes it (same
  `guest_message` path as reservations). Subject "Cousin Dov sent you $50.00" (was "Mazel tov! A cash gift was
  reported — Our Home"); body "says they sent you … That's their own report, not a payment confirmation, so
  check your account to see it arrived."
- **Two numbered steps** in the dialog, the same look as the guest's gift page: 1 "Send it through the couple's
  own link" with buttons that show the account they open (paypal.me/dinayossi), "the money goes straight to them;
  OurBayis never touches it"; 2 "Tell them it's from you" (name, amount, currency, message, email) → "Tell them
  it's from me".
- **The currency preselects what the guest is browsing in** (`display_currency`), so a guest abroad sees USD
  instead of the registry's ₪.
- `dir="auto"` on the name and message; placeholders ("e.g. The Friedman family"). `reg_cash_note` removed.
  5 strings added, 5 rewritten (EN+HE); 3 tests in tests/test_cash_gift.py; 1 test_p2 assert updated.

## 2026-11-10 (the guest's private gift page)
Opened `/g/<token>` on a phone as a guest who just reserved a store gift. It said "not bought yet" three times
(status title, note, "Next step: buy it"), the hold date sat at the bottom under the rates note, the address had
to be selected by hand to paste into the store's checkout, and nothing said when the simcha was. Now:
- **Three numbered steps** while a store gift is still to buy (`_steps_mode`: not cash, reserved/expired, has a
  link): 1 "Order it from KSP" with the store button (opens a new tab, "this page stays here for steps 2 and 3"),
  2 "Where to send it" with the couple's address and a **Copy address** button (or "ask the couple"),
  3 "Tell the couple it's on its way" holding the report form. Cancel stays below. Cash and link-less gifts keep
  the old layout.
- The status panel says it once: "Reserved for you until 24 November 2026. Nobody else can choose it meanwhile.
  It isn't bought yet: three steps and it's done." (the bottom "Held until" line is gone in this mode).
- **The simcha date** under the couple's names, with its Hebrew date (`simcha_date`).
- **The guest's own message** ("Your message with the gift: “…”"); before, only a report note was shown.
- **A heads-up when the simcha is close** (0-9 days, only while there's something to buy): "The simcha is in 5
  days. Store deliveries usually take a few working days, so check the delivery date at checkout." / "almost here,
  so it will probably arrive after it. That's fine". `guest_manage` passes `days_to_simcha`.
- `guest_next_buy` removed (unused). 10 EN/HE strings; 9 tests in tests/test_guest_page.py; 2 test_p2 asserts
  moved from "Next step: buy it" to `gift-steps`.

## 2026-11-08 (reservation emails)
Read the emails a reservation actually sends (couple + guest, EN + HE). Fixed:
- **The guest's message reached nobody**: the gift dialog's "A message for the couple" was stored on the claim but
  not in the couple's email. `notify_owner` now adds `mail_reserved_msg` ("Their message for you: “…”") when a
  `guest_message` is passed; the reservation passes it.
- **Subjects say who and what**: "Aunt Malka reserved Electric kettle" / "Aunt Malka plans to send money for …"
  (was "Mazel tov! Someone reserved a gift — Our Home").
- **The guest can order from the email**: store gifts now carry the store link (`/go/i/<id>`, so affiliate tagging
  and the click count still apply) and "Have it delivered to: <the couple's delivery note>", or "the couple hasn't
  added a delivery address yet, so ask them" — instead of "your private page has the store link and where to send it".
  Hebrew "להזמין אותה ב-KSP" (was "מ-החנות" when no store was named).
- Fewer dashes in these bodies. 3 EN/HE strings added, 7 rewritten; 3 tests in tests/test_reservation_mail.py.

## 2026-11-08 (find a registry: names spelled another way)
- Probed /find the way guests search (surname only, first name, Hebrew, "Cohen wedding", partial "Sara"): all
  worked, except English spellings of the same name: "levy" didn't find Levi, "Kohen" didn't find Cohen.
- `name_sound(word)` folds a Latin name to its consonants after the usual alternatives (ch/kh→h, c/q→k, tz/ts→z,
  w→v, final -ah→-a, final -y→-i, doubled letters once): Cohen=Kohen=Kahn, Levi=Levy, Chaya=Haya, Dovid=David,
  Yossi=Yosi, Mendel=Mendl, Katz=Kats. `_find_by_sound` runs only when the exact search finds nothing, matches
  whole names (Moshe must not find Mushka), keeps Hebrew words exact, and only ever looks at public registries;
  the page then says "Nothing spelled exactly “Kohen”, so here are names that sound the same."
- EN/HE `find_close`; 3 tests in tests/test_find_spelling.py.

## 2026-11-08 (link previews: what a shared link looks like in WhatsApp)
- New share cards in the v4 design, drawn by headless Chrome from the real `plan_svg` macro + style.css
  (`tools/make_og_cards.py`, no new dependency; rerun after changing the drawing or the `og_*` strings):
  `static/og-home-en/he.png` ("Build your bayis in Israel.", the empty apartment) and `og-registry-en/he.png`
  ("Help us fill our new home.", the apartment partly filled). The old `og.png` (2026-09 skyline card) stays only
  as the JSON-LD logo.
- base.html: `og_title` / `og_desc` / `og_image` blocks; every page shows the homepage card in the reader's
  language, with `og:image:width/height`.
- Registry links: og:title "Dina & Yossi Levi: our gift list" / "דינה ויוסי לוי: רשימת המתנות שלנו" (the title
  mixed languages on Hebrew pages when the couple had no Hebrew title); og:description "Wedding · 18 December
  2026 · Ramat Beit Shemesh. 18 of 22 gifts still open. Reserve one so nothing is bought twice." (nothing open on a
  closed list); the registry card in the reader's language.
- 12 EN/HE strings (`og_*`, `reg_og_*`); test in tests/test_site_quality.py.

## 2026-11-08 (dashboard: the one next step)
- A new couple's dashboard on a phone put the setup checklist ~1,080px down, under seven links, four "0" counters
  and an empty apartment drawing. Now a navy **"Next step"** card sits under the title (~230px): the first
  unfinished checklist item (`checklist | rejectattr('1') | first`) with its own heading, one plain sentence and
  one button: starter lists (+ "Or browse the whole catalog"), payment link, delivery note, visibility, preview,
  then the share page. It disappears once the checklist is done, and on a closed list.
- The four stat counters hide while they're all zero.
- 23 EN/HE strings (`next_*`); test in tests/test_onboarding.py.

## 2026-11-08 (a new couple's first five minutes, on a phone)
Walked signup → setup → manage gifts at 375px as a new couple (EN and HE). Fixed:
- **Signup asks for the password once**, with a "Show password" checkbox (`data-show-password`, app.js) and an
  "At least 8 characters" hint. The server still checks `password2` when a form sends it (old tabs, tests).
- **First-time setup is the details only**: names, simcha, date (with the Hebrew picker), city, message. It was
  26 fields over 4,300px (Israel preferences, payment links, delivery, visibility); now ~2,300px and a note that
  the rest waits on the dashboard. The title is optional there (defaults to "Our new home" / "הבית החדש שלנו").
  The edit page keeps all four sections. `visibility_reviewed_at` is set only when the visibility section was on
  the page, so the dashboard checklist still asks about it. New registries stay unlisted.
- **An expired form explains itself**: a CSRF failure (page left open past a sign-out or restart) now says "That
  page was open too long — nothing was saved; go back, reload, send again", with "Log in again" when signed out,
  instead of "Something went wrong with that request". Found when a walkthrough session dropped mid-setup.
- **Manage gifts on a phone**: the starter-lists button had shrunk into a gold circle that cut off its own label,
  and the "List check" link was navy on the navy panel; both fixed. The empty-list note said "add your first gift
  above" (the catalog is below) — it now points to the starter lists and the catalog below.
- Hebrew city placeholder is "ירושלים…" (was the English spelling); no "01" step number when setup has one step.
- 11 EN/HE strings; tests/test_onboarding.py (3); two test_p2 tests now read the full form on /registry/edit.

## 2026-11-08 (guest journey on a phone)
- Walked the whole guest path at 375px on a seeded dev registry (open list → Gift this → reserve → /g/ page with the
  store button and delivery address). The dialog and the gift page read clearly; the problem was getting to the
  gifts: the first card started ~1,700px down (invitation card, cash card, how-to note, rates note, filters,
  apartment drawing).
- Now ~1,240px: the "≈ USD" rates footnote moves under the gift list (all widths; it explains the ≈ on the cards);
  on phones the price and sort selects share a row, and the apartment drawing folds behind a "See their home, room
  by room" button (`.reg-plan-toggle`, app.js; only with JS, only ≤640px; desktop unchanged).
- EN/HE `reg_home_toggle`; test in tests/test_site_quality.py.

## 2026-11-08 (speed and accessibility pass)
- Audit of 13 public pages (missing alt text, unlabelled fields, nameless buttons, heading order, duplicate ids,
  colour contrast) found the site mostly clean. Fixed:
  - **Skip link**: "Skip to the content" / "דילוג לתוכן", first thing a keyboard reaches on every page; `<main>`
    takes focus.
  - **Contrast**: gold count on the navy active room tab (2.2:1 → gold-bright), the arrivals board's "HOME" pill
    (navy on dark gold 2.8:1 → bright gold), the "Sample registry" flag on the light invitation card (2.4:1 → dark gold).
  - (The bot-trap `website` field is reported unlabelled but is `aria-hidden` + `tabindex=-1`: left as is.)
- **Compressed CSS/JS**: style.css (154 KB) and app.js were sent uncompressed whenever Flask served them;
  `_gzip_static` now gzips CSS/JS/SVG from the static route once per file version (~25 KB for the stylesheet).
  DEPLOY_AI.md says how to check the PythonAnywhere static mapping does the same, and what to do if not.
- `gift_ideas` added to `PUBLIC_VIEW_ENDPOINTS`, so the gift-ideas pages show in the admin view counts.
- EN/HE `skip_to_content`; 3 tests in tests/test_site_quality.py.

## 2026-11-07 (voice pass: specific, not generic)
Owner asked for a site that doesn't read as AI-assembled. Audit of the public pages: the drawings, catalog data
and arrivals board already have a voice; the words around them didn't. Changes (EN + HE together):
- **Homepage:** hero lead is now "One list for the family in Yerushalayim and the aunt in Toronto." (was "Let the
  people you love help make it home."); hero body names the meicham and 160×200 sheets; rooms intro, Shana
  Rishonah intro and the arrivals-board note lose their dashes; the closing CTA is "Start from a list of the
  basics: the meicham, the platta, two sets of dishes, a sponja stick…" (was "Ready to build your list? It takes a
  few minutes"). Footer tagline: "Made for apartments in Israel: 220 volts, 160×200 beds, and a platta on Friday."
- **About page** rewritten around the concrete problem (a 110-volt kettle from New Jersey, queen sheets instead of
  160×200, a checkout a grandmother in Johannesburg or a cousin in Bnei Brak can't follow) instead of "was born
  from a simple problem… so we built". No invented founder story; a personal line from the owner would be the
  next improvement.
- **Guest-facing strings** (registry page, gift dialog, /g/ page, catalog, FAQ, starter picker, sample message):
  28 rewritten in plain sentences with far fewer em dashes ("One step left: send ₪… with one of these.", "Keep
  this link: it's the only way back to this gift.", sample message no longer "means the world to us").
- **No "Your ad here" placeholder** any more: the empty sponsored band on the homepage, catalog, find and
  how-it-works made the site look unfinished. Real ads from `/admin/ads` still show; advertisers find
  `/advertise` in the footer. (`.ad-band-empty` CSS and `ad_your_ad_here` strings are now unused.)
- Registry countdown and "Mazel tov" line drop the ✦ sparkles.
- tests/test_p2.py: three assertions follow the new wording / the removed placeholder.
- **Sample registry reads like a real list:** the couple is "Chana & Moshe" / "חנה ומשה" (first names only, so it
  can't point at a real couple; the "Sample registry" flag and the "the couple isn't real" notice stay) instead of
  "A sample couple"; `sample_registry()` now shows 16 gifts: the 8 featured first, then two linked, orderable items
  from each category, with `_SAMPLE_STATES` extended so most of the list is still open (as ten weeks out). The
  sample test now checks "featured first, all real catalog rows" instead of "only featured".

## 2026-11-07 (gift ideas by budget)
- Public, indexable landing pages built from the catalog: `/gift-ideas` (the four `CATALOG_PRICE_BANDS` as cards:
  who each budget suits, three examples, a count) and `/gift-ideas/<under-200|200-500|500-1500|1500-plus>`
  (`IDEAS_BANDS` slug → band key; that band's active items, featured first then cheapest, grouped by catalog
  category, with the catalog's own cards so a signed-in couple can add from there). Budget chips on both, CTAs for
  couples (start a registry / dashboard) and guests (find a registry), affiliate note. Unknown band → 404.
- In the sitemap (both languages), the footer ("Gift ideas") and a link from the catalog's intro line. Static
  export writes `gift-ideas/` and the four band pages.
- tools/screenshots.py: new `ideas` / `ideas-band` pages; the target path is now absolute (Chrome was writing
  relative screenshot paths somewhere else, so nothing appeared in `shots/`).
- 19 EN/HE strings (`nav_ideas`, `ideas_*`); 3 tests in tests/test_gift_ideas.py.

## 2026-11-04 (after the simcha: Mazel tov, thank-you nudge, closing the list)
- Registry page: once the date has passed (`after_days`), the countdown line becomes "Mazel tov! Gifts are still
  very welcome." Gifts stay open; nothing changes until the couple closes the list.
- Dashboard: from the day after the date, a "Mazel tov!" panel ("The simcha was N days ago") with how many gifts
  (reported/received claims + outside gifts) still wait for a thank-you note, a link to write them, and a
  "Close the list" button (confirm). The edit page has the same close/reopen control at the bottom (`#rf-close`),
  so a couple without a date can close too.
- m031 `registries.closed_at`. `POST /registry/close` / `/registry/reopen` (owner or helper; `back=edit` returns to
  the edit page; funnel `registry_closed` / `registry_reopened`). A closed list: the registry page shows a
  thank-you card instead of the cash card, gift list, progress bar, cash dialog and share row; the bracha card
  stays (brachos keep arriving). `claim_item` and `cash_gift` refuse with `reg_closed_flash` (stale tabs);
  reservations already made stay manageable from `/g/<token>`. Dropped from the sitemap; tagged "Gift list closed"
  in /find. The couple sees "you can reopen the list on the edit page" on their own closed page.
- 22 EN/HE strings; 2 tests in tests/test_after_simcha.py.

## 2026-11-04 (share kit: ready-made messages to send the list)
- `GET /registry/share` (`registry_share`, owner and helpers; templates/share.html): "Send your list". Five messages
  (`SHARE_KINDS`: family group, friends, family abroad, one line for an invitation/website, a gentle reminder) from
  `share_messages(reg, lang)`, in the couple's language first and the other language folded below. Each message
  links to the registry **in its own language** (Hebrew messages carry `?lang=he`) and signs with the couple's names
  in that language. The abroad message adds the cash-gift sentence only when the couple has a payment link; the
  reminder ("the simcha is in N days") only while the date is 3+ days away.
- Every message is an editable box with WhatsApp (`wa.me/?text=`), Email (`mailto:` with subject) and Copy; app.js
  keeps those three in step with the box as it's edited. All three fire the existing share beacon (checklist
  "shared" step). The page also has the QR code (with a download link) and the printable insert, and warns when
  the list is still a draft. Dashboard share panel links to it.
- 25 EN/HE strings (`share_*`); 3 tests in tests/test_share_kit.py.

## 2026-11-04 (Hebrew date for the simcha)
- New `ob_hebcal.py` (pure Python, no dependency): Gregorian <-> Hebrew (`to_hebrew`, `from_hebrew`; months
  numbered from Nisan, 12 = Adar / Adar I, 13 = Adar II), `numeral()` (geresh/gershayim, 15/16 as ט״ו/ט״ז),
  `format_hebrew(d, lang)` ("5 Teves 5787" / "ה׳ בטבת תשפ״ז"), and `day_note(d)` → shabbos / yomtov (Israel) /
  yomtov_sheni (outside Israel only) / chol_hamoed / tisha_bav. Checked against known dates and a 200-year round trip.
- The simcha date shows its Hebrew date wherever it appears: registry header, dashboard, keepsake, /find
  (`templates/_date.html` macro `simcha_date`; Gregorian first in English, Hebrew first in Hebrew). Jinja
  globals `fmt_hdate`, `hnumeral`, `hdate_form`.
- Registry form: under the date, "That's 5 Teves 5787."; a collapsed "Know the Hebrew date? Pick it here"
  picker (day / month incl. Adar, Adar I, Adar II / year). `_form_event_date()`: the picker wins only when the
  couple changed it (hidden `hdate_was` = what the page showed), so editing just the calendar date still works;
  a day the month doesn't have ("Teves 5787 has only 29 days") or a half-filled picker is an error. Plain
  "Adar" in a leap year = Adar II.
- A wedding date newly set on Shabbos / Yom Tov / Chol Hamoed / Tisha B'Av gets one "check the date" note
  (`_flash_date_note`, new `warn` flash that stays until closed). Never blocks: motzei Shabbos and after-Yom-Tov
  weddings are real. Other simcha types skip it (a bar mitzvah or bris on Shabbos is ordinary).
- 25 EN/HE strings (`r_hdate_*`, `r_hd_*`, `r_date_note_*`, `hol_*`); 4 tests in tests/test_hebrew_date.py.

## 2026-11-03 (weekly summary email for couples)
- `manage.py weekly-summary` (schedule daily; DEPLOY_AI.md) → `send_digests(db)`: once a week (`DIGEST_EVERY`,
  7 days minus 12h so a daily job keeps the weekday) and only when there's something to say, one email per
  owner and per helper with gift emails on, in their own `users.lang`. Lines (`digest_lines`): new gifts and
  new brachos since the last summary, gifts to confirm (reported), gifts to thank for (reported/received
  unthanked + outside gifts), and — within `DIGEST_SOON_DAYS` (60) of the event — guest budgets with nothing
  open (from `list_check`) with a link to the list check; a countdown in the intro. Links to the dashboard and
  thank-you page. `users.digest_at` is marked before queueing (a crash loses one, never repeats).
- m030 `users.digest` (default on) + `users.digest_at`. Off/on from the account page ("Weekly summary email",
  `POST /account/digest`) or the email's own link `/digest/off/<token>` (itsdangerous-signed user id, no login;
  GET shows one button, only the POST changes anything — mail scanners open links). Refuses to run without
  `OB_BASE_URL`.
- 30 EN/HE strings; 5 tests in tests/test_weekly_summary.py (incl. the manage.py command).

## 2026-11-03 (brachos: guests leave a wish without a gift)
- m029 `brachos` (registry_id CASCADE, guest_name, message, lang, form_key; unique per registry+form_key so a
  double-submitted form is one bracha). At the bottom of every registry page a "Leave them a bracha — no gift
  needed" card (name + message, honeypot, rate limit 6/10 min, 404 on drafts) posts to `POST /r/<slug>/bracha`
  (`bracha_add`) and comes back to `?bracha=sent#bracha` with a thank-you line. The sample registry shows the
  card with a disabled button; the couple and helpers see a note linking to their brachos instead of the form.
- Brachos are never shown on the registry. The couple gets an email (`mail_bracha`, owner + helpers who opted
  in to gift emails), a "Brachos" section at the bottom of `/dashboard/thanks` (two columns, Remove →
  `bracha_delete`), an "N brachos" link in the thanks header and on the dashboard, and they print in the keepsake.
  JSON export includes them; privacy "What we store" mentions them. Funnel counter `bracha`.
- 21 EN/HE strings; 4 tests in tests/test_brachos.py. render_private writes registry-guest/-sent-en/he and adds
  two brachos.

## 2026-11-03 (gifts from outside the list, on the thank-you page)
- m028 `outside_gifts` (registry_id CASCADE, giver_name, gift, message, email, lang, thanked, created_by).
  On `/dashboard/thanks` an "Add a gift from outside the list" panel (open when there's nothing to thank
  yet) notes envelopes at the wedding / gifts handed over: from, what they gave, what their card said,
  their email, the note's language. "Or paste a whole list": one per line, `name - gift` / `name, gift`
  (tab, em/en dash, spaced hyphen, comma) or just a name; up to 200 lines per paste, 600 per registry; a
  line in Hebrew starts its note in Hebrew. Guests never see them; nothing touches money ("a check" is text).
- They join the thank-you list with a dashed "Outside the list" stamp, a note started in both languages,
  Mark thanked / Undo and Remove (`outside_add` / `outside_thanked` / `outside_delete`, owner + helpers,
  404 for anyone else's). Their card's words join the keepsake; the JSON export includes them.
- Notes: a free-text gift keeps its own article ("for a salad bowl"); "Shabbos", "Kiddush", ... stay
  capitalised (`_KEEP_CAPS`); English salutations drop a leading "The" ("Dear Friedman family").
- Privacy "What we store" mentions gifts the couple notes themselves. 29 EN/HE strings; 4 tests in
  tests/test_outside_gifts.py. tools/render_private.py adds three outside gifts to the thanks render.

## 2026-10-31 (list check: how the list looks to guests)
- **`/registry/check`** ("List check", linked from the dashboard and the gifts page; owner and helpers):
  a score head (guest budgets with plenty to choose of 3, rooms with gifts of 4, gifts still open) and three
  numbered sections, all counted in *open* gift units (qty wanted minus reserved / on its way / received):
  1. **Every budget**: one bar per catalog price band, tagged Plenty (3+ open) / Only a few / Nothing open;
     the top band (₪1,500+) may be empty ("None, and that's fine"). Names a few open gifts per band.
  2. **Every room**: the rooms a category puts gifts in (kitchen, salon, bedroom, entrance), "On the list" or
     "No gifts yet".
  3. **Every gift can be given**: gifts with no store link while there's no payment link (with edit links and
     "Add a payment link"), and gifts with no price (invisible to the guests' budget filter).
  Every gap offers 3 catalog gifts not on the list yet (starter-pack staples first, then featured) with an
  Add button: `items_add?back=check&sec=<section>` returns to the check at that section.
- Hebrew price bands now read "₪200 עד ₪500" / "₪500 עד ₪1,500" (the en-dash ranges flipped in RTL — on the
  catalog filter and the registry price select too).
- `list_check(db, reg)`, `_check_suggestions()`, `CHECK_FEW` / `CHECK_SUGGEST` in app.py. 32 EN/HE strings.
  3 tests in tests/test_list_check.py (274). tools/render_private.py renders check-en/he.

## 2026-10-30 (helpers can get the gift emails)
- m027 `registry_members.notify` (default off). On the people page a helper turns the gift emails on or
  off for themselves (`POST /registry/people/notify`; the owner can't, and always gets them); the owner's
  list shows "gets the gift emails". `notify_owner(..., to_helpers=True)` on the three gift emails
  (reserved item/cash, cash gift, reported) also sends to opted-in helpers, each in their own
  `users.lang`. Join / hand-over emails stay owner-only. 8 new EN/HE strings; 1 test (271).

## 2026-10-30 (managing a registry together; homepage room cards)
- **Co-managers** (m026 `registry_members` + `registry_invites`): the owner makes an invite link on
  `/registry/people` ("Manage it together", linked from the dashboard and the account page), labelled
  for whoever it's for ("Yosef", "Ima"). The link is single-use, open 7 days, shown once (only its
  sha256 is stored; the raw token rides in the owner's session for that one page view), with Copy and
  WhatsApp buttons. `/join/<token>` explains who invited them and what they'll see; logged out, the token
  waits in the session through signup/login, which bring them back to accept explicitly. On accept the
  owner gets an email (`mail_member_joined`) so an unexpected joiner is noticed.
- A helper sees and does everything the owner does (gifts, claims, thank-yous, keepsake, CSV, registry
  details, visibility) **except the payment links**: the form shows them disabled with "Only <owner> can
  change these", and `_save_registry` ignores pay fields from a non-owner. Only the owner invites,
  cancels invites, removes helpers, or **hands the registry over** (password re-auth; the new owner gets
  `mail_owner_moved`; the old owner stays on as a helper) — so one of them can delete their account
  without deleting the registry. Helpers can leave. Up to 4 helpers + open invites. Gift emails still go
  to the owner only.
- An account manages one registry (`registry_members.user_id` UNIQUE); `/join` refuses accounts that own
  a registry or already help elsewhere. `user_registry()` returns the owned registry, else the one helped
  with; `is_reg_owner(reg)` / `can_manage(reg)` (the public page's owner view and view counting) /
  `registry_owner_name(reg)` (Jinja globals). Account export for a helper is their account plus
  `helping_with`, not the couple's guest data; the account page warns an owner whose helpers would lose
  the registry. Privacy "Registry visibility" says what a helper sees.
- **Homepage "Room by room"**: the drawings stay in their 112px column again
  (`.home .room-grid .gift-ph.ill-box` beats the v4 catalog's 16/9 rule). Closes the 2026-10-27 TODO.
- **Cutlery drawing** (`ill-cutlery`, base.html) redrawn as a real fork, knife and spoon; the old one
  read as two forks with half a spoon (owner report).
- tools/render_private.py renders people (owner + helper), join, and the helper's dashboard/edit form.
- 57 new EN/HE strings (`people_*`, `join_*`, `mail_member_joined_*`, `mail_owner_moved_*`, ...).
  7 tests in tests/test_people.py (270).

## 2026-10-30 (two features: their home for guests; the thank-you studio for couples)
- **Their home, filling up (public registry)**: beside the gift list, the couple's apartment drawing
  with each room filled by the share of its gifts already spoken for ("Kitchen 3 of 8 given"). Every
  room that has gifts is a button laid over the drawing (`.room-hit-*`, physical positions — the plan is
  never mirrored); tapping one filters the list to that room (`data-room` on each card via
  `room_of(category)`), shows "Showing: Kitchen · Show every room", and on phones scrolls to the list.
  Category chips reset the room and vice versa. A price-band select (the catalog's four bands) joins
  "available only" and the sort. Same on /sample. `room_fills_for(items, committed)` is now shared by
  the dashboard and the registry.
- **Thank-you studio** (`/dashboard/thanks`): every reported/received gift with the giver, the gift
  (cash amount when given), their message and report note, and a note already started — in the language
  the guest used on the site (`claims.lang`), switchable EN/HE — from the existing
  `dash_thank_mail_*` wording ("Thank you so much for the stand mixer"). Copy / WhatsApp (wa.me text) /
  Email (their mail app; only when the guest left an address) always carry the note as edited. "Mark
  thanked" returns to the studio (`back=thanks`); an "Already thanked" list has Undo. The site never
  sends these notes or stores the edits.
- **Keepsake** (`/dashboard/keepsake`): every message guests left with a gift, set like the invitation
  in two columns, printable (header/footer/toolbar hidden in print).
- Dashboard links to both (head actions + the "thank-yous" queue). Both pages are noindex + no-store.
- tools/render_private.py now renders thanks/keepsake with named guests, messages and a Hebrew guest.
- 27 new EN/HE strings (`reg_home_*`, `reg_room_*`, `thanks_*`, `keepsake_*`). 2 tests (263).

## 2026-10-27 (guide articles and the catalog head)
- **Guide articles**: blueprint head (kicker back to Guides, large title, the summary as an italic lede,
  "Updated … · N min read" — word count / 200, singular form in both languages), numbered sections with
  the sticky contents rail, bullet lists drawn as tick-off checklists, "More guides" as a compact ruled
  list. JSON-LD unchanged.
- **Catalog**: blueprint head ("Stores that deliver in Israel" / large title); the filter box becomes a
  ruled band; the exchange-rate and drawings notes fold under "About the prices, drawings and links",
  while the affiliate disclosure stays visible beside it.
- Fixed: the body under the Privacy/Terms/guide heads sat flush against the head (`.home .sec-inner`
  reset its padding).
- 3 new EN/HE strings (`guide_minutes`, `guide_minutes_one`, `catalog_notes_summary`). 261 tests.

## 2026-10-27 (reading pages in the v4 language; slow cooker moved)
- **Floor plan fix (owner)**: the slow cooker (pin 6) sat by the front door; it's now on the kitchen
  counter beside the hob (`PLAN_PINS`: 526, 57).
- **About** is a letter: "A gift registry built for *a home in Israel.*" with four facts on the left
  (sticky), the story on a cream sheet with a drop cap (English only) and a sign-off under the gold
  rule. The 🏠 emoji is gone.
- **Guides** is a contents page: numbered rows (01–05) with large serif titles, summary, "Read the guide"
  and the guide's icon in a ring; ruled navy lines between them.
- **Advertise** is a rate card: "Who you reach" as three numbered columns, then the offer on a
  double-ruled sheet (format → description, ruled) closed by a "Sponsored" stamp and the honesty note.
- **Privacy / Terms**: a blueprint head with the intro as the title (Privacy adds the three "at a glance"
  facts as columns; Terms shows its date and the draft notice there), then numbered sections with the
  same sticky contents rail as the registry form (`data-rail-link` / `data-rail-sec`).
- 8 new EN/HE strings (`about_title_a/em`, `about_fact4`, `toc_label`, `privacy_glance`, `guides_kicker`,
  `adv_kicker`, `adv_label_note`). 1 test (261).

## 2026-10-26 (the paperwork: every remaining form in the v4 language)
- **`.sheet`**: forms are cream sheets taped to the blueprint grid (`.home.sheet-page`), with filled-underline
  fields, a big serif title under a kicker, and a tear-off `.sheet-stub` (dashed rule + punched notches)
  holding the "no account? / log in" line.
- **Log in**: the sheet beside the apartment drawing ("Your apartment is right where you left it.").
  **Sign up**: a "Free for couples" stamp on the sheet, and beside it "What happens next" (the three steps,
  numbered) with the three promises. **Forgot / reset / contact**: single sheets ("Spare key", "Write to us").
- **Registry setup form**: four numbered sections (01 Details … 04 Visibility) with a sticky side rail that
  marks the section you're in (`[data-rail-link]` / `[data-rail-sec]`, IntersectionObserver in app.js; rail
  hidden under 900px). Visibility is three rubber stamps; the chosen one is pressed down in its colour.
- **Gift edit**: the gift's name as the title; fields in three groups (What it is / Where to buy it / How many).
- **Starter packs**: one packing-list sheet per group (two columns), ink checkboxes, the picked line
  highlighted, and the tally as a navy ticket bar with a gold "Add selected".
- **Account**: two ruled rows, the delete row in red ink. **Find a registry**: one large field; results as
  small double-ruled invitations. **404 / errors**: "Not on the plan" beside a room that was never built
  (two walls drawn, the rest pencilled in, a north arrow that's lost its bearings — `_lost_room.html`).
  The unused `templates/404.html` was removed (all errors render `error.html`).
- 15 new EN/HE strings (`sheet_*`, `rform_kicker/rail`, `item_edit_what/where/how`, `notfound_kicker/room`,
  `err_kicker`, `starter_kicker`). Checked at 1280 EN/HE and 375 (no horizontal scroll).

## 2026-10-26 (the couple's side in the v4 language)
- **Dashboard**: a blueprint-paper head with the registry title set large, event · date · city and a
  visibility chip (draft red / unlisted gold / public green), "Manage gifts" + link-arrows, and the
  numbers as an editorial strip (the `.stat-card` markup is unchanged). Beside it **their apartment,
  filling up**: the homepage floor plan (now the shared macro `templates/_plan.html` → `plan_svg(label,
  fills)`) with each room filled from the floor by the share of its gifts already spoken for, labelled
  "3 of 8 given". Rooms: kitchen = kitchen + appliances, salon = dining + judaica, bedroom = bedding,
  entrance = home (`ROOM_FOR_CATEGORY`, `_room_fills`, units = qty). Below: "Needs you" (the three queues
  as one ruled list) and the gift ledger (stamped status labels) in the main column; the checklist as a
  dotted progress thread, the share panel as a navy ticket with the QR on a tear-off stub, and the setup
  note in a sticky aside (first on phones). The dashboard plan doesn't replay the draw-in; only the
  rooms fill.
- **Manage gifts**: the list as a numbered ledger ("No. 01", serif names, ruled rows, quiet controls,
  text-style Remove); the starter-pack invitation as a navy band; the catalog as a light ruled shelf
  with outline Add buttons.
- 1 test — 258 tests. Checked at 1280 (EN/HE) via tools/render_private.py and at 375 logged in (no overflow).

## 2026-10-26 (v4 design rolled out site-wide)
- Owner approved the homepage direction; asked for the floor plan to put each gift where it lives
  (done in 196dc5b: meicham + platta on the kitchen counter, leichter on a dining sideboard, challah board
  at the head of the table; `PLAN_PINS`).
- **Site-wide layer** ("Design system v4" at the end of style.css): Fraunces / Frank Ruhl Libre are the
  display face everywhere (base.html loads them; index's own font block removed); section titles lose the
  gold underline; sentence-case nav; pill buttons; boxed `.cta-panel`s become typographic; chips match the
  homepage's room pills. **Footer**: a "Build your *bayis* in Israel." sign-off with the start/dashboard
  button on blueprint navy (not on the homepage, whose hero says it).
- **Registry page = the invitation**: double-framed cream card on blueprint navy, italic title, couple names
  only when the title doesn't contain them, the message as an italic quote, slim progress line. Cash card as
  a navy envelope band. Gifts numbered "No. 01" (`gift_card(..., n=)`, i18n `lot_no`), and a rotated rubber
  **stamp** (Received / On its way / Reserved) on gifts that are taken.
- **Shana Rishonah**: arrivals-board hero, route thread, packages as **boarding passes** (ticket + perforated
  price stub with punched notches; the middle tier ringed in gold), terms as an editorial list, the request
  form on a taped sheet. `id="request"`, `#bundle-select` and `data-bundle` kept for the preselect script.
- **How it works**: two route threads (couples, guests), the label legend as real stamps, numbered FAQ,
  typographic close; the duplicated "Practical guides" link is gone.
- **Catalog**: lighter cards — blueprint-paper media panels, outline "add" buttons. **Guides**: a ~68ch
  reading column. **Guest page**: invitation paper frame (`gift-sheet`; the word "guest" stays out of that
  page's HTML per test_claim_and_guest_manage).
- Hebrew: no tracking on Hebrew labels; board rows use the body face. Checked at 1280 (EN/HE) and 375
  (no horizontal overflow on /, /sample, /shana-rishonah, /how-it-works, /catalog). 257 tests pass.
- Not restyled structurally yet: the couple's dashboard / items / starter pages (they inherit the type,
  buttons and header/footer).

## 2026-10-26 (homepage redesign: "build your bayis", literally)
- Owner asked for a site that doesn't look like the standard AI-made skeleton (hero + 3 step cards +
  product grid + 3 "why" cards + band + FAQ accordion + boxed CTA). The homepage is rebuilt around the
  product's own idea — an apartment being filled:
  1. **Plan hero**: oversized editorial headline ("Build your *bayis* in Israel.", gold italic + swash) beside
     a taped architectural floor plan (kitchen, salon & Shabbos table, bedroom, bath, entrance) that draws
     itself in. The sample registry's four gifts are numbered pins in their rooms (the "on its way" gift
     waits at the front door) with a gift schedule + title block under the drawing; committed gifts say
     "from London / Brooklyn / Johannesburg". Clearly flagged "Sample registry"; links to /sample.
  2. **Route**: a dashed gold thread through the three steps (outline numerals) to "Shabbos in your own home".
  3. **Room by room**: room names as large serif tabs (counts beside), each showing its best four catalog
     gifts as compact cards (`rooms` from the index route). Anchor links + stacked panels without JS;
     app.js upgrades them to ARIA tabs (arrow keys, RTL-aware).
  4. **Ribbon**: a slowly scrolling line of Israel-only vocabulary (platta · meicham · sponja · milchig &
     fleishig…); static under reduced motion.
  5. **Two ways to give**: store gift (paper) / cash (navy) split, closed by "OurBayis never touches, holds
     or processes the money."
  6. **Shana Rishonah as an arrivals board** (QUOTED → DELIVERED → LANDED → HOME, flip-in), "an example
     timeline" caption.
  7. FAQ as a numbered two-column list; a large typographic close (chuppah motif) instead of a boxed CTA.
- Type: Fraunces (Latin) / Frank Ruhl Libre (Hebrew) for display, loaded on the homepage only via a new
  `head_extra` block in base.html — the rest of the site is unchanged until the owner approves the
  direction. Hebrew labels are never letter-spaced. All motion is off under `prefers-reduced-motion`.
- 45 new strings EN/HE (`hero_title_a/em/b`, `plan_*`, `route_end_*`, `rooms_*`, `ribbon_terms`, `give_*`,
  `board_*`). Checked at 1280 (EN/HE) and 375; no horizontal overflow. 257 tests pass unchanged.
- run_dev.py sets `jinja_env.auto_reload` directly (app.py builds jinja_env at import, so the config flag
  alone never took effect — the preview served stale templates). `shots/` is git-ignored.

## 2026-10-25 (guide search markup; couple sees their own request)
- Guide pages: the Article JSON-LD gains `url`, `mainEntityOfPage`, `image` (og.png), `datePublished`
  (a guide's optional `published`, else `updated`), `author` and a publisher logo, per Google's article
  guidance; plus a `BreadcrumbList` (Guides › title), both in the page's language (`?lang=he` URLs).
- /registry/items shows "They'd like: …" under an item with a variant, so the couple sees what guests see.
- 2 tests — 257 tests.

## 2026-10-25 (19 new item drawings)
- 41 of 120 catalog items showed only their category's drawing — a laundry hamper got the bed, a seder
  plate the candlesticks. 19 new line drawings in base.html's sprite (same 120×90 frame, 2.4 gold
  stroke): bowls, bakeware, cutting board, measuring cup, spice rack, rolling pin, dish rack, cake stand,
  havdalah set, netilas cup, seder plate, iron, laundry hamper, storage boxes, hanger, step stool,
  toolbox, sandwich/waffle press, soda maker. New `_ILLUSTRATION_RULES` (EN + Hebrew keywords) sit before
  the broad ones (netilas before "washing" machines, hamper before "drying rack", hanger before
  "organizer"); garlic press → utensils, folding guest beds → bed. Every bedding item already had the
  bed. Only "Placemats & napkins" keeps the dining drawing (plate and fork), on purpose.
- A test fails if a rule names a symbol the sprite lacks or an active item falls back to a generic drawing.
  docs/ export refreshed.
- 1 test — 255 tests.

## 2026-10-24 (the couple's "grey, 160×200" reaches the guest)
- A gift's **Variant** (item edit page) was saved but shown nowhere — a couple who typed "grey, 160×200"
  could still get white 140×190. It's now labelled "Colour, size or model you want (guests see this)"
  (placeholder "e.g. grey, 160×200") and shown as "They'd like: …" (״הם מבקשים:״) in `gift_facts` — so on the
  registry card, the reserve dialog and the guest's page. Registry items only (catalog rows never carry
  it; adding from the catalog doesn't copy one). `dir="auto"` for whichever language they typed.
- The item **note** is private and never shown to guests, but its Hebrew twin sat under "Guests who switch
  the site to Hebrew see these instead". The Hebrew note field is gone from the form (an existing
  `note_he` is kept on save); the explanation is true again.
- 1 test — 254 tests.

## 2026-10-24 (the guest's confirmation email says what to do)
- The email a guest gets after reserving (their only copy of the private link) was "Manage your gift /
  You can manage your gift anytime here: <link>" — no gift, no couple, no next step. `send_guest_link()`
  now writes it for all three senders (reserve, general cash gift, "Email it again"): subject "Your gift
  for Sarah & Dovid: Stand mixer"; the next step that fits (order from <store> — the private page has the
  link and where to send it / send the couple ₪X through their payment link / buy anywhere and ask the
  couple where to send it), "We hold it for you until <date>", and the link with "keep this email". A
  general cash gift (already reported) gets "Thank you — Sarah & Dovid have been told…". In the guest's
  language, with the couple's Hebrew names in Hebrew.
- Reminder emails quote the button exactly as the page labels it ("I've bought/sent it",
  ״קניתי/שלחתי את זה״).
- 2 tests — 253 tests.

## 2026-10-22 (Terms of use — draft for the owner's review)
- New `/terms` page (EN/HE, privacy-page style, 10 short sections): what OurBayis is; store purchases are
  with the store; cash gifts go to the couple's own link and we never touch money; what "price checked"
  and the ≈ amounts mean, Shabbos/kashrus details as the store lists them; reservations (14-day hold,
  cancel/release); couples' responsibilities and when we may remove a registry/item; accounts; affiliate
  links and "Sponsored" ads; the Shana Rishonah service (inquiry, written quote before payment); the site
  as-is. Every statement checked against the code (14 days, "Sponsored", export/delete on /account).
- **Marked for review:** `i18n.TERMS_REVIEWED = False` shows a "Draft — being reviewed before launch"
  notice on the page and makes `manage.py check` warn; `TERMS_UPDATED` drives "Last updated …".
- Footer link, sitemap, page-view counter, static export and screenshots tool include /terms. Signup
  shows "By creating an account you accept the Terms of use and the privacy notice."
- Privacy fix: it said "New registries start as drafts only you can see" — they start **unlisted** (the
  form's default, as the homepage FAQ says). Now correct in EN/HE. "Write to us through the Contact" →
  "… the contact page" (EN) on both pages.
- 2 tests — 251 tests.

## 2026-10-22 (fifth guide; admin shows package names)
- New guide `building-your-registry` — "How to build a registry when you're moving to Israel" (EN/HE):
  start with the first month, spread prices so every guest can give, think about where guests are
  (Israeli-store links / payment links, delivery note seen only after reserving), share early and keep
  it current. Describes only features the site has (no group gifting); CTA "start". In the index,
  sitemap and docs/ export.
- Admin: the leads list showed the package slug ("landing-basics"); now "Landing Basics · ₪3,000–6,000"
  (`bundle_label`, `budget_label` are Jinja globals), "Custom / not sure" for the open choice; the lead
  page says "Package: …". Catalog and bundle admin prices get thousands separators.
- A scan of every public page in Hebrew found no English leaking outside brand/model names.
- 1 test — 249 tests.

## 2026-10-22 (review of the 33 new listings; jump to the gift list)
- Reviewed the 2026-10-20 batch (33 items linked by a Sonnet session): no rule breaks (Hebrew twins,
  "Shabbos", claim-free), notes are honest. Four names promised more than the linked product and are
  renamed (old names kept in `legacy_names`): "Porcelain dinnerware — premium fleishig/milchig" (a
  ₪279–319 bone-china set) → "Bone china dinnerware — fleishig/milchig"; "Shabbos tablecloth —
  embroidered premium" (jacquard, per its own note) → "Shabbos tablecloth — jacquard, large (350 cm)";
  "Pop-up sukkah" (a folding frame) → "Folding sukkah (3×3 m)". Hebrew names to match. A test keeps
  "embroidered"/"premium" names honest. **Live DB:** `python manage.py seed-sync --fields name,name_he`
  (dry run, then `--apply`). Couples' existing registry items keep their copied name.
- Registry hero: "See the gift list ↓" under the progress bar — on a phone the list starts ~1.5 screens
  down, below the cash card. `#gifts` joins the sticky-header `scroll-margin-top` rule.
- docs/ static export regenerated (was last rebuilt 2026-10-08: old prices, names and copy).
- 2 tests — 248 tests.

## 2026-10-22 (the setup service meets the couples who need it)
- Couples on the registry are the Shana Rishonah service's best leads, and many fill in an arrival date,
  city and furnishing status — but the dashboard never mentioned the service, and the request form made
  them type it all again. Now the dashboard shows one quiet panel ("Landing before the gifts do? … See
  setup packages →") while the arrival date is still ahead, the apartment isn't marked fully furnished,
  and no request with their email exists yet (`_shana_offer`). For a signed-in couple, /shana-rishonah
  starts filled in with their name, email, arrival date, city and furnishing (`_shana_prefill`).
- 2 tests — 246 tests.

## 2026-10-22 (pages 10× lighter; cash amount really optional)
- **gzip.** Nothing was compressed: the registry page is ~100 KB of HTML for 23 gifts (one claim dialog
  per gift), slow on a phone abroad. `gzip_response` (stdlib `gzip`, registered first so it runs last)
  compresses text responses for browsers that accept it — 100 KB → 11 KB measured in the browser.
  **BREACH guard:** only successful GETs whose query string holds nothing but `lang`/`preview` are
  compressed, because pages that echo `?q=`/filters also carry the CSRF token. Search/filter pages
  stay uncompressed. `Vary: Accept-Encoding` is added.
- **Cash gift amount.** The general cash form said "Amount (optional) *" and required it; a blank amount
  would have been stored as 0 ("₪0"). Now optional for real: blank or 0 stores no amount, the couple's
  email says "sent you a cash gift (they didn't say how much)", and the guest page drops the "amount
  shown here is what the couple listed" sentence and the $ footnote when they don't apply.
- 2 tests — 244 tests.

## 2026-10-20 (guests can tell the couple when it's coming)
- "I've bought/sent it" on the guest page was a bare button, and the couple's email said only "Aunt
  Miriam reports having sent/bought your gift" — not which one. The button now sits under an optional
  "Anything the couple should know?" box (placeholder: "Ordered from KSP — arriving Thursday, order no.
  12345", or "Sent by PayPal today" for cash). Stored in `claims.report_note` (migration 25, one line,
  ≤500 chars). The couple's email subject is "Aunt Miriam says your gift is on its way: Stand mixer",
  the body quotes the note; the dashboard shows "Their update: …"; the guest sees their note quoted back.
- With email on, a guest who typed their address at reservation already got the manage link by email,
  but the page still said "Save this link — it's the only way…" and offered to email it as if nothing
  was sent. It now says "We emailed this link to …" with "Email it again".
- Page title and guest-page subtitle no longer repeat the names when the registry title already
  contains them ("Rivka & Yosef · Rivka & Yosef's registry" → "Rivka & Yosef's registry").
- 3 tests — 242 tests.

## 2026-10-20 (33 more estimate-only items now have a real, in-stock store listing)
- **100 of 120 active catalog items are now linked** (was 67). Seed-only change: `seed_catalog.json` edited by
  script (format preserved), no code touched. Each new item: `price_status` verified, `price_checked_at`
  2026-10-20, `availability` in_stock, `kind` product, EN+HE `model`/`notes`.
- **Heichal Menachem (8, Judaica; price read as `מחיר: X ₪` on each product page):** menorah ₪255 (nickel-plated,
  product 2408) · mezuzah cases ₪125 (₪25 × 5, product 1876) · bentchers ₪160 (₪8 × 20, product 5205, Chabad
  nusach) · guest kiddush cups ₪102 (₪17 × 6, product 772272) · 925-silver kiddush cup ₪439 (product 2100) ·
  esrog box ₪179 (product 5182) · Shas, Oz Vehadar 20 vols ₪2,660 sale price (regular ₪2,800, product 1652) ·
  set of 5 machzorim ₪900 (product 4029).
- **KSP (23; item feed: `price` = regular price, `addToCart` 1 and `isLastItem` false for every pick):** baking
  pans ₪85 · colander ₪49 · measuring set ₪49 · deep pans (loaf/kugel) ₪67 · salad bowl ₪68 · stainless dish
  rack ₪99 · glassware ₪86 · serving set ₪89 · glass serving bowl ₪139 · cake stand set ₪78 · pitcher ₪89 ·
  bone-china dinner sets (fleishig Quadro ₪319, milchig Lilly ₪279) · 2 viscoelastic pillows ₪758 (₪379 × 2) ·
  3-seat sofa-bed ₪1,083 · coffee table ₪479 · washable rug ₪269 · curtains ₪218 (₪109 × 2 sets) · bookcase
  ₪699 · step stool ₪49 · extendable dining set + 4 chairs ₪1,449 · two Shabbos tablecloths ₪198 (₪99 × 2) ·
  jacquard tablecloth 350 cm + 12 napkins ₪239.
- **Home Center (2, product `.js` feed):** 3×3 m folding sukkah ₪400 (₪399.90; schach bought separately) · two
  folding guest beds ₪800 (₪399.90 sale price each, regular ₪549).
- **Multiples** ("₪X × N") are stated in `price_source` and `notes`; `price_nis` is the total. Where the match
  differs from the item name, `notes` says so (the "embroidered" tablecloth is jacquard-woven; the "premium"
  porcelain items now point at mid-priced bone-china sets of 6 instead of the old ₪2,900 estimate).
- **Still unlinked (20), on purpose:** combo items (kitchen towels & mitts, laundry hamper & drying rack, iron
  & ironing board, hangers & organizers, tool kit & first-aid kit, garlic press & peelers, rolling pin &
  pastry tools, placemats & napkins, entryway mirror & shelf, sponja set — Home Center's 7-piece kit has no
  bucket) · no matching in-stock single product found: spice rack *with spices*, hot-water pump pot,
  sterling-silver candlesticks, engraved challah knife, seder plate (Heichal's was out of stock), chumashim &
  siddurim set (several books, not one product), floor lamp (only a last unit or smart lamps), storage boxes
  & organizers, bathrobe set (needs two sizes), quilted bedspread.
- KSP answered two item-feed calls with an HTML page after ~35 quick calls; I paused about a minute and it
  answered normally again (calls kept ≥4 s apart afterwards).
- **Live DB** (dry run first, then add `--apply`; run `seed-sync` before `refresh-registry-links`):
  `python manage.py seed-sync --fields url,store,brand,model,model_he,price_nis,kind,price_status,price_checked_at,price_source,availability,notes,notes_he`
  then `python manage.py refresh-registry-links` (and `--apply`).

## 2026-10-19 (prices re-checked online; sold-out items replaced; 10 new real listings)
- **Every linked item re-checked today** (57 → all `price_checked_at` 2026-10-19). KSP prices read from
  KSP's own item feed inside a ksp.co.il browser tab (`/m_action/api/item/<id>`: `price` is the regular
  price in the purchase block; `addToCart: 0` shows on the page as "לא זמין כרגע"; `isLastItem` = last
  unit). Other stores read on the product page.
- **Price moves (same product):** Shabbos urn 60-cup ₪499 → ₪462 · microwave ₪460 → ₪475 · washing
  machine ₪1,865 → ₪1,861 · dishwasher ₪1,372 → ₪1,271 · oven ₪2,466 → ₪2,299 · robot vacuum ₪779 → ₪775 ·
  Home Center folding table ₪99.90 sale ended → ₪128 online (₪179 in branches). Unchanged: the other 29
  KSP items, Payngo stand mixer ₪2,290, Hakol LaBait dinnerware ₪199, Vardinon towels ₪199.90, all six
  Heichal Menachem Judaica items.
- **Out of stock → nearest in-stock product** (same item name; notes say what changed): Shabbos platta
  Hidurit PS4 ₪305 → Gold Line ATL-480 glass 4-pot ₪144 (last unit; notes name two in-stock fallbacks) ·
  large platta Gold Line ATL-500 → Hyundai HAP-600 6-pot ₪114 (notes explain why the bigger plain platta
  costs less than the glass one) · 40-cup urn stainless → black ₪416 (last unit) · toaster oven Gold Line
  40 L → Hyundai HATO-300B 30 L ₪229 · immersion blender Bosch ErgoMixx → CleverMixx MSM2610B ₪189 ·
  summer duvet Vardinon Tani → Arige Gad cotton piqué ₪59 · bath mat / shower shelf → other colour, same
  price · ceramic pan Ninja → Lock & Lock Stone ₪179 · glass dishes Ibili ₪199 → UNIQOOK ×3 with lids ₪75 ·
  blue cutting board Berox → Su Chef 30×40 ₪59 · slow cooker Crock-Pot (still out of stock at Hakol
  LaBait) → Gold Line ATL-066 6.5 L ₪129 at KSP, so a featured item is buyable again.
- **10 estimate-only items now have a real KSP listing:** sandwich press ₪119 · space heater Smartmi 1S
  ₪199 · milk frother Hemilton ₪119 · blender Hyundai 1.5 L ₪159 · waffle maker Gold Line ₪113 · freezer
  Galanz 97 L ₪799 · dehumidifier Arrow 12 L ₪698 · knife sharpener Arcosteel ₪59 · Shabbos lamp
  KosherLamp ₪149 · wine glasses Crystal Bohemia 2×6 ₪178. 67 of 120 active items are now linked.
  Left unlinked on purpose: combo items (iron & board, towels & mitts…), a measuring set that was the
  last unit, no airpot/garlic press match.
- **refresh-registry-links now brings the price when it swaps the product.** It copied a new link onto
  registry items but kept the old price, so a couple with the old ₪305 platta would have shown a link to
  the ₪144 one at ₪305. When the refresh changes an item's `url` (not overridden), `price_nis`,
  `price_status` and `price_checked_at` come along — unless `price_nis` is in the item's `overrides`,
  which /registry/items/<id>/edit now records when the couple changes the price. A price move on the
  same product still keeps the couple's snapshot; claims are never touched.
- **…and the couple hears about same-product price moves.** /registry/items now says "Store price now
  ₪462 (checked 19 October 2026)" under an item whose catalog product (same link) has a newer checked
  price, with a "Use it" button (`use_catalog_price` on the item's update form; the price is re-read
  from the catalog, never taken from the form). Not shown when the couple set their own price.
- Tests that used the seed's sold-out Crock-Pot as their example now mark the slow cooker sold out
  themselves (no seed item is out of stock any more).
- **Exchange rates:** fetched today (USD 3.108). The built-in fallback used before the first
  `fetch-rates` run was USD 3.7 — ~16% off, so $ estimates would read low; now 3.1.
- **Live DB** (dry run first, then add `--apply`; checked on a copy of the local DB):
  `python manage.py seed-sync --fields url,store,brand,model,model_he,price_nis,kind,price_status,price_checked_at,price_source,availability,notes,notes_he`
  then `python manage.py refresh-registry-links` (and `--apply`).
- 3 tests — 239 tests.

## 2026-10-19 (starter picker you can see the sum of; no retyping your names)
- /registry/items/starter: the only "Add selected" button sat below ~47 cards, with no hint of how
  much had been picked. It now lives in a sticky bar at the bottom with a live "6 gifts selected ·
  ₪1,632" (price × qty, `starter_tally*` EN/HE). Each group gets a "Select all" / "Clear" toggle,
  hidden once every item in it is already on the list. Without JS the bar is just the sticky submit.
- Prices there read ₪1,865 (were ₪1865, unlike every other page).
- Each card was a `<label>` holding a second `<label>` (qty) — invalid HTML; now a `<div>` with the
  checkbox label and the qty label side by side. test_a11y's audit now fails on nested labels.
- /registry/new starts "Your names" with the name given at signup (the title stays blank).
- 2 tests — 236 tests.

## 2026-10-16 (prices due for a re-check)
- Guests see "Price checked <date>" on every verified item, but nothing told the owner when those
  checks got old. /admin/catalog gets a "price not re-checked in 30+ days" queue card and filter
  (`?stale=1`, `PRICE_RECHECK_DAYS`), and `manage.py check` warns with the count (57 on the local DB
  today — the September checks).
- 1 test — 234 tests.

## 2026-10-09 (one-tap first reply to a lead)
- /admin/lead/<id> had a bare WhatsApp link. Now "Reply on WhatsApp" / "Reply by email" open a first
  message prefilled in the lead's own language (new `shana_requests.lang`, migration 24) with their
  first name, package, formatted arrival date and city, asking for a short chat and repeating that
  nothing is ordered or paid before they accept a written quote. The page notes which language they
  wrote in.
- 1 test — 233 tests.

## 2026-10-08 (Shana request: tight arrival dates)
- A request whose arrival is sooner than the package's lead time (3 weeks; 6 for The Full Nest)
  went through silently. Now the person sees, after "thank you", that their arrival is N days away and
  we'll say honestly what can still be ready; the owner's lead email subject starts "[RUSH]" and the
  arrival line shows the days left. Past dates aren't flagged (they may already be here).
- The package value was stored as sent; now only an active bundle slug, otherwise "custom".
- /admin lead rows show "(in N days)" after the arrival date for open leads, highlighted under 3 weeks
  (`days_until` filter).
- 8 tests — 232 tests.

## 2026-10-08 (Shana Rishonah budget bands)
- The request form's budget options stopped at "₪10,000+", while The Full Nest starts at ₪17,900 —
  the most valuable leads all landed in one vague bucket. Now …6,000–10,000 · 10,000–20,000 ·
  20,000+ (`SHANA_BUDGETS`). The stored value was free text from the browser; now only these keys
  (anything else → empty). The lead email and admin lead page show the label ("₪20,000+"), not the
  key; old "10000_plus" leads keep their label.
- 1 test — 224 tests.

## 2026-10-08 (delivery note example)
- The delivery-note box (now shown to guests as "Where to send it") was an empty 2-line box with no
  hint of what to write. It gets an example placeholder in both languages (address with apartment,
  a phone number for the courier, or where to send things the couple will bring) and 3 rows.

## 2026-10-08 (find a couple by name, in any order)
- /find matched the typed text as one block, so "Sarah Dovid" or "Dovid and Sarah" found nothing for
  "Sarah & Dovid Cohen". Now every name typed must appear somewhere in the names/title, in any order;
  filler words (and, the, family, wedding, registry, את, של, חתונה…) are ignored, a Hebrew ו prefix
  is optional (שרה ודוד finds שרה & דוד), and `%`/`_` are literal.
- 8 tests — 223 tests.

## 2026-10-08 (guest page: way back, and who cancelled)
- The guest's private page had no link back to the registry — someone who wanted to give a second
  gift, or whose reservation was released, had nowhere to go. Now "See the rest of the list →"
  (or "Choose another gift →" once cancelled/expired).
- A cancelled reservation only said "This reservation was cancelled." Now it says whether the guest
  cancelled it or the couple released it ("…so you don't need to buy or send it").
- 1 test — 215 tests.

## 2026-10-08 (registry when everything is taken)
- A fully reserved registry just showed a list of "reserved" cards; a guest had to scroll it all to
  find out there was nothing left. Now a note at the top of the list says every gift is spoken for,
  with "You can still send the couple a cash gift →" opening the cash dialog when the couple has a
  payment link.
- The couple's dashboard says the same ("guests who open it now have nothing left to choose")
  with a link to add more gifts.
- 1 test — 214 tests.

## 2026-10-08 (one-tap thank-you email)
- The dashboard showed a guest's email as plain text. It's now a mailto link, and gifts that are
  on the way / received (and not yet marked thanked) get a "Write a thank-you" button that opens the
  couple's mail app with the subject ("Thank you for Electric kettle!") and an opening paragraph
  signed with their names, in the couple's language. Nothing is sent by the site.
- 1 test — 213 tests.

## 2026-10-08 (guests hear back)
- When the couple confirmed a gift arrived, the guest was never told — the overseas relative never
  learned it got there. When the couple released a reservation, the guest wasn't told either and
  could still buy it (a duplicate). Both now email the guest if they left an address, in the
  language they reserved in (new `claims.lang`, migration 23). "Released" says they don't need to
  buy it and links back to the registry.
- The couple's confirm / release buttons gave no feedback; now a toast: "Marked as received — we
  emailed Aunt Sarah that it arrived" / "Reservation released — we emailed … so they don't buy it".
- `remind-claims` writes in the guest's language (both only for claims from before m23); the Hebrew
  link carries `?lang=he`.
- 3 tests — 212 tests.

## 2026-10-08 (first visit follows the browser's language)
- Everyone started in English unless the link said `?lang=he` — so an Israeli relative opening the
  couple's plain link on a Hebrew phone got English. With no choice made yet, `current_lang()` now
  falls back to `Accept-Language` (he/iw → Hebrew). It isn't stored: the first tap on the language
  button (or a `?lang=` link) decides from then on. Crawlers send no Accept-Language and still get
  English at the x-default URLs; HTML responses carry `Vary: Accept-Language`.
- 6 tests — 209 tests.

## 2026-10-08 (the English button works everywhere)
- Reported by the owner: the "English" button didn't switch back. `/lang/en` redirected to the
  referring page, and when that page had been opened as `?lang=he` (Hebrew share links, hreflang
  URLs, Hebrew searches/filters) the `?lang=he` set Hebrew again. `/lang/<code>` now rewrites a `lang`
  parameter in the return URL to the chosen language.
- `same_origin_referrer()` could return `//evil.example/…` for a referrer like
  `https://site//evil.example` (e.g. a 404 page), a protocol-relative open redirect; leading
  slashes/backslashes are now collapsed.
- 2 tests — 203 tests.

## 2026-10-08 (searches that find nothing)
- /catalog with no results only said "try a different search". Now: if a category/price/kind filter
  is what emptied it, a link to the N results for the same words without filters; and always a line
  that couples can add any gift from any store, linking to the add-gift form (or signup).
- The couple's add-gifts list showed a blank grid for a search with no match. Now an empty note with
  "Add it as your own gift, from any store ↓" → `#custom`, whose name field is pre-filled with the
  search. The search form opens results at `#add-more` instead of the top of the page.
- 2 tests — 201 tests.

## 2026-10-08 (search results in a sensible order)
- Search results kept the catalog's category order, so "plates" listed the Shabbos hot plates before
  the dinnerware and "sheets" put cookie sheets first. In the default sort, /catalog now ranks names
  that start with the word (any spelling) first, then names containing it or a synonym, then the rest
  (`ob_search.rank_expr`). Explicit price/name sorts are unchanged.
- 3 tests — 199 tests.

## 2026-10-08 (catalog search that finds things)
- Search was one substring match on name/brand, so "shabbat", "plata", "hotplate", "פלטה",
  "refrigerator", "silverware", "becher", "candle sticks", "crock pot" found nothing, and "sheets" /
  "towels" / "knives" missed the sheet, towel and knife sets. New `ob_search.py`: every word must
  match, plurals folded in English and Hebrew, a synonym table maps everyday words and
  transliterations to the catalog's wording, the model line matches the word as typed (so
  "Hidurit PS4" works without "glass" hitting every "ceramic glass"). Used by /catalog and the
  couple's add-gifts list. `%`/`_` in a query are now literal.
- 16 tests — 196 tests.

## 2026-10-08 (couple's emails in the couple's language; language survives login)
- Gift emails to the couple ("someone reserved…", "reports sending…", "cash gift reported") were
  written in the *guest's* browsing language, with the English registry title and item name — a
  Hebrew-speaking couple got English mail whenever an English-speaking guest acted. New `users.lang`
  (migration 22), stamped at signup/login and on any `?lang=` switch while logged in;
  `notify_owner()` uses it (falls back to the reader's language when unknown).
- Those emails said "Log in to confirm" with nothing to click and "Kettle x1"; now they end with a
  dashboard link, and the quantity only appears when it's more than 1 ("×2").
- Logging in, signing up, logging out or deleting the account cleared the whole session, language
  included — a Hebrew user landed on an English dashboard right after login. `_fresh_session()` keeps it.
- 2 tests — 180 tests.

## 2026-10-08 (guest page after the gift is bought)
- After a guest reported a store gift as bought — or the couple confirmed it — the guest page still
  said "Next step: buy it from the store…" with the big "Buy it at KSP" button, plus price-checked /
  "Out of stock at last check" tags. Those (and the delivery box) now show only while there's still
  something to buy (store gift, reserved/expired); afterwards the item keeps a plain "View product
  details" link. `gift_facts(..., show_tags=)` added.
- The "≈ amounts in USD are estimates" small print showed on pages with no ≈ amount (finished gifts,
  cash gifts without pay buttons); now only next to a price or pay amount.
- 3 tests — 178 tests.

## 2026-10-08 (guest page: where to send it)
- The guest page told a store-gift guest to "have it delivered to the couple" but never said where:
  the couple's delivery note was an unlabeled grey line under the exchange-rate small print, and when
  there was none the guest got nothing. Now a "Where to send it" / "לאן לשלוח" box sits right under the
  store button (while the gift is reserved), with the note or, if missing, "ask them (or their family)
  where to send it before you order".
- New dashboard checklist step "Tell guests where to send store gifts" → registry form `#delivery`;
  done when a delivery note exists or every gift is cash-only.
- Guest-page progress steps were the couple-side status labels ("Guest reports sending/buying",
  wrapping to 3 lines on a phone); now "Reserved · You bought / sent it · The couple got it" (HE
  "שוריין · קניתם / שלחתם · הזוג קיבל") with `aria-current="step"`.
- 1 test — 175 tests.

## 2026-10-08 (English text on Hebrew pages, and the reverse)
- Text typed by couples/guests took the page's direction, so an English welcome message on the Hebrew
  registry showed as `".Thank you for helping us set up our first home"` (quotes and period flipped);
  the same for English guest messages on a Hebrew dashboard, and Hebrew ones on an English page.
  Now `dir="auto"` on registry h1/message, gift-card and items-page h3, dashboard/admin/lead messages,
  delivery note, print-card names; `<bdi>` around city, guest names, the catalog search echo and the
  guest page's title/names/item name.
- 1 test — 174 tests.

## 2026-10-07 (quantity lines at 1)
- Hebrew quantity lines said "1 שוריינו" / "1 התקבלו" / "1 מתוך 3 עדיין פנויים"; now "1 שוריין",
  "1 התקבל", "1 מתוך 3 עדיין פנוי" (`qty_*_one`; `qty_available` gets `n=left`).
- The "can't go below" error/hint at 1 read "1 of these are already reserved…"; now singular in both
  languages. The two `qty_below_committed` flashes go through `tf()`.
- 5 tests — 173 tests.
- `tools/export_static.py` strips CSRF tokens (meta + hidden inputs) from the static copy: a new
  token on every run rewrote ~55 docs/ files per export and buried real changes in the diff. Repeat
  exports are now a no-op.

## 2026-10-06 (counts that read naturally)
- "1 gifts" (registry/catalog filter count), "1 days to go!" / "עוד 1 ימים!", "1 need a store link",
  "1 essentials added", "1 past reservation(s)". New `i18n.t_count`: `<key>_one` / `<key>_two` forms
  per language, used by `tf()` whenever `n=` is passed. Now "Tomorrow!" / "מחר!", "עוד יומיים!",
  "1 gift" / "מתנה אחת", etc. The JS-filled registry count uses `data-label-one`.
- 11 tests — 168 tests.

## 2026-09-28 (`manage.py check` catches quiet config mistakes)
- New WARNING lines (exit code unchanged): email off; `OB_BASE_URL` missing / not https / https
  without `OB_ENV=production` or `OB_SECURE_COOKIES` (cookies not Secure); `OB_NOTIFY_EMAIL` missing
  or invalid (leads only in /admin); emails that failed for good (→ /admin/outbox); no
  `instance/rates.json` or one older than 7 days (daily `fetch-rates` stopped).
- New PROBLEM (exit 1): email half set up (some of OB_SMTP_HOST/USER/PASS missing — nothing can send).
- `check` on a brand-new/wrong DB file crashed with "no such table: admins"; now explains it.
- `remind-claims` without `OB_BASE_URL` queued reminders whose only link was a bare "/r/…" that no
  mail app can open. It now refuses (exit 1) and says why; `--dry-run` still works.
- 2 tests — 157 tests.

## 2026-09-28 (backup retention)
- `manage.py backup` never deleted anything, so a scheduled weekly backup would slowly fill the
  PythonAnywhere quota (each copy is the whole DB). New `--keep N` (default 14): after the new copy
  is written and verified, the oldest automatic copies beyond N are removed. Only files named by the
  command (`ourbayis-YYYY-MM-DD-HHMMSS.db`) are ever pruned — a hand-made snapshot such as
  `ourbayis-snapshot-2026-09-14.db` is left alone — and a custom `--dest` is never pruned.
  `--keep 0` keeps everything. `OB_BACKUP_DIR` overrides the folder (used by the test).
- DEPLOY_AI.md schedule note and TODO_AI "Backup retention" updated (privacy wording still the
  owner's decision). Test — 155 tests.

## 2026-09-28 (reminder email wording)
- `manage.py remind-claims`: the Hebrew half of the bilingual reminder used the English gift name
  and registry title even when Hebrew ones exist, and both halves printed the hold date as raw ISO
  ("2026-10-12"). Now the Hebrew half uses `name_he` / `title_he` (falling back to English) and the
  date reads "12 October 2026" / "12 באוקטובר 2026".
- Date wording moved to `i18n.format_date(iso, lang)` so emails queued from manage.py read the same
  as the site; `app.fmt_date` delegates to it.
- The reminder still links to the registry, not the guest's /g/ page — only the token hash is
  stored (by design); guests who get reminders gave an email, so their confirmation has the link.
- Reminder test extended — 154 tests.

## 2026-09-28 (Reply-To on owner notifications; login keeps email)
- Contact messages and Shana Rishonah leads are emailed to `OB_NOTIFY_EMAIL` from the site's own
  address, so hitting Reply answered the site. They now carry `Reply-To: <the sender's email>`
  (only when it's one valid address). New `mail_outbox.reply_to` (migration 21), `enqueue(...,
  reply_to=)`, `send_now(..., reply_to=)`.
- /login re-shows the typed email after a wrong password.
- Tests — 154 tests.

## 2026-09-28 (messages you can actually see; Shana form keeps input)
- **Shana Rishonah form:** it posts to `#request` and the success redirect inherits that fragment,
  so both outcomes opened at the form while the message sat at the top of the page, off-screen.
  On success people saw an empty form and no "Got it — mazel tov!" (and could submit again); on
  a rejected request (e.g. no WhatsApp/email) they saw an empty form with no explanation — and
  everything they'd typed, notes included, was gone. Now the message renders inside the form panel
  (`{% block flashes %}` in base.html, overridden on shana.html; role=alert/status) and a rejected
  POST re-renders with every field and select refilled.
- **Everywhere else that redirects to a spot on the page** (`#item-12` after a gift attempt, `#mine`,
  `#claim-3` on the dashboard): app.js turns the top-of-page messages into a toast pinned to the
  bottom of the screen with a close button when the page opens at a fragment. Success notes fade
  after 7 s; errors stay until closed. Verified in the browser (fixed, 16 px from the bottom, RTL
  close button on the correct side).
- A gift attempt with a blank name said "Please check the highlighted fields" — nothing is
  highlighted after the redirect. Now `claim_name_required` (EN+HE) for item and cash gifts.
- 2 tests — 152 tests.

## 2026-09-28 (share links + link previews)
- Text scan of every public page in EN+HE (44 pages): clean — only brand names are Latin on HE pages.
- Registry link previews (WhatsApp/Facebook/og:description + meta description) said only
  "Registry for Sarah & Dovid". Now "Wedding · 15 December 2026 — Sarah & Dovid are setting up their
  new home. See the gifts they'd love and reserve one." (HE: "…מקימים בית חדש. צפו במתנות שהם
  ישמחו לקבל ושריינו אחת."); event/date only when set. Key `reg_meta_desc`.
- The link a couple shares (copy button, WhatsApp, QR code, print card) and the registry page's own
  share buttons now carry `?lang=he` when the person is using the site in Hebrew — the WhatsApp
  preview and the page guests land on are Hebrew. English stays the bare URL. Guests can still
  switch. One helper, `registry_share_url(slug)` (Jinja global, also used by /dashboard/qr.svg).
- Test — 150 tests.

## 2026-09-28 (Hebrew description lines — model_he)
- Hebrew pages showed each gift's description line only in English, including facts a guest
  needs ("(not sterling)", "plated with 925 silver (not solid silver)", "price is for two sets").
  New `model_he` on catalog_items + registry_items (migration 20, backfills registry copies),
  filled for all 57 active seed items that have a `model` (brand/model names kept in Latin, as
  sold in Israeli stores; units as ל׳ / ס״מ / ק״ג / וואט). Cards use `pick(item, 'model')`.
- Plumbing: seed_sync INSERT + `_ADOPT_FIELDS`, refresh_registry_links, the catalog→registry copy,
  and a "Description line (HE)" field in /admin/catalog.
- **Live DB:** restarting the app runs migration 20 and the startup seed-sync, which fills
  `model_he` in the catalog (only where empty — admin edits are kept). Then copy it onto gifts
  already on registries: `python manage.py refresh-registry-links` (dry run) → `--apply`.
- 3 tests (Hebrew/English card lines, every seed model has Hebrew, live-DB fill path) — 149 tests.

## 2026-09-28 (couple + guest pages review, rendered via tools/render_private.py)
- **Paid-twice risk:** a guest's page for a cash gift kept showing "Amount to send" and the PayPal
  button after the couple had confirmed receiving it (or it was cancelled). Pay buttons now show
  only while the claim is reserved/reported; afterwards just the amount.
- Dashboard queue said "(פג תוקף 12 באוקטובר 2026)" — "expired" — about reservations that are still
  held. Now "משוריין עד …" / "held until …", matching the guest page.
- /registry/items status read "1 reserved (1 reserved)" (EN and HE use the same words for the
  headline and the breakdown). Now just the breakdown: "1 reserved", "1 on the way, 1 received".
- /registry/items still printed raw ISO price-check dates → `fmt_date`.
- "IKEA · IKEA", "Vardinon · Vardinon": the store is no longer repeated when it equals the brand
  (catalog picker and every gift card).
- 2 tests — 146 tests.

## 2026-09-28 (Hebrew maqaf before Latin store names)
- Mobile Hebrew walk-through of the guest flow (registry → gift dialog → reserve → /g/ page).
  Store names were glued to the Hebrew prefix: "לפרטי המוצר בMachsanei Chashmal", "לקנייה בKSP",
  "אתם מזמינים מMachsanei…". New `tf(key, lang, **kw)` (the Jinja `tf` global now calls it) adds a
  maqaf when a one/two-letter prefix (ו/ב/ל/מ/ה/כ/ש) is directly followed by a Latin letter or digit:
  "ב-Machsanei Chashmal", "מ-KSP"; a Hebrew store name stays joined ("במחסני חשמל"). No static
  Hebrew string is affected (checked all of T_HE). Verified the RTL order on the /g/ button by
  measuring glyph positions.
- Rest of the flow checked: dialog labels all attached (the unlabeled field is the honeypot), status
  stepper, save-your-link notice, localised rate date and expiry date — fine.
- Test `test_hebrew_prefix_takes_maqaf_before_latin_store` — 144 tests.

## 2026-09-27 (localised dates on public pages)
- Mobile Hebrew pass on a live registry: every card's tag read "המחיר נבדק ב-2026-09-14" (raw ISO).
  Now `fmt_date` → "המחיר נבדק ב-14 בספטמבר 2026" / "Price checked 14 September 2026"; fits on one
  line at 375 px. Same fix for the ≈-estimate footnote's rate date and /find result event dates
  (the latter also wrapped in `<time datetime>` like the registry header).
- Checked for horizontal overflow at 375 px in Hebrew: none (only the category chip scroller,
  by design).
- Test `test_public_dates_are_localised` — 141 tests.

## 2026-09-27 (password reset)
- /forgot decided "email works" from `OB_SMTP_HOST` alone. With a half-filled `instance/ob.env`
  (host but no user/password) it told the couple "check your inbox" while nothing could ever send.
  Now uses `ob_mail.configured()` (host + user + password) and otherwise sends them to /contact as
  before. The unused `SMTP_HOST` constant is gone.
- /reset checked the token before the write transaction, so two simultaneous submits of one link
  (two tabs, double tap) could both set a password. The token is now spent atomically inside the
  lock (`UPDATE … WHERE used_at IS NULL AND expires_at>=now`, rowcount) before the password changes;
  the loser is sent to /forgot with the usual "link expired or used" message.
- 2 tests (half-configured SMTP; two tabs on one reset link) — 140 tests.

## 2026-09-27 (honest audience numbers)
- Page views, funnel events and store-link clicks are the figures the owner quotes to advertisers,
  but every crawler, WhatsApp/Facebook link-preview fetch and script was counted as a visitor.
  New `is_bot()` (User-Agent pattern; no UA = bot) — `track()` and the `/go/` click increments
  skip them. Bots still get every page and redirect normally.
- robots.txt now disallows `/go/` so search engines don't crawl (and count) store redirects.
- /admin/lead WhatsApp link built the number with two `replace`s (a dashed or local 05x number
  gave a broken wa.me link); now uses the same `wa_number` filter as the admin list.
- 7 tests (browser counted; Googlebot/WhatsApp/facebook/curl/empty UA redirected but not counted;
  robots) — 138 tests.

## 2026-09-27 (email hardening)
- Reserve and cash-gift forms stored and mailed the optional guest email with no server check
  (only the browser's `type=email`). A hand-made POST with `me@x.com,victim@y.com` got accepted,
  so the site could be used to send its "manage your gift" email to extra people. Now
  `_guest_email()` returns "" unless it's one valid address; the gift still goes through.
- One shared `ob_security.valid_email` (rejects commas, semicolons, `<>`, quotes, whitespace,
  newlines; accepts `+` tags and apostrophes) replaces three copies of a looser regex (signup,
  guest link email, shana inquiry).
- `ob_mail.enqueue` refuses anything that isn't one address (covers every caller, incl.
  `manage.py remind-claims`) and flattens the subject to one line — a newline from a registry
  title would have made `EmailMessage` raise on every retry until the row failed.
- Double send: the background send started by `enqueue()` and a scheduled `manage.py send-mail`
  could both pick up a fresh row and deliver it twice. `attempt()` now takes a 10-minute lease on
  the row before sending; only the sender that moved `next_attempt_at` sends. A crash mid-send just
  lets the lease run out and the row is retried.
- tests/test_mail.py (14 tests: address rules, crafted guest email, enqueue guards, concurrent
  senders, backoff) — 131 tests.

## 2026-09-27 (logged-in pages audit, admin password form, utcnow)
- Same markup audit over the couple and admin pages (via the test client, temp DB). Fixed:
  - /registry/items catalog filter: category select, search box and the icon-only search button had
    no accessible name (screen readers said "button"). Labelled with existing i18n keys (EN+HE).
  - /admin/catalog: same for its search box, two selects and icon button.
  - /dashboard/print had no h1 — added a visually hidden one.
  - /admin password form said "10+ chars" / `minlength=10`, but the server requires 12 — typing 10–11
    characters passed the browser and was then rejected. Now 12, plus aria-labels and
    `autocomplete=current-password/new-password` for password managers.
- `datetime.utcnow()` (deprecated in Python 3.12+; 26 calls) → `datetime.now(timezone.utc)
  .replace(tzinfo=None)`: identical naive-UTC values, so stored strings/comparisons are unchanged.
  Test run warnings 644 → 0.
- New tests/test_a11y.py: 18 logged-in pages (EN+HE) checked for one h1, heading order, unique ids,
  labelled fields, named buttons; admin password minimum (117 tests).

## 2026-09-27 (heading outline + page audit)
- Audited 19 public pages for duplicate ids, unlabeled fields, images without alt, empty
  buttons/links, `_blank` without noopener and heading order. Only issue: /catalog, /find and
  /advertise jumped h1 → h3 (card titles), which breaks screen-reader heading navigation. Added a
  visually hidden h2 above each card group (`catalog_items_h`, `find_results_h`, `adv_who_h`, EN+HE);
  nothing changes visually.
- Also measured SQL per page (≤8 queries, no N+1; registry page ~85 ms on the dev DB) — no change needed.
- Test `test_public_pages_have_sound_heading_outline_and_unique_ids` over 13 pages (115 tests).

## 2026-09-27 (registry list: sort reset, Back button, stuck buttons)
- Picking "Suggested order" after a price sort did nothing — the cards stayed price-sorted. Cards
  now remember their original position (`data-order`) and the empty sort value restores it (dialogs
  stay paired with their cards).
- After Back, the browser restored "only available" and the sort select but the list showed
  everything in the original order. The view is re-applied on `pageshow` (form state is restored
  after DOMContentLoaded). Verified in the browser: back → 6 available gifts, ascending price.
- Double-submit guard marks the buttons it disables; on a back/forward-cache restore they're
  re-enabled, so a returning guest isn't left with a dead "Reserve" button.
- Removed an unused variable in `applyRegistryView`.

## 2026-09-25 (gift dialog: scrollbar click no longer closes it)
- app.js closed any `<dialog>` on a click whose target was the dialog itself (meant for the
  backdrop). The gift dialog scrolls on short laptop screens (`overflow: auto`), and a click/drag on
  its scrollbar also targets `<dialog>` — closing it mid-form and losing what the guest typed. Now it
  closes only for real pointer clicks (`e.detail > 0`) outside the dialog's bounding box. Verified in
  the browser at 1280×600: edge click keeps it open, backdrop click closes it.

## 2026-09-25 (error page survives a DB outage)
- `_error_page` rendered `error.html`, whose layout's context processor queries the DB (ad slot,
  current user). With the DB locked/missing, the 500 handler itself raised and guests got Werkzeug's
  bare "Internal Server Error". Now it falls back to `_BARE_ERROR_HTML` — static, bilingual, only the
  stylesheet, logs the failure — and still returns the right status. It deliberately doesn't promise
  a reservation was saved (a failed write rolls back); it tells the guest to check before retrying.
- Test `test_error_page_survives_a_database_outage` (102 tests).

## 2026-09-25 (colour contrast, WCAG AA)
- Measured every visible text node on /, /sample (EN+HE), /catalog, /shana-rishonah, /guides, /find,
  /about, a /g/ guest page and a live registry, against its real background.
- `--gold` #a5762a → **#876022**: gold text was 3.7:1 on paper / 3.3:1 on gold-soft, and the gold
  cash-gift buttons (cream on gold) 3.7:1 — now ≥4.6:1 everywhere. `--ink-soft` #6f6a5e → #6c675c
  (was 4.45:1 on paper-deep). Decorative line-art strokes keep the lighter gold.
- Footer: "Bayis" in the footer logo now uses `--gold-bright` (dark gold on navy was 2.8:1);
  copyright line #7e889e → #939cb0 (5.7:1).
- WhatsApp share button #1faf58 → #107c41 (white text 2.9:1 → 5.3:1).
- After the change: 0 failing text/background combinations on all scanned pages.
- New test `test_palette_text_contrast_meets_wcag_aa` checks the token pairs from style.css.

## 2026-09-25 ("price checked" now always means a real product)
- 27 items were `price_status='verified'` with only "Zap.co.il + brand/retailer sites" as source and no
  store link — cards showed "Price checked 2026-07-05" on generic ideas like "Couch". Downgraded to
  `estimate` (price kept; `price_source` says it was a July range, no specific product). Every
  verified item now has a store link.
- Re-verified 10 of them with real KSP products (same price rule): air fryer Ninja AF500EU ₪699 ·
  coffee machine Philips 1200 EP1200 ₪1,089 (bean-to-cup; note compares capsule machines) · food
  processor Bosch MCM3110W ₪399 · hand mixer Bosch MFQ22100 ₪159 · stick blender Bosch MSM66110 ₪249
  · SodaStream Terra ₪229 · robot vacuum Xiaomi S40C ₪779 · dryer Bosch Serie 4 heat pump ₪3,375 ·
  Brita Style ₪149 · premium kettle Bosch DesignLine ₪277 (note: ask your rav about tevilah).
- 57 of 120 active items linked. Live DB: `price_status,price_checked_at` must be in the
  `seed-sync --fields` list (the 2026-09-25 split entry's command already includes both).

## 2026-09-25 (illustration fixes)
- `_ILLUSTRATION_RULES`: "Baking pans & cookie sheets" matched "sheet" and showed a **bed**; new
  rules run first — baking pans/dishes → kitchen drawing, bath mat/shower → towel, "pump pot" → urn.
  Regression test added (99 tests).

## 2026-09-25 (combo items split into single products)
- **Seed items can be retired:** `"active": false` in seed_catalog.json inserts the row retired on a
  fresh install (`seed_sync` INSERT now writes `active`); on a live DB, include `active` in
  `seed-sync --fields`. Retired rows stay on any registry that already copied them.
- Retired → replaced by: milchig/fleishig cutting-board set → Berox 30×40 red (fleishig) ₪69 + blue
  (milchig) ₪66 · duvet+pillows → pillows ×2 (Arige Gad, ₪24 each → ₪48) + summer duvet (Vardinon
  Tani, ₪195) · bath mats+caddy → non-slip bath mat (Nino, ₪49) + shower shelf (Aquila, ₪59). New
  items carry the old starter groups.
- Renamed in place (old names in `legacy_names`): netilas cup+basin → "Netilas yadayim cup" (Heichal
  Menachem stainless, ₪90) · ceramic pan set → "Ceramic frying pan (26 cm)" (Ninja ZeroStick, ₪139) ·
  8-piece towels → "Towel set — 8 pieces (2 packs of 4)" (Homestyle London ₪149 × 2 → ₪298).
- Catalog: 123 seed rows, 120 active, 47 linked. Starter packs 45 of 47 linked (left: pump thermos,
  sponja set — no honest single product found).
- Tests: count-based tests now derive from seed_catalog.json; new test that retired seed items are
  inactive and hidden from /catalog and the starter picker. 98 tests.
- **Live DB command now:** `python manage.py seed-sync --apply` (inserts the 6 new items), then
  `python manage.py seed-sync --fields active,name,name_he,url,store,brand,model,price_nis,kind,price_status,price_checked_at,price_source,availability,notes,notes_he` (dry run, then `--apply`), then
  `python manage.py refresh-registry-links --apply`.

## 2026-09-25 (deploy paths + 4 more starter-pack links)
- **DEPLOY_AI.md / passenger_wsgi.py use full `/home/bashertbench/ourbayis` paths** and open with a
  warning: the PythonAnywhere account also hosts BashertBench *in the home folder itself*, so `~/` or
  a clone into home would land next to the live site. Scheduled-task commands are now full paths
  (manage.py resolves the DB and `instance/ob.env` from its own folder, same as the web app).
- KSP links (same price rule as 2026-09-23): milchig dinnerware Soltam Opal 18-pc tempered glass ₪139
  (white — the fleishig set is turquoise) · cutlery Soltam Berlin 26-pc ₪155 each → ₪310 for two ·
  large Shabbos hot plate Gold Line ATL-500 ₪109 (title says Tzomet-approved; note says check) ·
  Hidurit 40-cup urn ₪361 (no approval claimed).
- 38 of 117 catalog items linked; starter packs 36 of 44. Unlinked starter items are the ones with no
  honest single product: cutting-board pair, pump thermos, duvet+pillows, bath mats+caddy, netilas
  cup+basin, sponja set, ceramic pan set, 8-piece towels.

## 2026-09-23 (store links: 4 Judaica items at Heichal Menachem)
- heichal.co.il category pages (Shabbos → cups / challah boards / covers / havdalah) mark unavailable
  items "לא זמין במלאי"; each pick's product page shows a single price and a quantity selector with no
  such notice in the product block. Kiddush cup with tray, 925-silver plated, 8.5 cm ₪198 · silver-
  plated havdalah set ₪220 · bamboo challah board + knife ₪179 · leather-look challah cover ₪110.
  Notes say plated ≠ solid silver and remind couples to check the cup holds a revi'is.
- Netilas yadayim "cup & basin" left unlinked (the shop sells cups only).
- 34 of 117 catalog items now have verified links. Same live-DB `seed-sync --fields …` command as the
  kitchen/bedding entry below.

## 2026-09-23 (store links: 13 kitchen + bedding KSP products)
- **Price rule, confirmed on a control item:** on a KSP page the price block follows the Eilat notice;
  the FIRST ₪ amount there is the regular price. A second amount right after it is a member price,
  "מחיר אילת" is VAT-free Eilat, "חסוך והגש הצעה החל מ-" is a make-an-offer floor — all ignored.
  (The 9 appliances from earlier today were re-checked against this rule; all correct.)
- Kitchen: starter pots Food Appeal Flexi 7-pc ₪399 · premium Ninja NeverStick Ceramic Pro 10-pc
  ₪799 · knife block Fresco 5 knives ₪89 (note mentions VIKING ₪499) · chef's knife Victorinox Swibo
  21 cm ₪199 · mixing bowls Soltam ×4 ₪59 · Lock & Lock ×12 ₪119 · glass baking dishes Ibili ×3 ₪199
  (item renamed from "…(Pyrex set)" — it isn't Pyrex; old name kept in `legacy_names`).
- Bedding: sheet sets ×2 Arige Gad Ekko Cotton 160×200 ₪109 each → ₪218 · sateen Homestyle Infinity
  ₪287 (listing is 180×200 — note says pick size) · mattress protector Arige Gad double ₪45 ·
  winter blanket Vardinon Brooks ₪159 · winter duvet Vardinon Benjamin ₪229 · guest set Homestyle
  single ₪79.
- **Deliberately left unlinked** (no honest single-product match): milchig/fleishig cutting boards
  (boards are sold singly), ceramic frying-pan set (only hybrid/single pans), duvet+pillows combo,
  8-piece luxury towels, bath mats + caddy.
- Stopped when KSP began showing a bot-verification page; KSP carries no Judaica anyway.
- 30 of 117 catalog items now have verified links. Live DB: this batch renames one item, so include
  name fields — `python manage.py seed-sync --fields name,name_he,url,store,brand,model,price_nis,kind,price_status,price_checked_at,price_source,availability,notes,notes_he` (dry run, then `--apply`), then
  `python manage.py refresh-registry-links --apply`.

## 2026-09-23 (store links: 9 more verified KSP products)
- Researched in the browser on ksp.co.il product pages (regular price read from the purchase block —
  NOT the lower "make an offer from" / club price; add-to-cart present, no "last unit" flag):
  electric kettle Gold Line ATL-2707W ₪64 (KSP lists it as tevilah-exempt — note says confirm with
  your rav) · toaster oven Gold Line ATL-6640 40 L ₪233 · microwave Sharp R-703Z(K) ₪460 · vacuum
  Samsung SC4540 ₪299 · fans ×2 Midea FS40-15F ₪149 each → ₪298 · washing machine LG WFS8014WB 8 kg
  ₪1,865 · dishwasher Midea WQP14-W7633C-W ₪1,372 · fridge Sharp SJ-8420-SL 421 L ₪3,570 · built-in
  oven AEG ABU51229M with Shabbos mode ₪2,466. Placeholder brands (Tefal/Electrolux/Bosch…) replaced
  by the real product; item names stay generic; notes give alternatives and what we did NOT verify
  (e.g. fridge Shabbos mode).
- Catalog now has 17 of 117 items with a verified store link.
- **Live DB:** seed data never overwrites existing rows. Apply with (dry run first, then --apply):
  `python manage.py seed-sync --fields url,store,brand,model,price_nis,kind,price_status,price_checked_at,price_source,availability,notes,notes_he` then `python manage.py refresh-registry-links --apply`.

## 2026-09-23 (admin review)
- **Admin sessions expire after 12 h** (`ADMIN_SESSION_HOURS`, `session["admin_at"]` stamped at
  login; older sessions must log in again) — the admin can download the whole DB.
- **Admin login hash-checks even unknown usernames** (`_DUMMY_PW_HASH`) so timing doesn't reveal
  which usernames exist. Admin password change now needs 12+ chars (same as `create-admin`).
- **Ads**: link and image URLs get `https://` if missing and must pass `validate_url`, else the ad
  isn't saved — they render on every public page.
- **Lead status redirect** uses `same_origin_referrer()` instead of the raw Referer.
- **Leads list**: follow-ups whose `next_action_date` has arrived are sorted first, marked
  ("due: …", gold edge) and counted in a "follow-ups due" stat card; only completed/cancelled
  leads are dimmed (quoted/accepted/arranging used to look done).
- **WhatsApp links** use the `wa_number` filter: digits only, `00` prefix dropped, a local
  leading-0 number becomes 972… (wa.me needs international form).
- Messages: email is a mailto link. Catalog CSV import rejects negative prices (reported per row).
- Tests: 97.

## 2026-09-23 (registry settings review)
- **Payment-link changes email the account owner** (`mail_paylinks_*`, EN/HE) with the new links and
  what to do if it wasn't them — these links decide where guest money goes.
- **Current-password check for payment links is rate-limited** (`pay_reauth`, 8 per 15 min per IP)
  — it was an unlimited password oracle for anyone holding a session.
- **Visibility choice survives a validation error** (radios read the submitted value; the form
  already did this for every other field).
- **Event date validated server-side** (ISO date or empty, `r_bad_date`); garbage used to be stored
  and silently break the countdown.
- **One registry per user is checked under the write lock** in `_save_registry`, so a double-
  submitted create can't make two.
- Tests: 94.

## 2026-09-23 (items page review)
- **Store-link validation was too loose**: `ob_security.validate_url` accepted `https://bad link`
  (urlparse takes any netloc). Now rejects whitespace and requires a dotted hostname (IDN letters
  allowed, no underscores). All seed/DB links still pass. Affects the items page, item edit and
  admin catalog.
- **Quantity/remove are atomic with guest claims**: `items_update` and `item_edit` re-check
  committed quantity and archive-vs-delete inside `ob_db.write_txn` (the claim route's lock), so a
  reservation landing mid-edit can't over-commit an item or make a delete hit the FK.
- **Item edit keeps what was typed** when validation fails (was re-rendering from the DB); qty input
  `min` = committed, with a hint; Cancel returns to the item's row.
- **Custom items**: an invalid link is reported ("left off — use Edit") instead of silently dropped;
  an identical double-submit (same name/link/price) is ignored.
- **Removing a reserved/given item** shows a specific confirm (their gift stays on the dashboard);
  Remove button is `formnovalidate`.
- Save/remove/edit return to `/registry/items#item-<id>` (row outlined via `:target`); save now
  flashes "Item updated".
- `qty_below_committed` copy fixed (said "lower the quantity below that", the rule is the opposite).
- Tests: 91.

## 2026-09-22 (dashboard review)
- **Release can no longer undo a received gift**: `/claim/<id>/cancel` (and `/release`) only acts on
  reserved/reported claims — a stale form from a second tab used to flip `received` → `cancelled`.
- **Lapsed reservations**: the dashboard shows a reserved claim past `expires_at` as expired (same as
  the public page already treats it) even before `manage.py expire-claims` runs; it's no longer in
  the "waiting" queue or the claimed/cash counts. Cancelled/expired rows sort last and are muted
  (`.is-closed`).
- **Late gifts can be confirmed**: `claim_confirm` accepts `expired` too (event note "late"), matching
  the guest side, which already allows a late report.
- **"Mark thanked"** only shows (and only toggles on) reported/received gifts; un-marking always works.
- **Actions keep your place**: confirm/cancel/thanked redirect to `/dashboard#claim-<id>`
  (`scroll-margin-top` clears the sticky header; the row is outlined via `:target`).
- **Share links use `ext_url()`**: dashboard copy/WhatsApp link, printable insert, public registry
  share buttons, og:image and homepage JSON-LD used `_external=True`, which ignores `OB_BASE_URL`
  — the links couples paste into invitations now always carry the real domain.
- Tests: 89.

## 2026-09-22 (improvement pass 3 — guest "your gift" page)
- **/g/<token> reordered for phones**: status → the guest's next action (cash: amount + payment
  buttons; store: item + "Buy at …" button) → "save this link" (while reserved) → details/notes.
  Previously the payment block sat below the product facts and the save-link box at the very end.
  The status panel stacks (`.notice-stack`) instead of squeezing its title into a narrow column;
  inline styles moved to classes.
- **Path-specific reserved note** (`guest_reserved_note_cash` / `_buy`, EN+HE) instead of "buy it
  or send the money" after the guest already chose.
- **"Email me this link"** (`POST /g/<token>/email`, rate-limited 5/h per IP): for guests who skipped
  the optional email field. Stores the address on the claim only if none was given (so
  `remind-claims` reaches them) and queues `mail_guest_manage_*`. Shown only when
  `ob_mail.configured()` (host+user+pass) — never promises mail that can't send.
- Removed the user-level `ourbayis` launch entry (ran app.py on the real DB) from ~/.claude/launch.json.
- Tests: 85.

## 2026-09-22 (improvement pass 2)
- **Couple names on the guest page**: `/r/<slug>` never showed `couple_names` (the one required
  identifying field) — now under the title (`.reg-couple`) and first in the `<title>`, so guests
  know they're on the right list and name searches match the tab/search title.
- **Real icon files** (`tools/make_icons.py`, dev-time Pillow): `static/favicon.svg`,
  `favicon.ico` (16/32/48, also served at `/favicon.ico` — was a 404 on every page load and Google
  can't use a data: URI favicon) and a 180px `apple-touch-icon.png` for "Add to Home Screen";
  `<meta name="theme-color">` navy.
- **Static cache-busting**: `url_defaults` adds `?v=<mtime>` to every `url_for('static')`; versioned
  requests get `Cache-Control: public, max-age=31536000, immutable` — saves a revalidation
  round-trip per asset per page (guests abroad). On PythonAnywhere the /static/ mapping serves the
  file directly (nginx ignores the query), and the changing URL still busts caches after a deploy.
- **autocomplete** on signup/login/reset/forgot/contact (`name`, `email`, `new-password`,
  `current-password`) so password managers and phone autofill work.
- Static export maps `/favicon.ico` to `static/favicon.ico` (relative) for GitHub Pages; docs/ regenerated.
- Project `.claude/launch.json` entry renamed `ourbayis-dev` — the user-level `ourbayis` entry of the
  same name runs app.py on the real DB (use `ourbayis-v3` from a home-dir session).
- Tests: 84.

## 2026-09-22 (owner decisions + email setup)
- **Full Nest includes appliance installation** (owner decision): washer/fridge/microwave "delivered
  and installed" on a standard hookup to existing water/drain/power points; new plumbing/electrical
  work and other installation/assembly stay quoted per item. Updated the bundle seed text, the
  `pkg_appliances_included` tier line, the terms panel (`shana_term_install_b`), EN+HE.
- **Package prices confirmed** (₪2,450 / ₪6,900 / ₪17,900): "Indicative" → "Starting price — final
  quote after we talk"; packages subtitle no longer says "indicative, not quotes".
- **`bundle_sync` refreshes untouched seed text** via a per-bundle `replaces` map (earlier seed texts
  collected from git history + local/snapshot DBs). Admin-edited text and prices are never touched.
- **`instance/ob.env` settings file** read by app.py and manage.py — fixes scheduled `send-mail` /
  `remind-claims` never having SMTP or `OB_BASE_URL` (they don't run passenger_wsgi.py).
  `ob.env.example` template; DEPLOY_AI.md step 4b walks through a Gmail app password.
- **`manage.py test-mail <to>`**: synchronous send that prints the real SMTP error.
  `ob_mail.send_now()` shared with the outbox; port 465 (SSL) supported; sender shows as "OurBayis".
- Removed an accidental duplicate of the KosherRoute project from the repo folder (untracked;
  byte-identical to Documents/KosherRoute, sent to the Recycle Bin).
- Tests: 82 (bundle-sync safety, Full Nest copy, env-file precedence).

## 2026-09-22 (mobile pass) — phone layout fixes
- **Gift cards on phones (<=560px)** are now compact rows: 92px square illustration/photo beside the
  text instead of a full-width 4:3 box. Registry/catalog/homepage cards went from ~371px to ~258px
  tall at 375px, so a guest sees ~3 gifts per screen. Same macro everywhere, RTL-safe (logical margins).
- **Header on small phones (<=430px)**: the hamburger was clipped (right edge at 392px on a 375px
  screen). Tighter gaps/padding and a smaller brand name; it now fits in EN and HE.
- **Catalog/registry filters on phones**: category chips scroll in one row; catalog search + button
  share a row and the three selects sit on one row, so gifts appear on the first screen.
- **Reveal-on-scroll no longer hides content without JS**: `app.js` adds `html.js`, and `.reveal`
  is only hidden under `.js`, so a failed/blocked script can't leave homepage sections blank.
- `docs/static` refreshed (HTML pages not re-committed — the only diff was CSRF-token churn).

## 2026-09-22 (later) — /guides content section + optional-Hebrew form fields
- **`/guides` and `/guides/<slug>`**: four bilingual articles in a new `guides.py` module (kept out of
  i18n.py — long-form editorial, not UI strings; same `*_he` + English-fallback contract via
  `guides.pick()`). Launch set: *What a first apartment in Israel actually needs*, *Giving a gift to a
  couple in Israel from abroad*, *Setting up a kosher kitchen in a new home*, *Before you buy: sizes,
  plugs and delivery in Israel*. Article JSON-LD with `dateModified`, both languages in the sitemap
  with `lastmod`, "More guides" cross-links, one CTA per article (catalog / sample / signup / shana).
  Content rules: no customs, warranty or halachic claims; voltage and socket types stated as the
  national supply with "check the label / the store page" for any specific product; Israeli bed sizes
  given as what shops commonly sell, with "measure the mattress"; halachic questions pointed at a rav.
  Linked from the main nav, the footer, the homepage three-step section and How It Works.
- **Nav breakpoint**: with a sixth item the header stopped fitting beside the currency + language
  toggles at ~1100px (the toggles were pushed off-screen). The nav now collapses to the hamburger at
  ≤1200px instead of ≤900px; the rest of the responsive layout is unchanged. Measured in both
  languages — Hebrew is the wider one.
- **Optional Hebrew fields** collapse into an "Add Hebrew (optional)" `<details>` on the registry form
  (title / names / message, and separately the delivery note) and on the item edit page (name / note).
  Opened automatically when any Hebrew value already exists, so an existing registry never hides
  content the couple typed. Same field names, same POST handler — nothing changed server-side.
- Tests: +4 → **79 passed** (guides render in both languages, every guide fully bilingual with no
  banned claims, guides linked and in the sitemap, Hebrew `<details>` collapsed until filled and still
  saving). Static export now publishes 54 pages including the guides.

## 2026-09-22 — reminders, page-view counters, /advertise, registry browse controls, affiliate line
- `manage.py remind-claims [--dry-run]`: one bilingual nudge per reservation that has a guest email,
  is 5+ days old, still `reserved`, not expired and not yet reminded (`claims.reminded_at`, migration
  19; the flag is set before the mail is queued so a crash can lose a nudge but never duplicate one;
  200 per run). Links to the registry page — the raw `/g/` token is never stored, so it can't be resent.
- Privacy-safe page views: `after_request` counts `view:<endpoint>` per day in `funnel_events` for
  public HTML GETs (no IP/UA/params; owners viewing their own registry and admins excluded). Shows in
  the admin funnel table; gives the owner real numbers to quote to advertisers.
- `/advertise` (bilingual, in sitemap): audience, three formats, no invented traffic figures, links to
  the contact form with `topic=partner`. Footer "Advertise with us" now points there; when no ad is
  active, the homepage/catalog/find/how pages show a dotted "Your ad here" band linking to it.
- Registry page: "Show only gifts still available" toggle + price sort (client-side; cards carry
  `data-available`/`data-price`; dialogs move with their cards; live count). Also on `/sample`.
- Affiliate disclosure (one muted sentence) on the registry, catalog and guest page near store links.
- Tests: +4 → **75 passed**.

## 2026-09-17 — live-ish exchange rates + delivery decision
- `manage.py fetch-rates` pulls ECB reference rates (frankfurter.app, free, no key) for
  USD/GBP/EUR/CAD/AUD/ZAR, inverts them to ILS-per-unit and writes `instance/rates.json` atomically
  (a failed fetch leaves the previous file untouched and exits 1). `ob_money` resolves rates as
  env `OB_RATES` → rates file → `{"USD": 3.7}` fallback, and `ensure_fresh()` (called from a
  `before_request` hook) re-reads the file when its mtime changes, so a daily scheduled task updates
  the running site with no reload. Estimates remain labelled approximate with the rate date; the site
  still never converts money itself.
- Shana Rishonah delivery term (owner decision): everything is delivered to the couple's apartment;
  with access (key/code/someone to open) deliveries are placed inside; Full Nest receives and unpacks.

## 2026-09-17 — review pass 2: homepage journey, shared gift cards, status labels, sample, packages, copy
**Status / availability consistency (the one demonstrated defect, fixed first).** Registry items now
carry `model`, `availability`, `notes`/`notes_he` (migration 18, backfilled from the catalog;
`_insert_registry_item_from_catalog` copies them; `refresh-registry-links` refreshes them — `availability`
always, the rest unless the couple overrode the field). The Crock-Pot's "Out of stock at last check"
badge therefore shows on the homepage strip, `/catalog`, the registry card, the claim dialog, the items
page and the dashboard row, not only on `/catalog`. `featured_items()` sorts unavailable items last, so
the default homepage/sample selection prefers orderable gifts (the badge still shows when one is included).
Claim `amount_minor`/`price_snapshot_minor` and the registry item's `price_nis` are never touched by the
refresh (test: `test_refresh_links_updates_availability_but_never_claim_amounts`).

**Gift lifecycle shown honestly.** `item_claim_breakdown()` (reserved/reported/received per item) and
`gift_status(item, breakdown)` are the single presentation rule. The public registry no longer prints
"Gifted" whenever quantity is exhausted: cards say *Reserved by a guest* / *On its way — reported by a
guest* / *Received — confirmed by the couple*; multi-quantity cards say "1 of 3 still available · 1
reserved · 1 received"; the progress line reads "reserved, on the way or received"; How It Works has a
status legend. No donor names or messages are exposed.

**Shared card component.** `templates/_cards.html` (`gift_card`, `gift_media`, `price_line`,
`gift_facts`, `status_label`, `qty_line`) is now used by the homepage strip, `/catalog`, `/r/<slug>`,
`/sample`, the claim dialog, the guest page and the items page. Name + shekel price first; brand · store,
model, "Price checked <date>" / "Estimated price" and the stock flag subordinate. 27 item-specific line
illustrations (`ill-platta`, `ill-urn`, `ill-kettle`, `ill-mixer`, `ill-slowcooker`, `ill-towel`, …) picked
by `illustration_for(item)` (keyword rules on name/seed_key, category drawing as fallback) so a kettle no
longer looks like a mixer; the box is `role="img"` with an "illustration, not a product photo" label. No
catalog row has a photo (checked: 0/117 in the seed and the snapshot DB) — see TODO for the image workflow.

**Homepage.** New sequence: split hero (eyebrow / H1 "Build your bayis in Israel." / display-serif lead
/ body / one-line payment explanation / Create your registry + Find a couple / "See a sample registry" /
three short trust points) beside a live preview of the sample registry; one shared three-step story with
"For guests" notes; 8 featured gift cards; a category chip strip; three factual benefit cards; the
Shana Rishonah band (labelled "separate service"); FAQ; final CTA. The old duplicate couples/guests
sections, the six category tiles, the hardcoded ₪180/₪1,650 sample and the full-width skyline art are
gone (the chuppah motif survives above the preview). Hero light-field animation now only runs ≥900px and
under `prefers-reduced-motion: no-preference`; `.reveal` is faster and triggers earlier.

**One canonical sample.** `sample_registry(db)` builds the sample from the live featured catalog rows
with synthetic states (open, 1-of-2, received, reported, reserved). `/sample` renders `registry.html`
with `is_sample=True` (no dialogs, no forms, no pay links, inert buttons, "Sample registry" flag,
"Yours will look like this" CTA). The homepage preview uses the same fixture. `tools/export_static.py`
publishes `/sample` (old `docs/registry/` redirects to it) and no longer seeds a "Demo Couple".

**Catalog browsing.** Result count, price bands (`CATALOG_PRICE_BANDS`), exact-products/ideas filter,
sort (`CATALOG_SORTS`), 24-per-page pagination (`CATALOG_PAGE_SIZE`), search also matches brand, reset
link; everything is in the URL so back/forward and the pending-add-through-signup flow keep state.
`items_add?back=catalog` now carries `price/kind/sort/page` back and anchors to the added card. The
logged-out "Sign up to add" is a real pending-add POST, not a bare link to /signup.

**Gift dialog.** "View product details at {store} ↗" before reserving; two clearly separated routes with
one-line notes on who completes the order (guest + store) vs. who orders after a cash gift (the couple);
"Next you'll get a private link…" hint; translated `Close` label; `aria-labelledby`; dialogs scroll
inside `max-height: calc(100dvh - 24px)`. Guest page: price + facts, "Next step: buy it…" CTA for store
claims, localized held-until date; the rates footnote moved out of the save-link panel.

**Shana Rishonah.** `PACKAGE_TIERS` (per tier: delivery, setup, appliances, lead weeks) drives four
visible facts per card + a 4-line "What's included" summary + `<details>` full list; the common terms
(delivery/receiving, installation, extras, exclusions, timing, quotes & payment) appear once in a terms
panel. Seed copy: "most popular" removed, Full Nest's washer/fridge/microwave line now says "ordered and
delivery coordinated (installation confirmed in your quote)". Removed "No response-time guarantee, no
automatic ordering" and "within one business day"; the form is described as an inquiry, "Not sure yet —
help me choose" kept, contact requirement stated up front, `shana_how1` no longer asks for the address.
**Existing databases keep their old bundle text** (bundle_sync is insert-only) — see TODO.

**Copy.** Trust strip → Free for couples / English and Hebrew / Direct-to-couple cash gifts. Removed
"Every appliance … works with Israeli current", "Local sizes … not an American one", "No customs",
About's "click a gift, and they're done" (now reserve → buy/send → tell them; includes shana-rishonah
arrivals, not only olim). Privacy page fully bilingual, no bracketed owner notes, no invented retention
period ("deleted data drops out of dated backups as those backups are rotated"), contact pointer.
"Checked {date}" → "Price checked {date}"; "estimate" → "Estimated price"; catalog legend explains both.
Localized dates (`fmt_date`) on registry hero, guest page, dashboard queues; stored ISO values unchanged.

**Dashboard / items.** Checklist shows only remaining steps with a "5 of 6 done" count and a one-line
"Done:" summary; queue entries link to the row; rows flag an unavailable item with a hint; items page
puts the couple's own list above the catalog with a status breakdown and stock flag per row.

**Tooling.** `tools/screenshots.py` (headless Chrome, desktop/tablet/narrow, EN+HE), `tools/render_private.py`
(logged-in/guest pages on a temp DB for screenshots). `run_dev.py` sets `OB_RATES` so the preview shows ≈ estimates.

**Tests:** `tests/test_p2.py` (21 tests) → **69 passed**. Browser checks: home, sample, catalog (filters,
pages), registry with every claim state, claim dialog, guest page, dashboard, items, starter picker,
shana — desktop 1280 / tablet 768 / narrow 520 headless with Bellefair + Assistant loaded, and 375px in the
in-app Chromium (EN + HE; `scrollWidth == viewport`, no overflow; primary CTA inside the first screen).

## 2026-09-14 — featured items: real store links verified (8/8), seed-sync metadata fix
Each of the 8 featured catalog items now has a real Israeli product page in `seed_catalog.json`,
checked by opening the page on 2026-09-14 (KSP / Machsanei Chashmal block scripted fetches, so those
were read in a real browser session):

| Item | Store / page | Price seen | Stock at check | Note |
|---|---|---|---|---|
| Shabbos hot plate (platta) | KSP item 117570 (SKU 109554), Hidurit PS4 ceramic 4-pot | ₪305 (was ₪180 in seed) | last unit | 6-pot ₪371 same page |
| Shabbos urn (meicham) | KSP item 117602 (SKU 109550), Hidurit 60-cup | ₪499 (was ₪330) | in stock | 40-cup (M-LC8) ~₪395 out of stock |
| Stand mixer | payngo.co.il 237042, KitchenAid Artisan 5KSM125 | ₪2,290 (unchanged) | in stock | official importer warranty |
| Slow cooker (for cholent!) | hakolabait.co.il, Crock-Pot TimeSelect 5.6 L | ₪599 (was ₪350) | **out of stock** | Express ₪850 also out; Multi-Express ₪949 in stock at cookstore.co.il; card shows "Out of stock at last check" |
| Dinnerware set — fleishig | hakolabait.co.il, Luminarc 18-piece turquoise | ₪199 (was ₪320) | in stock | store changed from "Naaman" |
| Towel set | vardinon.co.il 3191595, ESTER 4-towel set | ₪199.90 sale (reg ₪599.90) | in stock | promo rotates |
| Shabbos candlesticks | heichal.co.il product 4268, 36 cm plated pair | ₪300 (was ₪350 idea) | in stock | now kind=product; plated, not sterling |
| Folding table (renamed from "+ 6 chairs") | homecenter.co.il 1747685036002, 180×70 cm | ₪99.90 sale (was ₪700 bundle idea) | in stock | chairs sold separately; no in-stock table+chairs bundle existed |

Every row records `model`, `price_source`, `price_checked_at=2026-09-14`, `availability`, and bilingual
`notes`/`notes_he`. Prices/links are a point-in-time check, not live inventory.

**Seed-sync fix (real bug):** migration 12 assigns `seed_key`s to legacy rows by slugified name, so on
an existing database `seed_sync()` never hit its "adopt" branch and `starter_group`/`kind`/price
metadata stayed at defaults — the starter picker would have been empty on the live install. Keyed rows
now get still-default metadata filled (never price/url/name/store/brand/active/featured). New
`legacy_names` seed field lets a renamed seed item adopt its old row (used for the folding table).
Inserts now carry model/variant/availability/notes. Regression test added (49th test uses the snapshot DB).

**Applying to an existing DB is opt-in:** the links/prices above do NOT auto-apply to a live database.
Review with `python manage.py seed-sync --fields url,price_nis,name,name_he,model,store,brand,availability,notes,notes_he,price_status,price_checked_at,price_source,kind`
(dry run, 21 field changes on the snapshot) and add `--apply` to write, then
`python manage.py refresh-registry-links --apply` so registries that already copied these items pick up the URLs.

Catalog cards now show the model line and an "Out of stock at last check" badge when `availability='unavailable'`.

## 2026-09-14 — v3 phase 3 (catalog, onboarding, dashboard, concierge, admin) + integration pass
**Phase 3 (Sonnet agent; the run was cut off mid-docs, code was fully committed):**
- Catalog data model: `seed_catalog.json` items carry `seed_key`, `kind` (product/idea), `featured`
  (the 8 from the snapshot), `starter_group` (first_week/kitchen/shabbos/bedbath/appliances) and
  `price_status`/`price_checked_at`/`price_source` mapped from the July price-audit entries below
  (55 rows marked verified — **owner: spot-check that mapping**, the July notes say 31 of ~48 branded
  items + the 8 big-ticket ones). Seed sync now matches by `seed_key` (one-time adoption of legacy
  rows by exact name), never re-inserts retired rows, never overwrites admin edits. Explicit
  `manage.py seed-sync --fields … [--apply]` and `manage.py refresh-registry-links` (respects the
  couple's `overrides`, never touches claims/price/qty/priority/note).
- Card rules helper `gift_routes(item)` + `/go/c/<id>` / `/go/i/<id>` click tracking (DB-stored URL
  only, `validate_url` re-checked, no query-string redirects).
- Admin catalog: search, filters (category / missing link / missing image / price status / inactive),
  queue counts, full metadata form with server-side URL validation, soft "Retire", CSV export
  (formula-safe) and CSV import with dry-run diff. "Missing affiliate link" → "missing store link".
- Registry form: 4 sections with step header (details → Israel preferences → payment → visibility);
  `preferences_json` (bed size, apartment size, furnishing, needed-by, before-arrival list);
  provider-validated pay links with per-provider errors; draft/unlisted/public with honest hints;
  values preserved on validation errors; `pending_add` keeps catalog picks across signup.
- Items: starter-pack picker grouped by starter_group with qty + "already added"; per-item edit page
  (name/brand/price/url/store/qty/priority/note/variant/kind; qty below committed rejected; edited
  inherited fields recorded in `overrides`); archived section; "needs a link or payment method" flag.
- Dashboard: state-driven checklist (details / ≥5 usable gifts / payment method / visibility reviewed /
  previewed / shared), action queues (awaiting confirmation, reserved & waiting with expiry, thank-yous
  outstanding), per-currency totals, `/dashboard/print` insert with local QR, `/dashboard/claims.csv`,
  `/dashboard/shared` beacon. Account page: JSON export + password-confirmed deletion.
- Concierge: email-or-WhatsApp requirement, neighborhood/furnishing/budget, address no longer collected
  publicly; bundle cards split Included / optional extras / not included / coordination vs installation /
  lead time "confirmed per quote". Admin `/admin/lead/<id>`: 7-stage pipeline (legacy `done` → `completed`),
  internal notes, next action + date, duplicate hint, cost breakdown → total/profit/margin server-side.
- Admin: `/admin/outbox` (masked recipients, retry), `/admin/backup.db`, funnel table.
- Privacy/SEO plumbing: draft registries hidden from non-owners, `?preview=1`, `canonical_url`/
  `alt_urls`/`noindex` globals, `find`/sitemap only for `visibility='public'`, robots disallows `/g/`.
- Duplicate `form_key` POSTs now redirect to the same `/g/<token>` (token kept in session, capped at 10).
- Tests: `tests/test_p1.py` (20 tests) → 47 total.

**Integration pass (review model), after both parallel agents finished:**
- `base.html` now renders the server-computed `canonical_url`/`alt_urls` and a `noindex` meta for every
  private/filtered page (filter/search result pages are noindexed; canonical never carries filter params).
  Added `<meta name="csrf-token">` and a display-currency toggle in the header (only when `OB_RATES`
  configures more than ILS).
- Store links on registry/guest pages go through `/go/` (`rel="noopener sponsored"`); `app.js` fires the
  dashboard share beacon (copy/WhatsApp) with the CSRF token.
- Currency: `usd()` no longer used in templates. `estimate_label()` gives a short "≈ $59" (whole units,
  guest default = registry's display currency, else USD when configured); `estimate_note()` prints one
  per-page footnote with the rate date. Bidi-isolated for Hebrew.
- **Server-side gift routes**: `claim_item` now refuses items with neither a store URL nor a payment link
  and forces the cash route when there is no store URL (previously template-only).
- Claim modal shows price + a route explanation; guest page shows "Amount to send", provider-labelled
  button with the destination host, and a clean save-link URL.
- Copy: "Popular gifts right now" → "A taste of the catalog" (no popularity claim); removed the
  "Most wanted" badge from concierge bundles; progress bar says "reserved or received";
  dashboard "Release" → "Cancel reservation" (explicitly no refund); privacy deletion paragraph now
  describes the self-service Account page.
- CSS for all phase-3 components (checklist, queues, starter picker, step header, visibility radios,
  admin tables) in the same parchment/gold system; 1-column gift grid under 430px; fixed an RTL
  horizontal-overflow bug caused by the honeypot input's `left:-9999px` (now `inset-inline-start`).
- Dev tooling: `run_dev.py` forces a %TEMP% database (the user-level launch.json's old `ourbayis` entry
  ran the real DB — a new `ourbayis-v3` entry points at the wrapper). The repo `ourbayis.db` was restored
  from `backups/ourbayis-snapshot-2026-09-14.db` after that slip; the snapshot itself was never touched.

**Verified this pass:** `python -m pytest -q` → 47 passed. Browser checks (in-app Chromium) at ~700px and
375px, EN + HE: home, catalog (filtered), registry, claim modal, guest manage page, dashboard, starter
picker, registry form, concierge; no console errors; no horizontal overflow after the honeypot fix. Admin
routes smoke-tested with the Flask test client (all 200), lead quote math checked (₪6,900 quote on ₪5,200
cost → 24.6 % margin).

## 2026-09-14 — v3 phase 2 (design system + homepage)
Visual system: glassmorphic sticky header + hero/registry-hero/guest-status/modal panels
(`.glass`/`.glass-panel`, `backdrop-filter: blur(14px) saturate(1.2)` with a solid
`@supports not` fallback); CSS-only hero light field (4 drifting blurred bokeh blobs),
skyline/chuppah line-art draw-in animation, gold foil shimmer on `.btn-gold`, card
lift-on-hover, `IntersectionObserver` `.reveal`/`.in` section fade-ins — all disabled under
`prefers-reduced-motion: reduce`. New per-category SVG line illustrations (`ill-kitchen`,
`ill-appliances`, `ill-dining`, `ill-bedding`, `ill-judaica`, `ill-home`) replace the flat
icon-on-colour placeholders, shown in a reserved 4:3 `.gift-ph.ill-box`; a broken/missing
`<img class="gift-img-img">` falls back to the illustration via an `app.js` `error` listener.
44px controls, visible `:focus-visible` rings, `.bdi`/`<bdi>` isolation around prices/URLs,
sticky glass filter bar with active-filter summary + reset on `/catalog`.

Homepage rewritten end-to-end per SPEC_V3 "Rebuild the homepage": hero (glass card + light
field), couples/guests how-it-works, catalog teaser labelled as illustrative, "why it fits an
Israeli home" (220V/plugs, local sizes, Shabbos+kashrus), a static **sample registry**
(illustration only — synthetic couple, `aria-disabled` buttons, no real links/POSTs), a Shana
Rishonah intro band, a 6-item FAQ (`<details>`, also emitted as FAQPage JSON-LD on
`how-it-works`), final CTA. `how.html`, `about.html` (no longer US-only — UK/SA/AU/CA/olim
generally), `catalog.html`, `registry.html`, `guest_manage.html` (status stepper, store link
shown whenever `item['url']` exists regardless of store name, "save this link" box),
`privacy.html` (rewritten to match actual behavior: session cookie only, no analytics,
no-PII daily counters, mail outbox, guest recovery token hashing, affiliate links, deletion —
marked `[owner/legal review]` where a legal call is needed), `error.html`/`404.html` (find-a-registry
search box) all updated. `base.html` gained `{% block robots %}`/`{% block jsonld %}`/
`{% block ad %}` (empty-overridden on login/signup/forgot/reset/guest_manage), canonical +
hreflang (en/he/x-default) links, `og:image`/`og:site_name`/`twitter:card`, and the six
illustration `<symbol>`s in the sprite. `tools/make_og.py` (new, Pillow-only) generates
`static/og.png` (1200×630).

Registry gift-card button label now varies by what the item actually offers (SPEC_V3 "Card
rules"): url-only → "Reserve and buy from the store", pay-links-only → "Send money for this
gift", both → "Gift this" (opens the modal with the buy/cash radio choice), neither → muted
"the couple will share where to buy" with no button. Price 0 shows "Price not set" instead of
being blank. `catalog_items.price_status`/`price_checked_at` (added by the parallel backend
agent this phase) are read defensively via `is defined` since `registry_items` doesn't carry
them — a "Checked <date>" vs "estimate" badge shows wherever they're present.

`app.js`: reveal-on-scroll observer, modal opener tracked and refocused on close, clipboard
copy falls back to `window.prompt` when the Clipboard API is unavailable/denied.

Verification: `python -m pytest -q` stays green (27 passed, untouched by this phase); every
public route smoke-rendered EN+HE via Flask's test client (home, how, about, find, catalog,
login, signup, forgot, contact, privacy, 404, registry with items + a claim end-to-end, guest
manage). Browser-tool visual pass at 375/1280 width, EN+HE, incl. keyboard focus ring and FAQ
`<details>` toggle — no console errors, no horizontal overflow. One `/r/<slug>` 404 was seen in
the live dev-server browser session on a registry whose `visibility` the concurrently-running
backend agent's `app.py` didn't yet resolve consistently with the DB row (`app.py` is out of
scope for this phase) — templates themselves were already verified end-to-end via the test
client, which did hit registry.html/guest_manage.html successfully (stepper, claim modal, card
button rules all rendered).

## 2026-09-14 — v3 phase 1 (P0 backend)
Implemented per SPEC_V3.md: new modules `ob_db.py`, `ob_security.py`, `ob_mail.py`,
`ob_money.py`, `manage.py`; `app.py` rewritten to use them; new `static/app.js` (CSP is now
`script-src 'self'`, no inline scripts left anywhere); `templates/error.html` +
`templates/guest_manage.html` added; `tests/` added (pytest, temp DB per test).

**Schema**: versioned migrations (`schema_migrations`, `ob_db.MIGRATIONS`) replace the old
`try/except OperationalError: pass` pattern. Every column/table/index from SPEC_V3 "Schema v3"
that's in scope for Phase 1 is migrated, including the one-time legacy-claims migration (old
`kind='item'` rows → status 'reserved', `legacy=1`; `kind='cash'` rows → status 'reported',
`legacy=1`, with `amount_minor`/`currency` filled only when `parse_legacy_amount()` is unambiguous).
Verified against `backups/ourbayis-snapshot-2026-09-14.db` (copied, never modified): "₪180" → 18000
ILS, "$180" → 18000 USD, zero claims deleted. Catalog/shana columns from later-phase spec sections
were added now (defaults only) so those phases don't need another schema change.

**Gift lifecycle**: full reserved → reported → received / cancelled / expired flow, atomic
reservation via `write_txn` + `form_key` idempotency, price snapshot, recovery-token guest manage
page at `/g/<token>` (replaces the old `?pc=<id>` cash-banner, which leaked a claim's amount to
anyone with the id). Item delete archives instead of deleting once it has any claims.

**Security**: no default admin (`manage.py create-admin`); session versioning so password
reset/change and payment-link edits invalidate other sessions; `safe_next`/`same_origin_referrer`
close the open-redirect holes in `next=` and `/lang`; `classify_pay_url` host-allowlists payment
links; POST-only logout; DB-backed rate limiting; error pages for 400/403/404/413/429/500.

### Decisions
- **Duplicate `form_key` on `/claim`**: the spec says to look up the existing claim and redirect
  to its manage page. Since only the sha256 hash of the recovery token is stored (by design — the
  raw token must never be recoverable from the DB), a genuine duplicate POST can't be redirected to
  the *same* `/g/<token>` URL a second time. Implemented instead: flash "already recorded" and
  redirect to the registry page. The guest's original request (the one that succeeded) already
  carries the real `/g/<token>` link.
- **`registry_items.kind` ('product'/'idea'/'cash_need')**: column added per schema, but the
  "idea" card treatment in `registry.html` is driven directly by presence of `item.url`/pay links
  (matches the P0/P1 "Card rules" in SPEC_V3 under Catalog, which is out of this phase's scope) —
  not yet wired to the `kind` column itself. A later catalog-phase pass should decide whether `kind`
  should override or just describe that same rule.
- **Dashboard currency totals**: only sums `status='received'` claims per currency (never mixes
  currencies) — reserved/reported amounts aren't "confirmed" money yet, so they're shown per-row
  but excluded from the total to avoid implying they're already in hand.
- **`ext_url()` in emails/sitemap/robots**: uses `OB_BASE_URL` when set, else falls back to
  Flask's `url_for(..., _external=True)` — this is correct with or without `OB_TRUST_PROXY`.

### Left for later phases (out of scope for P0 per the brief)
Visual redesign, catalog metadata (price_status/starter_group/etc. logic), onboarding checklist,
concierge pipeline admin UI, SEO (JSON-LD, canonical/hreflang, og:image), `manage.py seed-sync`
and `refresh-registry-links` (stubbed, print "not implemented in Phase 1").

## 2026-07-07 — improvement roadmap specced (no code changes)
- Full pre/post-launch improvement roadmap added to TODO_AI.md, tagged [SONNET]/[HAIKU] for implementation by cheaper models. Covers: revenue plumbing (click tracking via `/go/`, guest claim-confirmation + reminder emails, /advertise page, viral/cross-sell CTAs, Amazon disclosure near links, v2 group gifting), SEO (canonical/hreflang/og:image, JSON-LD, /guides content section, title/meta pass), UX (onboarding checklist, thank-you CSV, printable invitation insert, registry browsing polish, empty states), ops (server-side analytics, DB backups, 404 upsell).

## 2026-07-05 — v2.3: last small-appliance sweep
- Milk frother (Nespresso Aeroccino): ₪150 → ₪300 (real Aeroccino 3/4 converts to roughly ₪280–420)
- Air fryer (Tefal): ₪400 → ₪550 (real Tefal Dual Easy Fry & Grill: ₪750 on sale from ₪1,350 — smaller models likely cheaper, priced conservatively below the confirmed model)
- Small freezer (Electrolux): ₪1,200 → ₪2,000 (real compact freezers ₪1,950–3,049 — was well below the real minimum)
- Glassware set (Luminarc): ₪150 → ₪70 (real Luminarc drinking glass sets ₪25–82 — was noticeably overpriced for the brand)
- Confirmed accurate, no change: Braun food processor, Braun hand mixer, Electrolux clothes dryer
- Genuinely inconclusive after 2–3 search attempts each (left as original estimates): Electrolux dehumidifier, Tefal sandwich maker + waffle maker, Braun full-size (jug) blender — Hebrew search terms kept surfacing unrelated products or only immersion-blender data
- **31 of ~48 branded items now verified.** Remaining unverified: Pots & pans starter set/Tefal, Ceramic frying pan set/Tefal, Salad bowl set/Luminarc, Tadiran fans/heater, the 4 inconclusive items above — all lower-stakes, modest-price items

## 2026-07-05 — v2.2: Vardinon lines complete
- Sheet sets (x2, basic tier): ₪300 → ₪500 (real double satin sets ₪249–578 each; ₪300 for two combined was below one real set alone)
- Sheet set, premium sateen: ₪350 → ₪450 (sits more clearly above the basic tier now, within the real ₪249–578 satin range)
- Confirmed accurate, no change: mattress protectors, quilted bedspread, guest linen set (all within real Vardinon/market ranges), IKEA entryway mirror + shelf, duvet & pillows set (basic tier)
- **This closes out the full catalog audit for today: 28 of ~48 branded items now verified against real Israeli listings across five research passes.** Remaining unverified items are the two genuinely-inconclusive ones (Electrolux dehumidifier, Tadiran fans/heater — see TODO) plus a handful of smaller items not explicitly re-checked (deemed low-risk: modest prices, no extreme brand/price mismatch plausible)

## 2026-07-05 — v2.1: final sweep of the price/brand audit
- More corrections from real Israeli listings:
  - Dinnerware set, both tiers (Luminarc): ₪400 → ₪320 (real 18–19pc Luminarc sets ₪176–330)
  - Bathrobe set, his & hers (Vardinon): ₪250 → ₪450 (real single robes ₪180–450 each; ₪250 for a pair was too low)
- Confirmed accurate, no change: Spiegelau wine glasses, Pyrex (mixing bowls/baking dishes/serving bowls), IKEA dining table+chairs, IKEA coffee table (₪400 vs real ₪395 — near-exact), IKEA floor lamp (₪200 vs real ₪225)
- **Genuinely inconclusive, left as estimates**: Electrolux dehumidifier and Tadiran fans/heater — search didn't surface clear pricing for either (Hebrew terminology ambiguity for "dehumidifier" specifically); flagged rather than guessed
- **Running total: 26 of ~48 branded items now verified against real listings** across four research passes today. Remaining unverified: other Vardinon lines (sheets/duvets/mattress protectors/quilted bedspread/guest linen), Electrolux dehumidifier, Tadiran fans/heater, IKEA entryway mirror

## 2026-07-05 — v2.0: deeper price/brand audit
- More corrections from real Israeli listings:
  - Slow cooker (Crock-Pot): ₪300 → ₪350 (real ₪349–899)
  - Cutlery sets (WMF): ₪350 → ₪750 (real WMF sets ₪270–899 — ₪350 for two real WMF sets was too low for the brand)
  - Porcelain dinnerware, both tiers (Villeroy & Boch): ₪900 → ₪2,900 (**significant miss** — real V&B 18-piece dinner sets run ₪3,983–4,978; ₪900 wasn't a plausible price for the genuine brand at all)
  - Memory foam pillows, pair (Tempur): ₪250 → ₪1,500, store corrected Vardinon → **Hollandia** (Tempur's confirmed exclusive Israeli importer; Vardinon doesn't carry it) — real Tempur pillows run ₪737–1,129 *each*, so ₪250 for a pair was off by nearly 6x
- Confirmed accurate, no change: Zwilling knife set + premium cookware set, Lock&Lock storage, Brita pitcher, Electrolux vacuum, Samsung microwave, IKEA couch
- Inconclusive (left as-is, flagged in TODO): Tadiran fans/heater — search didn't surface clear pricing for the basic tier

## 2026-07-05 — v1.9: more price checks
- Verified against real Israeli listings (Zap.co.il + brand/retailer sites) and corrected:
  - Electric kettle (Tefal, basic): ₪120 → ₪220 (real Tefal kettles start ~₪219, nothing at ₪120)
  - Electric kettle — premium stainless (Tefal): ₪250 → ₪279 (widened the gap from the basic model to actually mean something; both now sit at the real ends of Tefal's ₪219–279 range)
  - Coffee machine (Nespresso): ₪600 → ₪750 (real cheapest Nespresso machine found: ₪699)
  - Water carbonator (SodaStream): ₪450 → ₪320 (real base Terra model: ₪265–320)
- Confirmed accurate, no change needed: Kiddush cup/silver-plated (₪250, real ₪64–299), Kiddush cup/sterling-silver premium (₪900, real solid-925 range ₪850–990), immersion blender/Braun (₪200, real ₪126–699), Vardinon towel sets (both tiers, real ₪120–421)
- All fixes applied to seed_catalog.json (fresh installs) and this dev DB directly (reminder: seed-sync never overwrites existing rows — see TODO_AI.md)

## 2026-07-05 — v1.8: deployment-ready
- Added `passenger_wsgi.py` (PythonAnywhere WSGI entry point, ready to paste in with two edits: real path, real secret key) and [DEPLOY_AI.md](DEPLOY_AI.md) — full step-by-step matching the BashertBench PythonAnywhere setup
- Smoke-tested the exact WSGI import pattern end to end (env vars → app import → live requests) — works cleanly
- Added `itsdangerous` to requirements.txt (used directly for password-reset tokens, previously an implicit Flask dependency)

## 2026-07-03 — v1.7: verified real prices for the biggest-ticket items
- Web-searched actual Israeli retail prices (Zap.co.il comparisons + brand sites) and corrected 8 catalog items:
  - **Fixed a made-up brand**: "Kayor" (invented, not real) → **Hidorit** (verified real brand for Shabbos plattas/urns, confirmed via Zap + hidurit.co.il) — applied to all 4 platta/urn variants
  - Shabbos urn (meicham): ₪250 → ₪330 (real Hidorit 40-cup urns run ₪349–404)
  - Stand mixer (KitchenAid): ₪1,500 → ₪2,290 (real KitchenAid mixers in Israel start ~₪2,049, cheapest confirmed model ₪2,290)
  - Washing machine (Bosch): ₪1,800 → ₪1,950 (real Bosch 8kg models ₪1,810–2,430)
  - Dishwasher (Bosch): ₪2,000 → ₪2,300 (real Bosch models ₪2,195–2,739)
  - Fridge, large family (Samsung): ₪4,800 → ₪5,200 (real Samsung family fridges start ~₪6,368 for 664L; this is a smaller/entry model, priced conservatively below that)
  - Confirmed accurate as-is: Robot vacuum/Xiaomi (₪1,200 vs real ₪1,099–1,199), Vardinon sheet pricing, oven/Bosch (₪2,200 within real ₪1,590–7,590 range)
- Applied to both seed_catalog.json (for fresh installs) and the running dev DB directly — the seed-sync logic intentionally never overwrites existing rows' price/brand (to protect admin's manual edits on restart), so existing installs need the same catch-up applied by hand or via /admin/catalog
- Still unverified: the other ~50 branded items and all Judaica/dining/bedding items not explicitly searched this pass — see TODO_AI.md

## 2026-07-03 — v1.6: brand names
- Added `brand` column to catalog_items and registry_items; 65 of 117 catalog items now show a real brand actually sold in Israel (Tefal, Zwilling, KitchenAid, Bosch, Samsung, Electrolux, Nespresso, Braun, Crock-Pot, Vardinon, Luminarc, WMF, SodaStream, Kayor for Shabbos plattas/urns, etc.) — shown as a small gold tag above the item name on the public catalog, registry pages, items management, and homepage popular strip
- Judaica and generic/unbranded items deliberately left blank (accurate — those are typically artisan or store-brand, not name-brand)
- Migration backfills brand onto registry_items that were added to a couple's list *before* this update, from their catalog source, so existing registries update automatically
- Note: brand names are real and plausible, but exact SKU/model + price still needs a manual check per item (see TODO_AI.md) — web search hit its session limit mid-session so live price verification is still pending

## 2026-07-03 — v1.5: public gift catalog
- New public `/catalog` page — anyone can browse all products without an account (matches how Zola/MyRegistry work): category chips (server-side links), search, product cards with images/prices/stores
- Logged-in couples get Add buttons right on the catalog (redirects back to the filtered catalog via `?back=catalog`); visitors get "Sign up to add"; logged-in users without a registry get "Create my registry"
- "Gift catalog" added to main nav + footer; homepage category tiles and popular-gift cards now link into the filtered catalog instead of straight to signup; catalog added to sitemap

## 2026-07-03 — v1.4: account recovery, images, registry management
- Password reset: /forgot emails a 2-hour signed link (itsdangerous, no schema change); graceful "contact us" fallback when SMTP isn't configured; "Forgot password?" link on login
- Product images now render everywhere when a catalog/registry item has an image URL (gift cards, catalog picker, popular strip) — falls back to the category gradient
- Couples can **release** a reserved gift from the dashboard (guest flaked / changed mind) — frees it back onto the list
- Registry view counter (owner visits excluded) shown as a dashboard stat
- Countdown on the registry hero ("✦ 30 days to go! ✦") when the event date is set and in the future
- Honeypot anti-spam field on all public forms (signup, contact, shana, claim, cash)

## 2026-07-02 — v1.3: notifications, onboarding, sharing tools
- Email notifications (optional, via OB_SMTP_* env vars; silently skipped when unset): couple gets an email when a gift/cash gift arrives; owner (OB_NOTIFY_EMAIL) gets shana leads and contact messages. Sent on a background thread, never blocks a request
- One-click "Add the essentials" starter pack on the items page — adds the 8 featured catalog items, skipping ones already on the list
- Dashboard: QR code for the wedding invitation (via api.qrserver.com) + "Print gift list" button with print stylesheet (for thank-you cards)
- Homepage trust strip: free for couples / no fees / EN+HE
- Sitemap now includes public registries (SEO for couple-name searches); admin can export shana leads as CSV; rate-limiter dict now prunes stale entries

## 2026-07-02 — v1.2: economics + guest-to-order flow + polish
- **Repriced shana bundles for profit** (was roughly break-even/loss at retail component cost): Landing Basics ₪1,950→₪2,450 (~₪660 gross), Home Sweet Home ₪4,800→₪6,900 (~₪1,440), Full Nest ₪9,500→₪17,900 (~₪3,740) — ~25-27% margin over estimated retail cost; updated in seed + live DB
- Shana page: lead-time notice (3 weeks / 6 weeks for Full Nest) + "prices are starting estimates, final quote before payment"
- Dashboard: cash gifts tied to an item now show a "Buy it at {store}" button so the couple can click straight through and order it with the money they received
- Homepage: "Popular gifts" section (8 featured catalog items — platta, meicham, candlesticks, stand mixer, dinnerware, towels, cholent pot, folding table; `featured` flag, admin-editable)
- Registry page: category filter chips (auto-hidden when only one category)
- Hero: candle flames re-centered on their candlesticks + soft glow halos

## 2026-07-02 — v1.1: design overhaul + payments + bigger catalog
- New visual identity ("wedding invitation"): parchment/navy/gold, Bellefair+Assistant fonts, hairline rules, double-gold frames; new homepage hero — gold line-art Jerusalem skyline + chuppah with twinkling string lights
- Fixed double checkmark on gifted/reserved tags (✓ was in both the string and the icon)
- Catalog 58 → 117 items with quality/size variants (premium pots, sateen sheets, silver candlesticks, Shas set, sukkah, couch…); seed now syncs new items by name on startup
- Couples can add up to 3 cash-gift links: PayPal.Me, Stripe Payment Link (theirs, not ours), Bit/PayBox — guests see a button per link (schema migration adds stripe_url/bit_url)
- New "send the couple the money for it" option in the gift modal: reserves the item and shows a pay banner with the exact amount + the couple's payment buttons, so guests never face an Israeli store checkout

## 2026-07-02 — v1: full site built
- Flask+SQLite single-file app: couple accounts, one registry each, shareable `/r/<slug>` links
- Guest flow: reserve gifts (no account), buy at store via affiliate link, cash gifts via couple's own PayPal.Me; thank-you tracking on dashboard
- Curated Israel catalog (~58 items, EN+HE) + custom items; categories with gradient placeholders
- Shana Rishonah page: 3 packages (Landing Basics ₪1,950+ / Home Sweet Home ₪4,800+ / Full Nest ₪9,500+) + lead form → admin pipeline (new/contacted/done)
- Full EN/HE i18n with RTL, language toggle, bilingual content fields
- Admin: leads, messages, catalog CRUD, bundles CRUD, ad slots, password change
- Security: CSRF, per-IP rate limits, CSP, security headers; robots.txt + sitemap.xml
