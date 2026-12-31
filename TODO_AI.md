# TODO

## Scheduled run 3 (2026-12-31)
- [ ] Owner: Reload (migrations 84 and 85 run on start). Deploy it together with runs 1 and 2.
- [ ] Owner: the times on an order's page and in `concierge.csv` are Israel's now. They were UTC, two or three hours behind, so an order from before looks two or three hours later than you remember it.
- [ ] Owner, if you think couples should be reminded more often than once in four weeks of a gift to confirm or a thank-you note to write: it's `DIGEST_SAME` in app.py.
- [ ] Fluent Hebrew read: `digest_intro_wait*`, `digest_subj_wait_many`, `digest_off`, `digest_hint`, `digest_days_one`, `digest_days_two`.
- [ ] Owner: the public preview (`tools/export_static.py`) is not regenerated.

## Scheduled run 2 (2026-12-31)
- [ ] Owner: no migration of its own, just Reload. Deploy it together with run 1.
- [ ] Owner, if you know somebody who uses a screen reader (VoiceOver on an iPhone will do): let them mark a gift as arrived on the overview and copy the address on a guest's page. This was read out of Chromium, not tried on a real one.
- [ ] Owner: the public preview (`tools/export_static.py`) is not regenerated.

## Scheduled run 1 (2026-12-31)
- [ ] Owner: Reload (migration 83 runs on start). Deploy it together with the calendar and the outside review.
- [ ] Owner, if there are pages for friends already: look for an amount that's a hundred times too high. A comma ("36,50") was read as 3,650 until now.
- [ ] Owner, on a real iPhone: copy an email address and a phone number out of a WhatsApp chat or a contact, and paste them into the sign-up form and an order. This was tried in Chromium.
- [ ] Owner, on an Android phone: open a registry, choose "Translate" in Chrome's menu, French for example, and reserve a gift. The names and the address should stay as they are.
- [ ] Owner: the public preview (`tools/export_static.py`) is not regenerated.

## Three points from an outside review (2026-12-31)
- [ ] Owner: Reload (migration 82 runs on start).
- [ ] Fluent Hebrew read: `cal_buy_title`, `cal_buy_desc`.
- [ ] Owner, in /admin/outbox: "dropped" is a reminder that wasn't sent because its gift was no longer reserved. Nothing to do about it.

## In the guest's own calendar (2026-12-30)
- [ ] Fluent Hebrew read: `cal_*`, and the names and notes of the havdalah candle and the travel adapter.
- [ ] Owner, on a real iPhone and an Android phone: reserve a gift, press "iPhone / Outlook" and "Google Calendar" on its page, and see that the event lands on the right day with its reminder.
- [ ] Owner decision, legal text: the privacy page doesn't mention the Google Calendar link. It sends the couple's names and the gift's name to Google, and only when a guest presses it.

## Scheduled run 2 (2026-12-30)
- [ ] Owner: no migration, just Reload. **Deploy this one soon if you write to guests on WhatsApp from an order**: until now a number without its country could open a chat with somebody else.
- [ ] Owner, if you already did that: in the order's history look for "WhatsApp opened" on guests whose number has no + in front, and see in WhatsApp who it went to.
- [ ] Owner, if you or a couple downloaded the account's data (JSON) since the 29th: don't pass that file on. It can open guests' gift pages.
- [ ] Owner, on a real phone held sideways: open the menu on the homepage and scroll it to its end.
- [ ] Fluent Hebrew read: `basket_out`, `basket_in`, `conc_f_phone_hint`.
- [ ] Owner: the public preview (`tools/export_static.py`) is not regenerated.

## Scheduled run 1 (2026-12-30)
- [ ] Owner: no migration, just Reload. Deploy it together with the runs of 2026-12-29: run 4 of that day made the catalog wider than a phone, and this one puts it right.
- [ ] Owner, on a phone: turn on dark mode for websites (Samsung Internet: Menu, Dark mode; Chrome: Settings, Theme) and see that the menu button is there. If you know somebody with an old filtered phone or an iPad from
      before 2015, open a registry on it once and reserve a gift: this was imitated on a computer.
- [ ] Owner: "Seen n times" goes up more slowly from now on. It counts people and not programs; what was counted before stays in the number.
- [ ] Owner: the public preview (`tools/export_static.py`) is not regenerated.

## Scheduled run 5 (2026-12-29)
- [ ] Owner: Reload (migration 81 runs on start). If the site is already live, **deploy this one soon**: until now an order placed through us didn't say which colour, size or model the couple asked for.
- [ ] Owner, if you've already ordered gifts for guests: compare the open orders with "They'd like:" on the couple's registry. After the Reload each order's page shows it.
- [ ] Owner, with a test registry: reserve a gift as a guest, remove it as the couple, and answer "No, tell them" on the overview. The guest gets one email.
- [ ] Fluent Hebrew read: `holds_*`, `changed_*`, `removed_held`, `edit_held`, `guest_changed`, `mail_guest_want*`, `mail_gift_changed_*`, `mail_guest_released_many_*`, `account_delete_held*`.
- [ ] Owner: the public preview (`tools/export_static.py`) is not regenerated.

## Scheduled run 4 (2026-12-29)
- [ ] Owner: Reload (migration 80 runs on start). Deploy it together with runs 1 to 3.
- [ ] Owner, with an account that has two registries: open the settings of one, switch to the other in a second tab, then change the delivery address in the first tab and save. It should be on the first one.
- [ ] Owner: print the Hebrew checklist (`/checklist?lang=he`) and the card for the invitation once, on real paper.
- [ ] Fluent Hebrew read: `reg_not_yours`, `digest_open`.
- [ ] Owner: the public preview (`tools/export_static.py`) is not regenerated.

## Scheduled run 3 (2026-12-29)
- [ ] Owner: no migration, just Reload. Deploy it together with runs 1 and 2.
- [ ] Owner, with a second phone: open the settings of one registry on both, change the address on one and save, then the message on the other and save. Both changes should be there.
- [ ] Owner: check that `OB_TRUST_PROXY=1` is in instance/ob.env on the server (setup-server writes it). Without it all visitors seem to come from one address, and the limits count them together.
- [ ] Fluent Hebrew read: `both_kept`, `both_over`, `mail_slip`, `mail_slip_fix`.
- [ ] Owner: the public preview (`tools/export_static.py`) is not regenerated.

