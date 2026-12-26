# -*- coding: utf-8 -*-
"""A gift we order for a guest, from the couple's side: what they see of it, and what their changes do to the order
(2026-12-24, scheduled run 5)."""
import re

import pytest

import i18n
from conftest import get_csrf
from test_basket_order import _admin, _claims, _mails, _reqs, _send, shop  # noqa: F401
from test_orders_kept import PAY, _html, quoted  # noqa: F401
from test_v11 import _run

OPS = "ops@example.com"


def _post(client, url, page="/dashboard", **data):
    return client.post(url, data=dict(data, csrf_token=get_csrf(client.get(page).get_data(as_text=True))),
                       follow_redirects=True).get_data(as_text=True)


def _status(admin, req, status):
    return _post(admin, f"/admin/concierge/{req}/status", f"/admin/concierge/{req}", status=status)


def _row(page, claim):
    return page.split(f'id="claim-{claim}"')[1].split('<div class="gift-row')[0]


def _to(addr):
    return [m for m in _mails() if m["to_addr"] == addr]


# ---- what the couple sees
def test_the_dashboard_says_which_gifts_we_order(quoted, client):  # noqa: F811
    _guest, admin, _tok, _urls = quoted
    kettle, platta = _reqs()
    page = _html(client, "/dashboard")
    assert "Aunt Rivka asked us to order this one. We&#39;ll email you when it&#39;s on its way." in _row(page, kettle["claim_id"])
    assert "אנחנו מזמינים את המתנה הזו, לבקשת Aunt Rivka." in _html(client, "/dashboard", "he")
    _status(admin, kettle["id"], "paid")
    row = _row(_html(client, "/dashboard"), kettle["claim_id"])
    # paid for: it can't be cancelled from here, and it isn't "held until" a date any more
    assert "/cancel" not in row and "held until" not in row and "Don&#39;t need it? Write to us" in row
    _post(admin, f"/admin/concierge/{kettle['id']}/ordered", f"/admin/concierge/{kettle['id']}", store_order_ref="K1", eta_date="2099-01-01")
    _run("UPDATE concierge_requests SET eta_date=date('now', '+5 days') WHERE id=%d" % kettle["id"])
    row = _row(_html(client, "/dashboard"), kettle["claim_id"])
    assert "We ordered it from KSP. It should arrive by " in row
    _run("UPDATE concierge_requests SET eta_date=date('now', '-5 days') WHERE id=%d" % kettle["id"])
    row = _row(_html(client, "/dashboard"), kettle["claim_id"])
    assert "We ordered it from KSP." in row and "It should arrive by" not in row
    assert _row(_html(client, "/dashboard"), platta["claim_id"])


def test_an_ordinary_gift_says_nothing_about_an_order(shop, client):  # noqa: F811
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"]], ["buy"])
    row = _row(_html(client, "/dashboard"), _claims()[0]["id"])
    assert "order this one" not in row and "/cancel" in row and "held until" in row


def test_the_couples_email_says_we_order_it_and_asks_for_a_missing_address(shop, client):  # noqa: F811
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"]], ["order"])
    mail = _to("a@b.com")[-1]
    assert mail["subject"] == "Aunt Rivka reserved Kettle" and "asked us to order it for you" in mail["body"]
    assert "delivery address" not in mail["body"] and "when they tell us" not in mail["body"]
    assert "Add your delivery address" not in _html(client, "/dashboard")
    _run("UPDATE registries SET delivery_note='', delivery_note_he=''")
    _send(guest, slug, [ids["Platta"]], ["order"])
    mail = _to("a@b.com")[-1]
    assert "There's no delivery address on your registry yet" in mail["body"] and "/registry/edit#delivery" in mail["body"]
    assert 'href="/registry/edit#delivery">Add your delivery address' in _html(client, "/dashboard")
    assert "הוסיפו כתובת למשלוח" in _html(client, "/dashboard", "he")


# ---- the couple cancels the reservation
def test_cancelling_the_reservation_cancels_the_unpaid_order(quoted, client):  # noqa: F811
    guest, _adm, _tok, (kettle, platta) = quoted
    first, second = _reqs()
    page = _html(client, "/dashboard")
    assert "Aunt Rivka asked us to order it, so we&#39;ll cancel the order too" in _row(page, first["claim_id"])
    page = _post(client, f"/claim/{first['claim_id']}/cancel")
    assert "Cancelled, and so is Aunt Rivka&#39;s order with us. We emailed them." in page
    first, second = _reqs()
    assert (first["status"], second["status"], second["pay_link"]) == ("cancelled", "new", "")
    assert [c["status"] for c in _claims()] == ["cancelled", "reserved"]
    assert PAY not in _html(guest, kettle) and PAY not in _html(guest, platta)
    told = _to("aunt@example.com")[-1]
    assert "you don't need to pay for it" in told["body"] and "The other gifts in your order go ahead" in told["body"]
    ops = _to(OPS)[-1]
    assert "Sarah & Dovid cancelled the reservation behind #%d" % first["id"] in ops["body"]
    assert "deactivate it" in ops["body"] and "#%d now needs a new quote" % second["id"] in ops["body"]


