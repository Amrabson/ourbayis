# -*- coding: utf-8 -*-
"""What the guest is asked for on the payment page, in their own currency: said to them and to us, and written down when the
money comes in; and what the store charged, asked for when the order is placed (2026-12-28, scheduled run)."""
from html import unescape

import pytest

import i18n
from conftest import get_csrf
from test_basket_order import _admin, _reqs, _send, shop  # noqa: F401
from test_order_couple import _post, _status, _to
from test_orders_kept import _html
from test_p2 import _db
from test_pay_now import GUEST, OPS, _alone, now, waiting  # noqa: F401
from test_v11 import _run


@pytest.mark.parametrize("link,asks", [
    ("https://paypal.me/ourbayis/73USD", (7300, "USD")), ("https://www.paypal.me/ourbayis/73.5gbp/", (7350, "GBP")),
    ("https://paypal.me/ourbayis/270ILS", (27000, "ILS")), ("https://paypal.me/ourbayis", None), ("https://paypal.me/ourbayis/73", None),
    ("https://paypal.me/ourbayis/73XYZ", None), ("https://pay.example.com/ourbayis/73USD", None), ("", None), (None, None)])
def test_reading_the_amount_out_of_a_link(app_module, link, asks):
    assert app_module.link_asks(link) == asks


# ---- the guest
@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_guest_reads_what_the_payment_page_asks_for(now, app_module, lang):  # noqa: F811
    guest, _slug, _ids = now
    words = i18n.T_EN if lang == "en" else i18n.T_HE
    form, done = _alone(guest, lang=lang)
    line = words["conc_pay_asks"].format(total="270", amount="$73")
    assert line in unescape(done) and line in unescape(_html(guest, "/o/" + app_module.concierge_track_token(_reqs()[0]["id"]), lang))
    assert words["conc_sum_total"] not in unescape(form) + unescape(done)     # we stand by this total: it isn't "about"
    body = _to(GUEST)[-1]["body"]
    assert "₪270" + words["conc_mail_asks"].format(amount="$73") in body and words["conc_mail_approx"][:7] not in body


def test_a_total_we_havent_checked_is_still_about(now, app_module, monkeypatch):  # noqa: F811
    monkeypatch.setattr(app_module, "CONCIERGE_PAY_NOW", 0)
    form, done = _alone(now[0])
    assert i18n.T_EN["conc_sum_total"] in form and i18n.T_EN["conc_sum_total"] in done
    assert "about $" in _to(GUEST)[-1]["body"] and "on the payment page" not in done


def test_no_line_for_shekels_or_a_link_that_doesnt_say(now, app_module):  # noqa: F811
    guest, _slug, _ids = now
    _form, done = _alone(guest, currency="ILS")
    assert "/270ILS" in done and "on the payment page" not in done
    row = _reqs()[0]
    url = "/admin/concierge/%d" % row["id"]
    _post(_admin(app_module), url + "/send-quote", url, pay_link="https://pay.example.com/abc")
    page = _html(guest, "/o/" + app_module.concierge_track_token(row["id"]))
    assert "https://pay.example.com/abc" in page and "on the payment page" not in page


def test_the_reminder_says_it_too(waiting, app_module):  # noqa: F811
    _guest, admin, _page = waiting
    _run("UPDATE concierge_requests SET updated_at=datetime('now', '-3 days')")
    url = "/admin/concierge/%d" % _reqs()[0]["id"]
    _post(admin, url + "/send/remind", url)
    assert "your payment of ₪270 ($73 on the payment page) before we order it" in _to(GUEST)[-1]["body"]


# ---- us
def test_we_look_for_the_same_amount_and_it_is_written_down(waiting):  # noqa: F811
    guest, admin, page = waiting
    _post(guest, page + "/paid", page)
    assert "Check that $73 (₪270) came in" in _to(OPS)[-1]["body"]
    url = "/admin/concierge/%d" % _reqs()[0]["id"]
    detail = _html(admin, url)
    assert "Look for $73 (₪270), then mark it as paid." in detail and "$73 (₪270) came in: mark it as paid" in detail
    assert "Written down: the guest paid $73." in _status(admin, _reqs()[0]["id"], "paid")
    row, = _reqs()
    assert (row["paid_minor"], row["paid_currency"]) == (7300, "USD") and 'value="73.00"' in _html(admin, url)


