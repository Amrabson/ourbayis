# -*- coding: utf-8 -*-
"""Paying for an order as soon as it's sent, "I've paid", a date it's needed by, and asking again for an address (2026-12-27,
migration 72)."""
import re
from datetime import timedelta
from html import unescape

import pytest

import i18n
from conftest import get_csrf
from test_basket_order import _admin, _reqs, _send, shop  # noqa: F401
from test_order_couple import _post, _status, _to
from test_orders_kept import _html
from test_p2 import _db
from test_pay_by import _late, cancel  # noqa: F401
from test_v11 import _run

GUEST, OPS = "aunt@example.com", "ops@example.com"


@pytest.fixture
def now(shop, app_module, monkeypatch):  # noqa: F811
    """The shop with the setting on, on an ordinary weekday, and its goods checked and in stock."""
    for k, v in dict(CONCIERGE_PAYPALME="ourbayis", CONCIERGE_PAY_NOW=1500, CONCIERGE_TO=OPS, il_rest_day=lambda d: False,
                     _concierge_currencies=lambda: ["USD", "ILS"]).items():
        monkeypatch.setattr(app_module, k, v)
    monkeypatch.setattr(app_module.ob_money, "estimate", lambda minor, cur: int(minor / 3.7))
    _run("UPDATE catalog_items SET availability='in_stock', price_status='verified', price_checked_at=date('now') WHERE seed_key LIKE 't-%'")
    return shop


def _day(app_module, n):
    return (app_module.il_now().date() + timedelta(days=n)).isoformat()


def _alone(client, slug="t-kettle", lang="en", **extra):
    """Send the order form of one gift to a family that has no registry."""
    page = client.get(f"/concierge/{slug}?lang={lang}").get_data(as_text=True)
    data = dict(csrf_token=get_csrf(page), guest_name="Aunt Rivka", guest_email=GUEST, currency="USD", recipient_name="Levi",
                street="Sorotzkin 12", city="Jerusalem", consent="1")
    return page, client.post(f"/concierge/{slug}", data=dict(data, **extra), follow_redirects=True).get_data(as_text=True)


# ---- the link right away
@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_link_comes_with_the_order(now, lang):
    guest, _slug, _ids = now
    form, done = _alone(guest, lang=lang)
    promise = i18n.T_EN if lang == "en" else i18n.T_HE
    assert promise["conc_promise_now"] in unescape(form)
    row, = _reqs()
    link = "https://paypal.me/ourbayis/73USD"            # 200 + 35 + 35 = 270 shekels
    assert (row["status"], row["pay_link"]) == ("quoted", link) and row["pay_by"]
    assert link in done and promise["conc_paid_btn"] in unescape(done)
    mail, = _to(GUEST)                                    # one email, with everything in it
    assert link in mail["body"] and "Sorotzkin 12" in mail["body"] and "₪270" in mail["body"]
    ours = _to(OPS)[-1]["body"]
    assert "THEY HAVE THE TOTAL AND YOUR PAYMENT LINK already" in ours


def test_a_basket_gets_one_link_for_all_of_it(now):
    guest, slug, ids = now
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"])
    a, b = _reqs()
    assert a["status"] == b["status"] == "quoted" and a["pay_link"] == b["pay_link"] == "https://paypal.me/ourbayis/365USD"
    assert len([m for m in _to(GUEST) if "paypal.me/ourbayis" in m["body"]]) == 1


@pytest.mark.parametrize("why", ["off", "no_name", "dear", "old", "unknown", "out", "shabbos", "date", "estimate", "no_rate"])
def test_it_waits_for_us_when_we_arent_sure(now, app_module, monkeypatch, why):
    guest, _slug, _ids = now
    extra = {}
    if why == "off":
        monkeypatch.setattr(app_module, "CONCIERGE_PAY_NOW", 0)
    elif why == "no_name":
        monkeypatch.setattr(app_module, "CONCIERGE_PAYPALME", "")
    elif why == "dear":
        monkeypatch.setattr(app_module, "CONCIERGE_PAY_NOW", 269)
    elif why == "old":
        _run("UPDATE catalog_items SET price_checked_at=date('now', '-40 days')")
    elif why == "unknown":
        _run("UPDATE catalog_items SET availability='unknown'")
    elif why == "shabbos":
        monkeypatch.setattr(app_module, "il_rest_day", lambda d: d == app_module.il_now().date())
    elif why == "date":
        extra = dict(need_by=_day(app_module, 20))
    elif why == "estimate":
        real = app_module._concierge_figures
        monkeypatch.setattr(app_module, "_concierge_figures", lambda *a, **k: [(p, d, False, f) for p, d, _x, f in real(*a, **k)])
    elif why == "no_rate":
        monkeypatch.setattr(app_module.ob_money, "estimate", lambda minor, cur: None)
    elif why == "out":
        _run("UPDATE catalog_items SET availability='unavailable'")
        assert guest.get("/concierge/t-kettle").status_code == 404
        return
    form, done = _alone(guest, **extra)
    said = i18n.T_EN["conc_promise_now"] in unescape(form)
    assert said == (why == "date")                       # (they typed the date after reading it; the hint says we ask first)
    row, = _reqs()
    assert (row["status"], row["pay_link"]) == ("new", "") and "paypal.me/ourbayis" not in done
    assert "within one working day" in _to(GUEST)[-1]["body"]