def test_the_guest_can_answer_that_email(quoted, client):  # noqa: F811
    _post(client, f"/claim/{_reqs()[0]['claim_id']}/cancel")
    from test_p2 import _db
    row = _db().execute("SELECT reply_to FROM mail_outbox WHERE to_addr='aunt@example.com' ORDER BY id DESC").fetchone()
    assert row["reply_to"] == OPS


def test_a_gift_already_paid_for_is_not_cancelled_from_the_dashboard(quoted, client):  # noqa: F811
    _guest, admin, _tok, _urls = quoted
    _status(admin, _reqs()[0]["id"], "paid")
    n = len(_mails())
    page = _post(client, f"/claim/{_reqs()[0]['claim_id']}/cancel")   # an old tab still has the button
    assert "This gift is already paid for" in page
    assert _reqs()[0]["status"] == "paid" and _claims()[0]["status"] == "reserved" and len(_mails()) == n


# ---- "It arrived" pressed on a gift that was never paid for
def test_it_arrived_on_an_unpaid_order_tells_us_and_can_be_undone(quoted, client):  # noqa: F811
    guest, _adm, _tok, urls = quoted
    claim = _reqs()[0]["claim_id"]
    _post(client, f"/claim/{claim}/confirm")
    ops = _to(OPS)[-1]
    assert "marked #%d as arrived" % _reqs()[0]["id"] in ops["body"] and "hasn't been paid for" in ops["body"]
    row = _row(_html(client, "/dashboard"), claim)
    assert f"/claim/{claim}/not-arrived" in row
    page = _html(guest, urls[0])   # nor do they pay for it now
    assert "The couple marked this gift as arrived, but we haven&#39;t ordered it." in page and PAY not in page
    _post(client, f"/claim/{claim}/not-arrived")
    assert _claims()[0]["status"] == "reserved" and _reqs()[0]["status"] == "quoted"
    told = _to("aunt@example.com")[-1]["body"]
    assert "Your order with us goes on as before" in told and "/o/" in told and "say so on your private page" not in told


def test_it_arrived_on_a_paid_order_still_closes_it(quoted, client):  # noqa: F811
    _guest, admin, _tok, _urls = quoted
    _status(admin, _reqs()[0]["id"], "paid")
    claim = _reqs()[0]["claim_id"]
    _post(client, f"/claim/{claim}/confirm")
    assert _reqs()[0]["status"] == "delivered"
    assert "/not-arrived" not in _row(_html(client, "/dashboard"), claim)


# ---- the couple moves, or leaves
def test_a_new_address_reaches_an_order_already_placed(quoted, client):  # noqa: F811
    _guest, admin, _tok, _urls = quoted
    first, second = _reqs()
    _status(admin, first["id"], "paid")
    _post(admin, f"/admin/concierge/{first['id']}/ordered", f"/admin/concierge/{first['id']}", store_order_ref="K1")
    n = len(_to(OPS))
    data = dict(title="Our Home", couple_names="Sarah & Dovid", event_type="wedding", visibility="public",
                paypal_url="https://paypal.me/sarahdovid")
    _post(client, "/registry/edit", "/registry/edit", delivery_note="12 Rechov Yafo, Jerusalem", **data)
    assert len(_to(OPS)) == n   # the same address
    _post(client, "/registry/edit", "/registry/edit", delivery_note="5 Rechov Herzl, Beit Shemesh", **data)
    mail = _to(OPS)[-1]
    assert len(_to(OPS)) == n + 1 and "#%d Kettle, order K1" % first["id"] in mail["body"]
    assert "#%d Platta" % second["id"] not in mail["body"]   # not ordered yet: its page shows the address as it is now
    assert "Herzl" not in mail["body"]
    assert "changed their delivery address" in admin.get(f"/admin/concierge/{first['id']}").get_data(as_text=True)