def test_one_payment_for_several_is_shared_out(now, app_module):  # noqa: F811
    guest, slug, ids = now
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"])        # one link for 365 dollars
    _status(_admin(app_module), _reqs()[1]["id"], "paid")
    a, b = _reqs()
    assert a["paid_minor"] + b["paid_minor"] == 36500 and a["paid_currency"] == b["paid_currency"] == "USD"
    assert 0 < a["paid_minor"] < b["paid_minor"]


def test_what_was_typed_in_stays_until_a_new_quote(waiting):  # noqa: F811
    _guest, admin, _page = waiting
    req = _reqs()[0]["id"]
    url = "/admin/concierge/%d" % req
    _post(admin, url + "/money", url, paid_amount="70.50", paid_currency="USD", store_paid_nis="")
    assert "Written down" not in _status(admin, req, "paid") and _reqs()[0]["paid_minor"] == 7050
    _status(admin, req, "quoted")
    _post(admin, url + "/send-quote", url, pay_link="https://paypal.me/ourbayis/80USD")
    assert _reqs()[0]["paid_minor"] == 0                                            # nothing was paid with this one yet
    _status(admin, req, "paid")
    assert _reqs()[0]["paid_minor"] == 8000


def test_a_link_without_an_amount_writes_nothing(waiting):  # noqa: F811
    _guest, admin, _page = waiting
    req = _reqs()[0]["id"]
    _run("UPDATE concierge_requests SET pay_link='https://pay.example.com/abc'")
    assert "Written down" not in _status(admin, req, "paid") and _reqs()[0]["paid_minor"] == 0


# ---- what the store charged
def _ordered(admin, req, **extra):
    url = "/admin/concierge/%d" % req
    return _post(admin, url + "/ordered", url, **dict(dict(store_order_ref="K1", eta_date=""), **extra))


def test_the_money_page_fills_itself_in(waiting):  # noqa: F811
    _guest, admin, _page = waiting
    req = _reqs()[0]["id"]
    _status(admin, req, "paid")
    assert 'placeholder="235"' in _html(admin, "/admin/concierge/%d" % req)
    _ordered(admin, req, store_paid_nis="1,199.60")
    assert _reqs()[0]["store_paid_nis"] == 1200
    _ordered(admin, req, store_paid_nis="229.90")
    assert _reqs()[0]["store_paid_nis"] == 230
    _ordered(admin, req, store_paid_nis="")                                         # a new order number, nothing about money
    assert _reqs()[0]["store_paid_nis"] == 230
    page = _html(admin, "/admin/money")                                             # 73 dollars are 270 shekels, less 230
    assert "1 order, ₪40" in page and "partly by our fee" not in page and "What did these cost you?" not in page


@pytest.mark.parametrize("bad", ["abc", "-5", "99999999999", "NaN"])
def test_a_charge_that_isnt_a_number(waiting, bad):  # noqa: F811
    _guest, admin, _page = waiting
    req = _reqs()[0]["id"]
    _status(admin, req, "paid")
    assert "as a plain number" in _ordered(admin, req, store_paid_nis=bad)
    assert (_reqs()[0]["status"], _reqs()[0]["store_order_ref"]) == ("paid", "")


def test_one_charge_for_several_homes(now, app_module):  # noqa: F811
    guest, _slug, _ids = now
    _alone(guest)
    first = _reqs()[0]["id"]
    db = _db()
    cols = [c[1] for c in db.execute("PRAGMA table_info(concierge_requests)") if c[1] not in ("id", "together", "homes")]
    for _i in range(2):
        db.execute("INSERT INTO concierge_requests (%s, together, homes) SELECT %s, ?, 1 FROM concierge_requests WHERE id=?" % (
            ", ".join(cols), ", ".join(cols)), (first, first))
    db.execute("UPDATE concierge_requests SET together=?, homes=1, status='paid'", (first,))
    db.commit()
    _ordered(_admin(app_module), first, all="1", store_paid_nis="700")
    assert [r["store_paid_nis"] for r in _reqs()] == [234, 233, 233] and {r["status"] for r in _reqs()} == {"ordered"}


def test_a_difference_received_has_to_be_added(waiting):  # noqa: F811
    _guest, admin, _page = waiting
    req = _reqs()[0]["id"]
    _status(admin, req, "paid")
    _run("UPDATE concierge_requests SET owed_nis=20")
    url = "/admin/concierge/%d" % req
    assert "Add it to what the guest paid, under Money." in _post(admin, url + "/owed-received", url)