def test_not_for_a_couple_without_an_address(now):
    guest, slug, ids = now
    _run("UPDATE registries SET delivery_note='', delivery_note_he=''")
    _send(guest, slug, [ids["Kettle"]], ["order"])
    assert _reqs()[0]["status"] == "new"


# ---- "I've paid"
@pytest.fixture
def waiting(now, app_module):
    """(guest, admin, the order's page) of an order whose link was sent"""
    guest, _slug, _ids = now
    _alone(guest)
    return guest, _admin(app_module), "/o/" + app_module.concierge_track_token(_reqs()[0]["id"])


def test_saying_you_paid(waiting, cancel):  # noqa: F811
    guest, admin, page = waiting
    said = _post(guest, page + "/paid", page)
    assert "We're checking that it came in" in unescape(said) and "Cancel my request" not in said
    row, = _reqs()
    assert row["paid_said"] and row["status"] == "quoted"           # only we can say it came in
    n = len(_to(OPS))
    assert "says they paid" in _to(OPS)[-1]["subject"]
    _post(guest, page + "/paid", page)
    assert len(_to(OPS)) == n                                         # pressed twice, told once
    assert "the guest says they paid: check, then mark it paid" in admin.get("/admin/concierge?todo=1").get_data(as_text=True)
    _late()
    assert cancel() == 0 and _reqs()[0]["status"] == "quoted"         # never cancelled as unpaid while it stands
    detail = _post(admin, f"/admin/concierge/{row['id']}/not-paid", f"/admin/concierge/{row['id']}")
    assert "The guest says they paid" not in detail and not _reqs()[0]["paid_said"]
    assert i18n.T_EN["conc_paid_btn"] in unescape(_html(guest, page))
    assert cancel() == 1


def test_only_a_quoted_order_can_be_said_to_be_paid(now, app_module):
    guest, _slug, _ids = now
    _alone(guest, need_by=_day(app_module, 20))
    page = "/o/" + app_module.concierge_track_token(_reqs()[0]["id"])
    _post(guest, page + "/paid", page)
    assert not _reqs()[0]["paid_said"]
    assert guest.post("/o/nonsense/paid", data=dict(csrf_token=get_csrf(_html(guest, page)))).status_code == 404


# ---- needed by
@pytest.mark.parametrize("lang", ["en", "he"])
def test_a_date_it_is_needed_by(now, app_module, lang):
    guest, _slug, _ids = now
    day = _day(app_module, 20)
    _alone(guest, lang=lang, need_by=day)
    row, = _reqs()
    assert row["need_by"] == day
    shown = i18n.format_date(day, lang)
    assert shown in _to(GUEST)[-1]["body"] and "NEEDED BY %s" % app_module.eta_text(day) in _to(OPS)[-1]["body"]
    assert shown in _html(guest, "/o/" + app_module.concierge_track_token(row["id"]), lang)
    admin = _admin(app_module)
    assert "(needed by %s)" % app_module.eta_text(day) in admin.get("/admin/concierge?todo=1").get_data(as_text=True)
    url = f"/admin/concierge/{row['id']}"
    assert "Needed by %s." % app_module.eta_text(day) in admin.get(url).get_data(as_text=True)
    _status(admin, row["id"], "paid")
    late = _post(admin, url + "/ordered", url, store_order_ref="K1", eta_date=_day(app_module, 25))
    assert "write to the guest" in late