def test_deleting_the_account_closes_unpaid_orders_and_tells_us_about_the_rest(quoted, client):  # noqa: F811
    guest, admin, _tok, (_kettle, platta) = quoted
    first, second = _reqs()
    _run("UPDATE concierge_requests SET status='paid', together=0 WHERE id=%d" % first["id"])
    _run("UPDATE concierge_requests SET together=0 WHERE id=%d" % second["id"])
    page = _post(client, "/account/delete", "/account", current_password="password1")
    assert "Your account has been deleted" in page
    assert [q["status"] for q in _reqs()] == ["paid", "cancelled"]
    assert PAY not in _html(guest, platta) and guest.get(platta).status_code == 200
    ops = _to(OPS)[-1]["body"]
    assert "#%d Kettle" % first["id"] in ops and "is paid" in ops and "#%d Platta" % second["id"] in ops
    told = _to("aunt@example.com")[-1]["body"]
    assert "Platta" in told and "you don't need to pay for it" in told and "/r/" not in told
    assert "the couple deleted their account" in admin.get(f"/admin/concierge/{first['id']}").get_data(as_text=True).lower()


# ---- the hold and the money
def test_a_paid_order_keeps_the_gift_reserved(quoted):  # noqa: F811
    _guest, admin, _tok, _urls = quoted
    _run("UPDATE claims SET expires_at=datetime('now', '+1 day')")
    _status(admin, _reqs()[0]["id"], "paid")
    left = _run_one("SELECT MIN(julianday(expires_at) - julianday('now')) FROM claims")
    assert left > 29


def test_paying_for_a_gift_whose_hold_ran_out(quoted, app_module):  # noqa: F811
    _guest, admin, _tok, _urls = quoted
    _run("UPDATE claims SET status='expired', expires_at=datetime('now', '-1 day')")
    # the kettle went to someone else meanwhile, the platta is still free
    _run("INSERT INTO claims (registry_id, item_id, guest_name, qty, kind, status) SELECT registry_id, item_id, 'Bubby', 1, 'item', 'reported'"
         " FROM claims WHERE id=%d" % _reqs()[0]["claim_id"])
    page = _status(admin, _reqs()[0]["id"], "paid")
    assert "The reservation of #%d had run out and the gift isn&#39;t free any more" % _reqs()[0]["id"] in page
    assert [c["status"] for c in _claims()][:2] == ["expired", "reserved"]


def test_no_payment_for_a_gift_someone_else_gives_by_now(quoted):  # noqa: F811
    guest, admin, _tok, (kettle, platta) = quoted
    _run("UPDATE claims SET expires_at=datetime('now', '-1 day')")
    assert PAY in _html(guest, kettle)   # nobody took it: it can still go ahead
    _run("INSERT INTO claims (registry_id, item_id, guest_name, qty, kind, status) SELECT registry_id, item_id, 'Bubby', 1, 'item', 'reported'"
         " FROM claims WHERE id=%d" % _reqs()[0]["claim_id"])
    page, other = _html(guest, kettle), _html(guest, platta)
    assert PAY not in page and "this gift isn&#39;t available any more, so please don&#39;t pay for it" in page and "Once your payment reaches us" not in page
    assert PAY not in other and "Something changed with this one. Please open it first." in other
    assert "השריון שלכם נגמר והמתנה כבר לא זמינה" in _html(guest, kettle, "he")
    assert "The reservation ran out" in admin.get("/admin/concierge/%d" % _reqs()[0]["id"]).get_data(as_text=True)
    # cancelled there, the other one waits for its own quote
    guest.post(kettle + "/cancel", data=dict(csrf_token=get_csrf(page)))
    assert [q["status"] for q in _reqs()] == ["cancelled", "new"]


def _run_one(sql):
    from test_p2 import _db
    return _db().execute(sql).fetchone()[0]


def test_no_reminder_for_any_gift_while_one_price_is_being_asked_about(quoted):  # noqa: F811
    _guest, admin, _tok, _urls = quoted
    _run("UPDATE concierge_requests SET updated_at=datetime('now', '-3 days')")
    platta = "/admin/concierge/%d" % _reqs()[1]["id"]
    assert "Payment reminder" in admin.get(platta).get_data(as_text=True)
    _run("UPDATE catalog_items SET price_nis=260 WHERE seed_key='t-kettle'")
    assert "Payment reminder" not in admin.get(platta).get_data(as_text=True)


def _agree(guest, url, price):
    _run("UPDATE catalog_items SET price_nis=%d WHERE seed_key='t-kettle'" % price)
    guest.post(url + "/answer", data=dict(csrf_token=get_csrf(_html(guest, url)), price=str(price), answer="yes"))