## Scheduled run 2 (2026-12-29)
- [ ] Owner: Reload (migration 79 runs on start). Deploy it together with run 1.
- [ ] Owner, on a real phone: open a registry, press "Reserve this gift" and switch to airplane mode at once. Switch it off and reload, or go back: you should land on the gift's page, and the couple should
      have one gift, not two.
- [ ] Owner, on a phone with large letters (Settings, Display, text size): open the homepage and a registry once, and open the menu.
- [ ] Owner: the public preview (`tools/export_static.py`) is not regenerated.

## Scheduled run 1 (2026-12-29)
- [ ] Owner: Reload (migration 78 runs on start). If the site is already live, **deploy this one soon**: a guest who gave a gift, pressed Back and gave another was shown the first one again, and the second
      was never recorded.
- [ ] Owner, on a real iPhone and an Android phone: reserve a gift, press Back, reserve another, and see that both are on the overview.
- [ ] Owner: open More, Emails, "See what the emails look like" once, for the emails in their new look, then send yourself the test email from Setup.
- [ ] Owner: the public preview (`tools/export_static.py`) is not regenerated; the next time it is, it has the new icon and drawings.
- [ ] Fluent Hebrew read: `mail_btn_address`, `mail_btn_add_more`, `mail_order_paid_body`.

## Scheduled run 5 (2026-12-28)
- [ ] Owner: no migration, just Reload. The public preview (`tools/export_static.py`) is not regenerated; the next time it is, it has the new budget pages.
- [ ] Owner: if you mistyped a store's order number, correct it in the last step of the packet. It changes for the other gifts of that order too (untick what isn't in it).
- [ ] Fluent Hebrew read: `claim_confirmed_many*`.

## Scheduled run 4 (2026-12-28)
- [ ] Owner: Reload (migration 77 runs on start).
- [ ] Owner: when several gifts of one order come from the same store, order them in one cart. The packet lists them, and one order number marks them all. Untick what you left out: the couple is emailed about
      every gift that's ticked.
- [ ] Fluent Hebrew read: `mail_order_sent*`, `dash_order_made_many`, `dash_order_eta_many`, `conc_upd_ordered_many_*`, `conc_upd_delivered*_many_*`.
- [x] On the couple's overview, "It arrived" for all the gifts someone gave together (2026-12-28).
- [ ] A fluent Hebrew read of the `dear_*`, `basket_deliv`, `basket_same_*`, `check_dear` and `arr_*` strings.

## Scheduled run 3 (2026-12-28)
- [ ] Owner: no migration, just Reload.
- [ ] Fluent Hebrew read: `thanks_note_many*`, `thanks_already`, `dash_thank_item_all`, `dash_after_thanks*`, `digest_thank*`.
- [x] Not joined into one thank-you note: a basket where the guest buys some gifts and we order the others (built in run 4, for baskets sent from then on).

## Scheduled run 2 (2026-12-28)
- [ ] Owner: Reload (migration 76 runs on start).
- [ ] Owner, on a real phone: join a page for friends, close the browser completely, and open the link from WhatsApp again. It should open on your part, not on the form to join.
- [ ] Fluent Hebrew read: `tog_asked`, `tog_asked_mine`, `tog_err_name`, `mail_pool_news_body`.
- [x] Idea: one "it's on its way" email to the couple for a set (built in run 4). (One thank-you note for a set: built in run 3.)