@pytest.mark.parametrize("bad", ["2020-01-01", "today", "9999-01-01", "31.12.2027"])
def test_a_date_that_cant_be(now, app_module, bad):
    guest, _slug, _ids = now
    _form, page = _alone(guest, need_by=_day(app_module, 0) if bad == "today" else bad)
    assert not _reqs() and i18n.T_EN["conc_err_need"] in unescape(page) and 'value="Aunt Rivka"' in page


def test_the_soonest_comes_first_in_the_to_do_list(now, app_module):
    guest, _slug, _ids = now
    for n in (None, 60, 20):
        _alone(guest, **(dict(need_by=_day(app_module, n)) if n else {"note": "x"}))
    _run("UPDATE concierge_requests SET status='new', pay_link=''")
    with app_module.app.test_request_context("/"):
        rows = app_module.concierge_todo_rows(_db())
    assert [r["need_by"] for r in rows] == [_day(app_module, 20), _day(app_module, 60), ""]


# ---- the address, once it's paid for
def test_the_couple_is_asked_again_once_it_is_paid(now, app_module):
    guest, slug, ids = now
    _run("UPDATE registries SET delivery_note='', delivery_note_he=''")
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"])
    admin, n = _admin(app_module), len(_to("a@b.com"))
    assert "they were asked again" in _status(admin, _reqs()[0]["id"], "paid")
    new = _to("a@b.com")[n:]
    assert len(new) == 1 and new[0]["subject"] == "Where should we send your gift?" and "/registry/edit#delivery" in new[0]["body"]
    assert "Kettle and 1 more" in new[0]["body"]
    _status(admin, _reqs()[0]["id"], "quoted")
    _status(admin, _reqs()[0]["id"], "paid")
    assert len(_to("a@b.com")) == n + 1                               # once


def test_nobody_is_asked_for_an_address_we_have(now, app_module):
    guest, slug, ids = now
    _send(guest, slug, [ids["Kettle"]], ["order"])
    n = len(_to("a@b.com"))
    assert "asked again" not in _status(_admin(app_module), _reqs()[0]["id"], "paid")
    assert len(_to("a@b.com")) == n


# ---- the same gift to someone else
def test_sending_it_again_fills_in_who_you_are_and_nobody_else(now, app_module):
    guest, _slug, _ids = now
    _alone(guest, guest_phone="+1 718 555 0100")
    row, = _reqs()
    page = "/o/" + app_module.concierge_track_token(row["id"])
    assert "again=" not in _html(guest, page)                         # not before it's paid for
    _status(_admin(app_module), row["id"], "paid")
    url = unescape(re.search(r'href="([^"]*again=[^"]*)"', _html(guest, page)).group(1))
    form = guest.get(url).get_data(as_text=True)
    assert 'value="Aunt Rivka"' in form and GUEST in form and "718 555 0100" in form
    assert "Sorotzkin" not in form and "Levi" not in form
    # the order's page says it can be shared: whoever opens it elsewhere learns neither email nor phone number from the button
    r = app_module.app.test_client().get(url)
    theirs = r.get_data(as_text=True)
    assert r.status_code == 200 and not any(x in theirs for x in ("Aunt Rivka", GUEST, "718 555 0100", "Sorotzkin", "Levi"))
    bad = app_module.app.test_client().get("/concierge/t-kettle?again=nonsense")
    assert bad.status_code == 200 and "Aunt Rivka" not in bad.get_data(as_text=True)


def test_setup_says_whether_it_is_on(now, app_module, monkeypatch):
    admin = _admin(app_module)
    assert "Orders up to ₪1,500 get your PayPal link at once" in admin.get("/admin/setup").get_data(as_text=True)
    monkeypatch.setattr(app_module, "CONCIERGE_PAY_NOW", 0)
    assert "Guests wait for you to send the link" in admin.get("/admin/setup").get_data(as_text=True)


def test_the_admin_side_is_never_laid_out_in_hebrew(now, app_module):  # noqa: F811
    """Its texts are English only; right to left, "₪365 came in: mark it as paid" came out scrambled."""
    admin = _admin(app_module)
    admin.get("/lang/he")
    for page in ("/admin", "/admin/concierge", "/admin/setup"):
        html = admin.get(page).get_data(as_text=True)
        assert '<html lang="en" dir="ltr"' in html and "/lang/" not in html.split("<main")[0]
    assert 'dir="rtl"' in admin.get("/").get_data(as_text=True)[:400]     # the site itself stays as they left it