def test_a_lower_price_after_payment_is_money_to_give_back(quoted):  # noqa: F811
    guest, admin, _tok, (kettle, _platta) = quoted
    _status(admin, _reqs()[0]["id"], "paid")
    _agree(guest, kettle, 160)
    mail = _to(OPS)[-1]["body"]
    assert "₪40 less than they paid: return the difference" in mail and _reqs()[0]["owed_nis"] == 0
    assert "₪40 to give back" in admin.get("/admin/concierge/%d" % _reqs()[0]["id"]).get_data(as_text=True)


def test_a_price_that_rises_and_falls_leaves_the_right_difference(quoted):  # noqa: F811
    guest, admin, _tok, (kettle, _platta) = quoted
    _status(admin, _reqs()[0]["id"], "paid")
    _agree(guest, kettle, 300)
    assert _reqs()[0]["owed_nis"] == 100
    _agree(guest, kettle, 260)
    assert _reqs()[0]["owed_nis"] == 60


def test_two_differences_in_one_payment(quoted):  # noqa: F811
    guest, admin, _tok, (kettle, platta) = quoted
    _status(admin, _reqs()[0]["id"], "paid")   # both, for 1,350
    _agree(guest, kettle, 300)
    _run("UPDATE catalog_items SET price_nis=1100 WHERE seed_key='t-platta'")
    page = _post(admin, "/admin/concierge/%d/reprice" % _reqs()[1]["id"], "/admin/concierge/%d" % _reqs()[1]["id"])
    fee = 88 - 80   # 8% of 1,100 and of 1,000
    assert "They had already paid for ₪1,350: collect the difference of ₪%d before ordering." % (100 + fee) in page
    assert [q["owed_nis"] for q in _reqs()] == [100, 100 + fee]


# ---- the owner's to-do list
def test_a_waiting_message_is_counted(quoted):  # noqa: F811
    guest, admin, _tok, (kettle, _platta) = quoted
    assert "To do (0)" in admin.get("/admin/concierge").get_data(as_text=True)
    guest.post(kettle + "/message", data=dict(csrf_token=get_csrf(_html(guest, kettle)), message="Can it come on Sunday?"))
    assert "To do (1)" in admin.get("/admin/concierge").get_data(as_text=True)
    assert "The guest wrote: answer them" in admin.get("/admin").get_data(as_text=True)


def test_gifts_ordered_together_are_one_quote_to_send(shop, app_module, monkeypatch):  # noqa: F811
    monkeypatch.setattr(app_module, "CONCIERGE_TO", OPS)
    monkeypatch.setattr(app_module, "il_rest_day", lambda d: False)
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Platta"], ids["Towels"]], ["order"] * 3)
    admin = _admin(app_module)
    page = admin.get("/admin/concierge?todo=1").get_data(as_text=True)
    assert "To do (1)" in page and page.count("send the quote (3 gifts)") == 1 and page.count("#packet") == 0
    assert page.count('href="/admin/concierge/') == 1
    # the full list still has a line for each
    assert admin.get("/admin/concierge").get_data(as_text=True).count('href="/admin/concierge/') == 3
    with app_module.app.test_request_context("/", base_url="https://ourbayis.example"):
        import ob_db
        app_module.g.db = ob_db.connect(app_module.DB_PATH)
        assert app_module.send_concierge_digest(app_module.g.db) == 1
    assert _mails()[-1]["body"].count("Send the quote (3 gifts)") == 1
    # paid for, each is ordered at its own store
    _status(admin, _reqs()[0]["id"], "paid")
    assert "To do (3)" in admin.get("/admin/concierge?todo=1").get_data(as_text=True)


# ---- the order's page
def test_dates_are_written_as_people_write_them(quoted):  # noqa: F811
    guest, _adm, _tok, (kettle, _platta) = quoted
    _run("UPDATE concierge_requests SET created_at='2026-12-20 10:00:00'")
    assert re.search(r'<time datetime="2026-12-20">20 December 2026</time>', _html(guest, kettle))
    page = _html(guest, kettle, "he")
    assert "20 בדצמבר 2026" in page and ">2026-12-20<" not in page


def test_the_new_strings_are_in_both_languages():
    new = [k for k in i18n.T_EN if k.startswith(("dash_order_", "claim_order_off", "claim_order_paid", "mail_guest_order_", "mail_reserved_order",
                                                 "conc_track_taken"))]
    assert len(new) >= 12
    for k in new + ["mail_guest_unconfirmed_order"]:
        assert re.search("[א-ת]", i18n.T_HE[k]), k
        assert set(re.findall(r"{\w+}", i18n.T_EN[k])) == set(re.findall(r"{\w+}", i18n.T_HE[k])), k