## The everyday things (2026-12-28)
- [ ] Owner: after a deploy, Reload (no migration; the new products come in by themselves). The mixer's picture too.
- [ ] Still not in the catalog: a sugar bowl (IKEA Israel lists no UPPLAGA one now), a first-aid kit (ACE has one, but its page asks programs not to read it), a sheitel stand, a baby monitor (Bug's QLiq PROBABY-M1 and Blaupunkt both out of stock, 2026-12-30), a megillah. Added 2026-12-30: a havdalah candle, a travel adapter.
- [ ] Stock isn't checked for the new products (`availability` unknown), only their prices. The suitcases were on sale (₪599) until 31.12.26; the catalog has the usual ₪699.
- [ ] Fluent Hebrew read: names and lines of the 52 products, the 14 `cmp_*` texts, "הדברים הקטנים".

## One card from all the friends (2026-12-28)
- [ ] Owner: after a deploy, Reload (migrations 74 and 75 run on start).
- [ ] Owner, on a real phone: open a page for friends with a Venmo link and check that Venmo opens with the amount filled in. If it doesn't, the link still opens the person's page.
- [ ] Fluent Hebrew read: `tog_words*`, `tog_eta`, `tog_tell`, `tog_msg_ordered*`, `tog_msg_arrived*`, `tog_and_friends`, `thanks_note_all`.

## Giving with friends, better (2026-12-28)
- [ ] Owner: after a deploy, Reload (migration 74 runs on start). The existing `daily` task sends the new emails.
- [ ] Owner: read `mail_pool_news/by/over_body` and the changed `privacy_tog_b` once, and the guide `giving-a-gift-as-a-group`.
- [ ] Fluent Hebrew read: the `tog_*` and `mail_pool_*` strings of 2026-12-28, `guide_cta_together`, and the new guide.

## Scheduled run 1 (2026-12-28)
- [ ] Owner: no migration, just Reload.
- [ ] Owner: if a guest pressed "I've paid" and the couple cancelled that gift before this update, the order shows as cancelled. Look at your PayPal for the money and write to the guest.
- [ ] Owner: when you save a store's order number, type what the store charged too, and `/admin/money` is right without going back to it. What the guest paid is taken from the PayPal.me link when
      you mark the order as paid. If they paid another amount, correct it under "Money" on the order.
- [ ] Fluent Hebrew read: `conc_paid_changed`, `claim_order_said`, `conc_pay_asks`, `conc_mail_asks`, `nudge_none_*`, `nudge_draft_*`.

## Scheduled run 5 (2026-12-27)
- [ ] Owner: no migration, just Reload. If the site is already live with email set up, **deploy this one soon**: on PythonAnywhere emails may be going out only with the
      daily task (it runs no threads in web apps). After the Reload, open `/admin/outbox`: what was waiting goes out as pages are opened, ten at a time, old reminders too.
- [ ] Owner, on the live site: reserve a gift with your own email address and see that the email comes within a minute. The test email in Setup doesn't show this, it's sent another way.
- [ ] The `send-mail` scheduled task isn't needed any more if you have it; `daily` is.

## Scheduled run 4 (2026-12-27)
- [ ] Owner: no migration, just Reload. The public preview (`tools/export_static.py`) is not regenerated.
- [ ] Fluent Hebrew read: `paste_page_sub`, `paste_more`, `conc_reg_dest_none`, `conc_mail_where_none`, `conc_many_where_none`, `next_address_*`.
- [ ] Owner, for the catalog: "platta", "becher", "pots", "couch" and "wine glasses" each have one that's been out of stock since the last check. The 26 that are unavailable in the seed catalog are worth
      another look at the store (`/admin/catalog`).

## Scheduled run 3 (2026-12-27)
- [ ] Owner: no migration, just Reload. The public preview (`tools/export_static.py`) is not regenerated.
- [x] Everyday things we didn't have: added 2026-12-28 except the few listed under "The everyday things".
- [ ] Fluent Hebrew read: `stay_in`, `stay_in_hint`, `mail_last_gift`, and the Hebrew words in `ob_search.WORDS` (what else do people call these things?).

## Scheduled run 2 (2026-12-27)
- [ ] Owner: no migration, just Reload. The public preview (`tools/export_static.py`) is not regenerated.
- [ ] Fluent Hebrew read: the names in `_CITY_EN` and `_CITY_HE` (`ob_packet.py`), and whether English pages should say "Yerushalayim" or "Jerusalem" for a couple
      that typed ירושלים (now "Yerushalayim").

## What brings in orders and couples (2026-12-27)
- [ ] Owner: after a deploy, Reload (migration 73 runs on start). The existing `daily` task sends the new reminders and emails; nothing to schedule.
- [ ] Owner: open More, Your links, and make one for the first person who sends couples. If they're to get something for it, agree on that with them: the site only counts.
- [ ] Owner: read the new privacy paragraph (`privacy_from_b`) and the three emails (`nudge_*_body`) once.
- [ ] Fluent Hebrew read: `nudge_*`, `privacy_from_*`, `err_405_*`, `item_give_*`, `digest_hint_new`.

## Ordering for a guest, quicker (2026-12-27)
- [ ] Owner: after a deploy, Reload (migration 72 runs on start).
- [ ] Owner, to let guests pay right away: put `OB_CONCIERGE_PAY_NOW=1500` (the most shekels an order may come to) and `OB_CONCIERGE_PAYPALME` in instance/ob.env, then Reload.
      It's off until then. The risk: if a store's price went up since the last check (a month at most), you ask the guest for the difference or give the money back.
- [ ] Owner: read `conc_promise_now`, `conc_f_need_hint` and `mail_order_paid_body` once: they say what guests and couples are promised.
- [ ] Fluent Hebrew read: `conc_promise_now`, `conc_many_promise_now`, `conc_thanks_pay`, `conc_paid_*`, `conc_f_need*`, `conc_err_need`, `conc_need_*`, `conc_more_about`, `conc_again*`,
      `mail_order_paid_*`, `mine_change`.

## Giving with friends, a gift that's gone (2026-12-27)
- [ ] Fluent Hebrew read: `tog_no_pay`, `tog_back`, `tog_give_back`.

## Scheduled run (2026-12-27)
- [ ] Owner: no migration, just Reload. The existing `daily` task now also deletes what the privacy page gives a last day (`forget-old`).
- [ ] Owner: before 2026-12-27 the "price changed" email for one gift to several homes had too low a total (the page the guest answers on was right). If you sent one, check it.
- [ ] Fluent Hebrew read: `homes_n`, `homes_remove*`, `homes_off_done`, `homes_one`, `homes_some`, `conc_one_*`, `conc_track_total_all_two`, `dates_hd_hint`, `dates_err_hd*`.

## Fewer doors (2026-12-26)
- [ ] Fluent Hebrew read: `ck_title/meta/sub/fill/cost_h`, `setup_faq_*`, `ideas_sub/title/meta/season_h`, `hx_give_t`, `hx_send_b_us`, `footer_couples/guests`.

## Several homes, remembering a simcha, Setup (2026-12-26)
- [ ] Owner: decide the fee for each further home (now 20 shekels, or 8% if that's more: `OB_CONCIERGE_FEE_HOME`).
- [ ] Owner: after a deploy, Reload (migration 71 runs on start), then open More, Setup and go through what it says.
- [ ] Fluent Hebrew read: `homes_*`, `dates_*`, `mail_dates_*`, `privacy_dates_*`, and the new lines in `tools/demo_index.html`.

## Running the site with someone, giving with friends (2026-12-26)
- [ ] Owner: to let someone help, open More, People on the admin side, make a link and send it to them.
- [ ] Owner, on the live site: check that a PayPal.me link on a page for friends opens with the amount filled in.
- [ ] Fluent Hebrew read: `tog_*`, `mail_pool_*`, `privacy_tog_*`, and the new line in `tools/demo_index.html`.

## Gift sets, the shop by type, keilim (2026-12-25)
- [ ] Owner: after a deploy, Reload (migration 68 runs on start).
- [ ] Fluent Hebrew read: `sets_*`, `mail_other_set*`, `keilim_*`, `type_*`, `how_couples_b`, `how_guests_b`, `how_buy_*`, `how_cash_*`, the names in `ob_sets.py` and
      `ob_types.py`.
- [ ] Owner: the fee of a gift set is one per set (8%, at least 35 shekels), not one per gift. Change it in `set_order` / `_concierge_figures` if you'd rather.

## Easier for guests, something else (2026-12-25)
- [ ] Owner: after a deploy, Reload (migration 67 runs on start).
- [ ] Fluent Hebrew read: `look_*`, `looking_*`, `mail_looking*`, `mail_here*`, `else_*`, `mail_other_order*`, `dash_other`, `pref_no_else*`,
      `basket_all_*`, `basket_how`, `basket_not_ours`, `reg_taken_h`, `check_now*`, `check_plenty`, `check_rooms_ok`, `thanks_sub`.

## Easier to use (2026-12-25)
- [ ] Fluent Hebrew read: `add_*`, `cmenu_settings/mine/send/paper/insert`, `start_h`, `reg_bar*`, `rform_now_*`, `rform_words`, `pay_way_*`, `vis_now_*`,
      `gift_about`, `next_gifts_*`.

## Ordering for a guest who got stuck, family offline, the couple's menu (2026-12-24)
- [ ] Owner: after a deploy, Reload (migration 66 runs on start).
- [ ] Fluent Hebrew read: `order_instead_*`, `order_ours_h`, `mail_order_instead*`, `told_*`, `paper_*`, `cmenu_*`, `mine_show*`, `acct_*`,
      `mail_new_email_*`, `mail_email_changed_*`, `mail_pw_changed_*`.

## The preview's example couple (2026-12-24)
- [ ] Fluent Hebrew read: the texts in `tools/demo_index.html`, `tools/demo.js` and `BAR` in `tools/export_static.py`.
- [ ] Re-run `tools/export_static.py` before a push that changes pages: the wedding date and the order dates are counted from the day of export.

## v13: questions, thank-you notes, budget helper (2026-12-24)
- [x] Re-run `tools/export_static.py` when v13 is pushed (done 2026-12-24, with the third way to give).
- [ ] Owner: after a deploy, Reload (migrations 61 to 65 run on start).
- [ ] Fluent Hebrew read: `ask_*`, `asks_*`, `thanks_put*`, `thanks_got_h`, `fit_*`, `mail_ask*`, `mail_answered*`, `mail_thanked*`, `digest_asked*`, `claim_order_*`.
- [x] "Have OurBayis order it" in the basket too (2026-12-24, migration 63).
- [x] Re-run `tools/export_static.py` for the basket orders (done 2026-12-24).
- [ ] Fluent Hebrew read: `border_*`, `conc_many_*`, `conc_rest_*`, `conc_track_with`, `conc_track_total_all`, `claim_order_note`, `claim_order_next`.
- [x] Re-run `tools/export_static.py` for the couple's own orders (done 2026-12-24).
- [ ] Fluent Hebrew read: `left_order*`, `left_ordering_h`, `conc_box_b`, `send_or_self`, `how_order_*`, `conc_track_price_q_many`, `conc_upd_delivered_own_body`.

## v12: own link, giving together, picks, receipts (2026-12-24)
- [x] Re-run `tools/export_static.py` (2026-12-24): the public preview shows v12.
- [ ] Owner: after a deploy, Reload (migration 60 runs on start).
- [ ] Fluent Hebrew read: `link_*`, `names_*`, `split_*`, `picks_*`, `papers_*`, `digest_warranty`.

## v11: swap a gift, what's left to buy (2026-12-24)
- [x] Re-run `tools/export_static.py` (2026-12-24): the public preview shows v11.
- [ ] Fluent Hebrew read: `swap_*`, `left_*`, `soldout_*`, `packs_*`, `item_facts_*`, `digest_soldout*`.

## v10: giving a gift, running a registry (2026-12-24)
- [x] Re-run `tools/export_static.py` (2026-12-24): the public preview shows v10.
- [ ] Owner: open one real paypal.me link with an amount (shekels and dollars) and check PayPal shows that amount. Rand amounts
      are left out of the link (PayPal has no rand; its currency list couldn't be opened from the scheduled run to confirm).
- [ ] Fluent Hebrew read: `about_*`, `how_status_*`, `yours_*`, `dash_queue_*`, `privacy_cookies_b`.

## v9: planning tools, a couple's cards (2026-12-24)
- [ ] Native Hebrew read of `card_*_thanks`, `card_*_share`, `share_pic_*`, `ck_later`.
- [ ] After a deploy: scan the QR code on a printed registry picture once with a phone.

## v8: search, cards, browsing pages (2026-12-24)
- [x] Re-run `tools/export_static.py` (2026-12-24): the public preview shows v8.
- [ ] Native Hebrew read of the `card_*`, `search_*`, `guides_t_*` and `cmp_find*` strings.
- [x] Host the Heebo font ourselves (2026-12-27: `static/fonts`).

## US transfers (2026-12-21)
- [ ] Owner: join the Wise and Remitly affiliate programmes, then add a rule for wise.com and remitly.com in the admin's
  affiliate rules. Until then the links work but earn nothing.

## v7: picks, catalog, home page (2026-12-21)
- [x] Re-run `tools/export_static.py` (2026-12-21), so the public preview shows the new home page and catalog.
- [x] Removed the stylesheet rules for the homepage sections taken out (scheduled run, 2026-12-22: 95 rules, about 9KB).

## Registry v6 (2026-12-21)
- [ ] Owner: after deploying, press Reload (migrations 55-56 run on start). The daily `backup` task covers rollback.
- [x] Public preview in docs/ regenerated after the merge (2026-12-21).
- [ ] Optional: a cover for a bris or a new baby, if couples ask (add it in tools/make_covers.py and ob_covers.py).

## Scheduled runs (branch `auto-improve`)
- [ ] Owner: review the open PR "Ongoing improvements (scheduled)" and merge it when you're happy; each run adds its
      section to the PR description and a dated entry to CHANGELOG_AI.md. The first PR (runs up to 2026-12-21) is
      merged; the 2026-12-22 runs are in a new one. After merging and deploying, press Reload: migration 58 (from run 4)
      runs on start and clears "₪0" from money gifts that had no price. Then re-run
      `tools/export_static.py` so docs/ picks up the smaller stylesheet and the Hebrew notes. (Run 5 adds no migration.)
- [ ] Owner, 2026-12-23 run: no migration, just Reload. If OB_SECRET_KEY is set only in the WSGI file, put the same value
      in instance/ob.env too: the reminder emails now carry links signed with it.
- [ ] Owner, 2026-12-23 runs 2 to 5: no migration, just Reload.
- [ ] Owner, 2026-12-24 run 1: Reload (migration 59 runs on start). The existing `daily` task sends the new "your reservation is
      about to run out" email by itself.
- [x] Owner, 2026-12-24 run 2: no migration, just Reload. The public preview was regenerated with v11 and v12.
- [ ] Owner, 2026-12-24 run 3: Reload (migration 62 runs on start). Deploy it together with v12 if v12 isn't live yet: without it a sent basket
      still shows the gifts that are wanted more than once. The public preview (`tools/export_static.py`) is not regenerated.
- [ ] Owner, 2026-12-24 run 4: no migration, just Reload. The privacy page's sentence about what stays on the guest's device now also names orders and
      questions: please read it once. The public preview (`tools/export_static.py`) is not regenerated.
- [ ] Owner, 2026-12-24 run 5: no migration, just Reload. The public preview (`tools/export_static.py`) is not regenerated.
- [x] Owner agreed (2026-12-25): a couple can't cancel, from their dashboard, a gift that a guest already paid you for; they're sent to the contact form.
- [ ] Owner, 2026-12-25 (until when to pay): Reload (migration 69 runs on start). The existing `daily` task does the cancelling. **Mark an order "paid" as soon as the
      money comes in**: one that isn't marked is cancelled after the date in its quote, and the guest is told. The to-do list warns you two days before.
      Orders quoted before this keep no date; send the quote again to give them one. The sentence about it in the terms draft: please read it.
- [ ] Native Hebrew read of `conc_pay_by*`, `conc_unpaid_*` and the end of `terms_conc_b`.
- [ ] Owner: when a guest agrees to a new price after your quote, or you change a quoted request's price or delivery, it goes back to "new" and needs a new
      quote with a new payment link. The old link still works for whoever kept the email, so deactivate it in your payment account if you can.
- [ ] Native Hebrew read of the `gfind_*` strings (the "Find your gift" page and its email), `guest_expired_*`,
      `guest_again_*`, `bpage_over_*` and `mail_guest_again_body`; from run 3 `dash_unconfirm*`, `claim_unconfirmed_*`,
      `mail_guest_unconfirmed_*`, `dash_over_note`, `mail_reported_twice` and `mail_guest_many_again_body`;
      from run 4 the `csv_*` strings (headers of the gifts file), `contact_empty`, `contact_email_bad` and `contact_done_noemail`;
      from run 5 `address_*`, `mail_address_*` and `mail_guest_unconfirmed_*`;
      from 2026-12-24 `guest_longer_*`, `bpage_longer_*`, `mail_remind_longer` and `mail_hold_ending_*`;
      from run 2 `search_none_couple`, `search_too_short`, `cash_paypal_cur` and `card_*_chessed`;
      from run 3 `left_bought_*`, `left_done` and `papers_remove_confirm`;
      from run 4 `yours_order_tag`, `conc_track_price_yes_link`, `conc_track_asking`, `ask_closed`, `asks_gone` and `thanks_note_*`;
      from run 5 `dash_order_*`, `claim_order_off`, `claim_order_paid`, `mail_reserved_order*`, `mail_guest_order_*`, `mail_guest_unconfirmed_order`
      and `conc_track_taken*`.
- [ ] Owner, after merging run 4 of 2026-12-20: Hebrew number ranges in 30 catalog items were rewritten so they
      don't show reversed. A new database picks them up by itself; on an existing one run
      `manage.py seed-sync --fields model_he,notes_he,name_he` (dry run, check the diff), then add `--apply`.
      Gifts couples already added keep their copied text.

## Proposals from scheduled runs
- [ ] Owner decision (2026-12-31, run 2): couples paste a link into "Colour, size or model you want", and guests can read it but not press it. Proposal: make it a link, to the store alone and with your affiliate rules, as the gift's own link is.
      Guests would then have two links to buy from on one gift, and the second one isn't checked for price or stock, so it isn't built.
- [ ] Owner decision (2026-12-29, run 5): with "pay right away" on (`OB_CONCIERGE_PAY_NOW`), a guest gets the payment link at once also for a gift where the couple asked for a colour, size or model. Another size can cost more, or the store may not
      have that colour. Proposal: such an order waits for you, as one with a "needed by" date does. It changes what those guests are promised on the form, so it isn't built. It's off as long as pay right away is off.
- [x] The first half built 2026-12-27 (asked once more when it's paid for; a guest still can't type an address). Owner decision (2026-12-27, run 4): a couple that doesn't answer isn't asked for the address again. They get one email when the guest asks us to order, and it's their next step on
      their page; after that the order waits. Proposal: ask once more when the guest has paid ("Your gift is paid for, and we don't know where to send it"), and
      let the guest type an address if they know it. It changes who gives us the address and what guests are told, so it isn't built.
- [ ] Owner decision (2026-12-27, run 3), legal text: the privacy page says there is "one session cookie". With "Stay logged in" ticked, it stays up to 60 days after the last visit (the box
      itself says so). Suggested sentence after the first one in `privacy_cookies_b`: "It ends when you close the browser, or 60 days after your last visit if you asked to stay logged
      in." / "היא נמחקת כשסוגרים את הדפדפן, או 60 יום אחרי הביקור האחרון אם ביקשתם להישאר מחוברים."
- [x] Built 2026-12-27. Owner decision (2026-12-27, run 2): "Have us order it" doesn't ask by when the gift is needed, and for a bris or sheva brachos that's the first thing to know. Proposal: an
      optional date on the order form ("Is there a date it has to be there by?"), shown on the order and in the to-do list, with "We can't promise a date. If the store can't make
      it, we'll tell you before you pay." It changes what guests are told, so it isn't built.
- [ ] Owner decision (2026-12-27, run 2), legal text: the privacy page doesn't say that product pictures come straight from the stores' servers, so a store sees the address
      of whoever opens the page. One sentence would do. (Google no longer gets it: the font is ours now.)
- [x] Built 2026-12-25 (owner agreed). Owner decision (2026-12-24, run 5): an unpaid order has no end. The gift goes back on the registry after 30 days, but the request stays open and its payment
      link works until someone else takes the gift. Proposal: cancel a request that's unpaid when its 30 days are over, tell the guest, and say so in the quote
      email ("we hold it until 23 January"). It changes what guests are told, so it isn't built.
- [x] Owner decision (2026-12-23): guests can extend a reservation in its last 9 days, to 14 days from the day they press. Not a
      hold until the simcha: a guest who forgot would keep a gift from everyone else for months. The terms say so (still a draft).
- [x] Built in v13 (2026-12-24), to be confirmed by the owner: let couples with only a bank account or Zelle use chip-in and funds. Today both need a
      payment link (SPEC_TRANSFERS.md). The guest's private page already shows bank and Zelle details for a chip-in, so it's
      a small change (`_chip_amount_minor`, `items_fund`, `_chip_edit_state`, `_chip_in_for_save`, the card and window).
- [x] Owner decision (2026-12-22), legal text: the privacy page, the terms and the FAQ now also name Zelle and a transfer
      to the couple's own bank account. The terms are still a draft (`TERMS_REVIEWED = False`).

## Concierge order packet (2026-12-16)
- [ ] Owner: on the first real KSP order, check the packet's boxes match KSP's checkout (name split, street/number,
      apartment/floor, city list spelling) and add any city a guest typed that `ob_packet._CITIES` didn't know.
- [ ] Owner: before using the "with your affiliate tag" button for your own orders, check the program's terms allow it.
- [ ] Optional: set `OB_CONCIERGE_PAYPALME=<your PayPal.me name>` in instance/ob.env so quotes come with a ready
      payment link for the right amount.
- [ ] Owner: link requests (`/concierge/link`, round 11) come from stores you haven't priced: open the link, check
      the exact product and the delivery charge, set the real price on the request page, then quote. "Read the store's
      page" (2026-12-20) fills in the name, price, stock and picture for stores that allow it; KSP doesn't.
- [ ] After deploy, Reload (migrations 48-54 for the concierge are applied on start); the existing `daily` task now
      also emails you the concierge to-do list each morning (needs OB_BASE_URL). Keep
      OB_SECRET_KEY unchanged: guests' tracking links are signed with it. Set `OB_CONCIERGE_TO` or
      `OB_NOTIFY_EMAIL` so guests' replies to quotes reach you.

## Concierge delivery (2026-12-13)
- [ ] Owner: for the stores where the delivery charge is only an estimate (ACE, Cookshop, Lastprice, Pomeranz Books,
      Home Center, Judaica Gifts, Hakol LaBait, Culinartica, Classica Asher, Avi Sofer, Lev HaBayit, Moonled, Machsanei
      Chashmal, and Kdusha / Baby Star / Motsesim below their free threshold), place a test basket, note the delivery
      charge at checkout, and fill the real rule into `RULES` in `ob_delivery.py`. Also confirm KSP (35, read from a
      policy PDF; third-party pages say about 28-30) and the large-item charges (Shilav 200-850, stairs/crane extras).
- [ ] After deploy, Reload (migration 47 is applied on start). Optional: `OB_DELIVERY_ESTIMATE_SMALL/LARGE` in instance/ob.env.

## Guest reminder (2026-12-11)
- [ ] After deploy, Reload (the app applies migration 46 on start); the existing `daily` task now also runs `remind-guests`.
- [ ] Optional: a cancel link inside the reminder would need the row kept until after the date; the spec deletes it at send time.

## New home checklist (2026-12-11)
- [x] Look at the printed A4 layout in a real browser (two columns, ~2 pages) and tune `@media print` at the end of style.css (scheduled run 4, 2026-12-29).
- [ ] Watch /checklist in Search Console; add lines to `ob_checklist.LINES` for types people ask about.

## Paste your list (2026-12-11)
- [ ] Watch what couples paste: when a common word finds nothing, add a line to `WORDS` in ob_search.py (the search uses it too).

## Owner tasks: accessibility (2026-12-10)
- [ ] Set `OB_ACCESSIBILITY_CONTACT` in instance/ob.env (free text, e.g. "Name, phone, email"), then Reload; the
      accessibility statement shows it and `python manage.py check` stops warning.
- [ ] Have someone who uses a screen reader (NVDA/JAWS/VoiceOver/TalkBack) try the main flows: find a registry, reserve a
      gift, create a registry, the contact form; fix what they report and bump `ACCESSIBILITY_UPDATED` in i18n.py.
- [ ] Re-run the contrast check after any colour change (see the 2026-12-10 CHANGELOG entry for the method).

## Owner tasks: transfer-service affiliate links (2026-12-08)
- [ ] Join Wise's affiliate program (via Partnerize) and Remitly's (via Impact); both accept individual site owners.
- [ ] Once approved, add `wrap` rules in /admin/affiliates for `wise.com` and `remitly.com` (until then the "Sending from
      abroad?" buttons go to the plain home pages).
- [ ] Check the disclosure wording (`abroad_disclosure`) matches what Wise and Remitly approve.

Rules (from CLAUDE.md): all public text in BOTH `T_EN`/`T_HE`; "Shabbos" never "Shabbat"; no new
pip deps beyond `segno`; site never touches money; keep PROJECT_KNOWLEDGE/CHANGELOG/TODO updated.

## v3 — done 2026-09-14 (phases 1–3 + integration pass; see CHANGELOG_AI.md)
P0: gift lifecycle (reserved → reported → received / cancelled / expired) with atomic reservations,
idempotent POSTs, guest recovery links, audit trail; session versioning, single-use reset tokens,
no default admin, safe redirects, DB-backed rate limits, CSP without inline scripts, mail outbox,
consistent backups, versioned migrations. P1: catalog metadata + honest card rules + `/go/`,
onboarding form + starter picker + item editing, state-driven dashboard, concierge pipeline,
admin queues/CSV/outbox, draft/unlisted/public, canonical/hreflang/JSON-LD/og image, glass-and-
parchment redesign, currency estimates with a rate note. 47 automated tests.

## Still open (code)
- [ ] **Owner: decide who sends payment links** for the "We'll order it for you" service (needs a registered Israeli business;
  check visa/tax rules with an accountant) before announcing the service (added 2026-12-07).
- [ ] Native Hebrew read of the `conc_*` strings (added 2026-12-07).
- [ ] **Native Hebrew read of the collection texts** (ob_collections.py intros/meta, `coll_*`/`collections_*` strings), added 2026-12-08.
- [x] **Homepage "Room by room" illustrations overflow into the text** (fixed 2026-10-30) (owner screenshot 2026-10-27,
  ~720px wide; also true at 1280). Cause: the v4 catalog rule `.gift-card .gift-ph.ill-box { height: auto;
  aspect-ratio: 16 / 9 }` (style.css "v4 pages", same specificity, later) beats `.home .room-grid .gift-ph`
  (`height: 100%`), so the drawing box grows to the card's height x 16/9 (341-405px wide) inside its
  112px column. Fix: `.home .room-grid .gift-ph.ill-box { aspect-ratio: auto; height: 100%; width: 100%; }`
  (or `overflow: hidden` on it), then check the rooms tabs at 375 / 721 / 1280 in EN and HE.
- [x] Guest reminder email — `manage.py remind-claims` (2026-09-22).
- [x] `/advertise` page + "your ad here" band (2026-09-22).
- [x] Viral CTA on the public registry page (2026-09-17).
- [x] Affiliate disclosure line (2026-09-22) — wording is generic; if you join Amazon Associates, add
  their required sentence to `affiliate_note` (EN+HE).
- [x] `/guides` bilingual content section — 4 launch articles (2026-09-22). Next articles go in
  `guides.py`; keep them claim-free (the test enforces a banned-phrase list).
- [x] Registry "available only" toggle + price sort (2026-09-22); server order is already most-wanted-first.
- [x] Item-specific illustrations: 46 shapes since 2026-10-25, every active catalog item matched (a test
  enforces it). New seed items: add a rule (or a drawing) — the test names any that fall back.
- [x] Per-page view counters (2026-09-22) — `view:<endpoint>` rows in the admin funnel table.
- [x] Hebrew registry-form fields collapse into an "Add Hebrew" `<details>` (2026-09-22); same on the
  item edit page.
- [x] Group gifting / chip-in toward big-ticket items (2026-11-11).
- [x] Affiliate tagging engine + `/admin/affiliates` (2026-11-11).
- [ ] **Owner: join affiliate programs** (AFFILIATE_PROGRAMS.md): **KSP first** (80 of 100 links; read
  https://ksp.co.il/affiliate/ and apply at https://ksp.co.il/af/ — ask aff@ksp.co.il which documents they need before you start; details in the local
  AFFILIATE_PROGRAMS.md, which is kept out of git), then Judaica WebStore, Amazon
  Associates, Awin; paste each ID as a rule in `/admin/affiliates`. Email Home Center to ask which network runs theirs.
- [ ] Once KSP approves: note its link format, add a rule for `ksp.co.il`, and try it in "Test a link".
- [x] A page per catalog item, `/catalog/<slug>` (2026-11-11); static export covers them (2026-11-12).
- [x] Owner insights `/admin/insights` + `manage.py insights`; homepage tools section; five more guides (2026-11-13). [ ] Native Hebrew read of all 11 new guides.
- [x] Setup-cost calculator `/setup-cost`, category pages `/gifts/<slug>`, cash funds (2026-11-12).
- [x] Paste a link from any store on the custom-gift form (2026-11-11).
- [x] **Owner decision 2026-11-11: keep pictures from pasted links.** A pasted link prefills the store's own
  preview picture (og:image), hot-linked on the couple's registry; the couple can clear it. (Catalog items still
  only get photos the owner has the right to use.)
- [x] `refresh-registry-links` keeps a price that guests have chipped in toward (2026-11-12).
- [ ] Hebrew review by a native speaker: the 11 guides added 2026-11-11/13, the `cmp_*` comparison intros, the
  `quiz_*` strings and the new catalog items' `name_he`/`model_he` (all machine-written).
- [x] Co-owners — done 2026-10-30 as owner + helpers (`/registry/people`, invite links, hand-over).
  Helpers can opt in to the gift emails (2026-10-30).
- [x] Gifts from outside the list on the thank-you page (2026-11-03), with paste-a-list.
- [x] Brachos: guests leave a wish without a gift (2026-11-03).
- [x] Weekly summary email for couples (2026-11-03) — owner: add `manage.py weekly-summary` as a daily task.
- [ ] **About page: a line from the owner.** The page now explains the problem concretely but has no person
  behind it. Two or three true sentences from you (who you are, why you built it) would do more for trust than
  any design change. Don't let anyone invent one.
- [x] Voice pass on the public copy (2026-11-07): specific instead of generic, fewer dashes, no ad placeholder.
- [x] Gift ideas by budget: public `/gift-ideas` pages from the catalog (2026-11-07).
- [x] After the simcha (2026-11-04): Mazel tov line, thank-you nudge on the dashboard, close/reopen the list.
- [x] Share kit: ready-made EN/HE messages with WhatsApp / email / copy (2026-11-04).
- [x] Hebrew date for the simcha (2026-11-04): shown beside the date everywhere, pickable on the registry
  form, gentle note for a wedding set on Shabbos / Yom Tov.
- [x] Guest's private gift page as order / send / tell steps, with Copy address and the simcha date (2026-11-10).
- [x] Cash-gift dialog as send / tell steps; double-tap no longer records two gifts (2026-11-10).
- [x] Multiple registries per account (2026-12-10; SPEC_MULTI_REGISTRY.md).
- [ ] Live inventory — deferred.

## Owner decisions from the 2026-09-17 review pass (publication blockers for the affected claims)
- [x] **Shana Rishonah setup service removed** — owner decision 2026-12-13. The package/installation/pricing decisions
  that used to be listed here (Full Nest installation, bundle text sync, starting prices) are closed with it.
- [x] **Who receives deliveries** — decided 2026-09-17: everything is delivered to the couple's
  apartment; with access (key/code/someone to open) deliveries are placed inside. Copy updated.
- [x] **Product photos — owner decision 2026-11-15: show the stores' own pictures.** 106 of 129 active items now
  hot-link the linked store's product picture (KSP, Heichal Menachem, Judaica WebStore, Home Center), credited as
  "Photo: <store>" on the item page. The 23 without one (no store link, or a store that blocks reading) keep the
  drawing. To remove a picture: clear `image` in `/admin/catalog`. Joining the stores' affiliate programs is what
  normally grants the right to use their pictures. Earlier note, kept for history:
  0 of 117 catalog items have an image; cards use item-specific line drawings
  labelled as illustrations. If you want photos for the 8 featured items, add only images you have the
  right to use via `/admin/catalog` (`image` + `image_credit`); the card, homepage strip, registry and
  dialog all pick them up automatically and fall back to the drawing on error.
- [ ] **Exchange rate.** Run `python manage.py fetch-rates` once and schedule it daily (DEPLOY_AI.md);
  it writes `instance/rates.json` (ECB reference rates via frankfurter.app, USD/GBP/EUR/CAD/AUD/ZAR)
  and the running app picks it up without a reload. Until that runs, the built-in USD 3.1 fallback
  shows with no date. `OB_RATES` env still overrides everything if you prefer a fixed rate.
- [ ] **Backup retention.** Privacy copy no longer promises a period. Since 2026-09-28 `manage.py backup`
  keeps the newest 14 automatic copies in `backups/` (`--keep N` to change; hand-named snapshots are never
  pruned) — weekly backups = about 14 weeks. Once you settle N, state it in `privacy_delete_b` (EN+HE),
  and remember copies you downloaded off the server aren't covered.
- [ ] **Sample registry title/names** ("Our new bayis in Yerushalayim" / "Chana & Moshe" since 2026-11-07) — change
  in i18n `sample_reg_*` if you prefer different wording; keep the "Sample registry" flag.

- [ ] **Ask each store for its Google Merchant / Zap feed URL** (KSP via its affiliate team), download it and run `manage.py import-feed` (DEPLOY_AI.md, "When a store sends a product feed") - keeps price + stock current without page-reading and works for the NO_FETCH stores.

## Owner launch checklist (do these before going live)
- [ ] **Re-check prices weekly/monthly.** Non-KSP stores: `python manage.py check-prices` (dry run), then
  `--apply` or apply from `/admin/prices` (2026-11-17; schedule weekly, DEPLOY_AI.md; since 2026-12-08 it also keeps `availability` current: "out of stock" / "back in stock" rows). **2026-11-24 groups:** `frying-pan` has three options since 2026-12-01 (IKEA, Lock & Lock, WMF Durado at Cookshop);
  **link-less items (2026-12-01):** placemats & napkins, bathrobe set (the seder plate, challah knife and sponja squeegee got links 2026-12-01; the frying-pan group has its premium WMF pan); chumashim -> the `chumash` group 2026-11-30 (ArtScroll + Oz Vehadar; siddurim
  still not in the catalog). **Redesign follow-ups (2026-11-30):** share cards redrawn and the signed-in dashboard / items / starter
  pages checked (round 2). Still open: the floor-plan drawing on the dashboard and registry pages keeps its
  line-drawing style (functional, not changed); a native-Hebrew read of the new hx_* strings;
  `mayim-achronim` and `kiddush-fountain` still include a USD-estimated Yair Emanuel item. **KSP: re-read 2026-12-01, 2026-12-06 and 2026-12-13 (14 pages: 10 oldest prices + 4 unavailable starter items; next due ~2026-12-20: the rest of the 2026-11-22 prices and the other unavailable items) (every unavailable item read once in the last week; 22 unavailable now; wine-glasses-12: KSP's page is a 6-pack now — fix the item when it restocks); 16 kitchen
  items and the 10 big-appliance options were read 2026-11-22, 14 starter items 2026-11-25, 14 more 2026-11-26,
  2026-11-28 and 2026-11-29; record the regular price when KSP shows a struck-through sale price; 21 items are marked
  unavailable — re-read those
  weekly too, since a restocked item should flip back to in_stock — one page load per item, ≤14 a day stays under KSP's Cloudflare check). Six starter items were "not
  available right now" on 2026-11-25 (couch, microwave, cutlery set, sheet sets x2, 40-cup urn, mattress protectors):
  `availability` is `unavailable`; set it back when KSP restocks — the stand-in rule then returns them.** and must still be done by hand as below, since KSP blocks automated reading.
  `/admin/catalog?stale=1` lists verified prices older than 30 days;
  `manage.py check` prints the count. All 100 linked items were re-checked (67 on 2026-10-19, the 33 newest on 2026-10-20; next due ~2026-11-18) —
  KSP's own item feed (`/m_action/api/item/<id>`, `price` = regular price, `addToCart` 0 = "not available
  now", `isLastItem` = last unit) read from inside a browser tab on ksp.co.il is the fast way; go slowly
  (KSP starts answering with an HTML page after ~40 quick requests — stop and wait, don't push past it).
  **Live DB:** apply that re-check with the commands in the 2026-10-19 CHANGELOG entry.
- [ ] **Real store links.** 100 of 120 active items (45 of the 47 starter-pack items) have verified store links
  in `seed_catalog.json`; 3 combo items were retired and split on 2026-09-25. On the live DB run the three commands at the end
  of the 2026-09-25 "combo items split" CHANGELOG entry, then `refresh-registry-links --apply`. For the 2026-10-20 batch of 33 new links see that CHANGELOG entry. The other 20
  active items still have no URL (combos, no single matching product, or no in-stock listing found — list in that entry): use `/admin/catalog` (filter "missing store link") or extend
  `seed_catalog.json` the same way. Sign up for Amazon Associates (works from Israel/SA) and any
  other affiliate programs; paste links per item.
- [x] **Images** — superseded 2026-11-15 (see "Product photos" above). Original note: only add a product photo URL you have the right to use (the store's own listing
  image, or one you purchased/shot). `image_credit` field exists in the catalog admin form for
  attribution if needed. Until then the category SVG placeholder is used.
- [ ] **Payment provider setup** — couples paste their own PayPal.me/Stripe Payment Link/Bit/
  PayBox URLs; nothing to configure server-side. **Verify Bit and PayBox link formats** —
  `ob_security._PAY_HOSTS` allowlists `bitpay.co.il`/`payboxapp.com` by host only (their exact
  link *paths* aren't publicly documented); test with a real Bit/PayBox account before launch and
  tighten the allowlist if you learn the real path pattern.
- [ ] **SMTP sender** — create `instance/ob.env` from `ob.env.example` (Gmail app password), then
  `python manage.py test-mail you@gmail.com`. Step-by-step in DEPLOY_AI.md 4b. Without it, mail
  queues in `mail_outbox` but never sends — `/forgot` and guest confirmation emails silently no-op.
- [ ] **Rates** — schedule `manage.py fetch-rates` daily (see the decisions list above); `OB_RATES`
  env is only needed if you want to pin a fixed rate.
- [x] **Pricing verification** — done 2026-09-25: "verified" now only on items with a store
  link checked on the product page (57). The July Zap-range items without a product were
  downgraded to estimates. Re-check prices before launch if more than ~2 months pass.
- [ ] **Review the Terms of use draft (launch blocker)** — `/terms` (templates/terms.html + the `terms_*`
  strings in i18n.py, EN+HE) was drafted 2026-10-22 in the privacy page's plain style. Until you set
  `TERMS_REVIEWED = True` (and `TERMS_UPDATED` to the review date) at the top of i18n.py, the page shows
  "Draft — these terms are being reviewed before the site launches" and `manage.py check` warns. Signup now
  says "By creating an account you accept the Terms of use and the privacy notice", so edit freely before
  launch. Neither page is reviewed legal text; get a lawyer's eye on both if you can.
- [ ] **PythonAnywhere scheduled tasks** — see DEPLOY_AI.md "Scheduled tasks" for the exact
  commands (`send-mail`, `expire-claims`, `backup`, `seed-sync --apply` after a `seed_catalog.json`
  edit).
- [ ] Create the production admin with `manage.py create-admin` (strong password; there is no default account any more) (via
  the form at the bottom of `/admin`), and set `OB_SECRET_KEY` + `OB_SECURE_COOKIES=1` in prod.
- [ ] **Go live:** pick + buy a domain, then follow DEPLOY_AI.md "Go live in one evening" (2026-12-07: one script,
  `deploy/pa_first_run.sh`, does the server side; one daily task, `manage.py daily`).
- [ ] **Decide before launch: "We'll order it for you".** It needs someone with a registered business to send the
  payment links (accountant check). Until then answer **n** in setup-server (`OB_CONCIERGE=0`): the buttons and routes
  disappear, and the Terms section about it is hidden.
- [x] Send a gift: baby & bris products are in the catalog since 2026-12-05, and 10 carry the `baby` starter_group.
- [ ] Send a gift: per-item `/send/<slug>` pages are in the static export but not the sitemap (thin content); add if wanted.
- [x] Product requests are emailed to `OB_NOTIFY_EMAIL` (2026-12-07); the list is at /admin/requests.
