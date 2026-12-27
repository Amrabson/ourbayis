# -*- coding: utf-8 -*-
"""An order whose guest pressed "I've paid", before we've looked: nobody but us cancels it, and nobody is told that nothing was
paid (2026-12-28, scheduled run)."""
from html import unescape

import pytest

import i18n
from conftest import get_csrf
from test_basket_order import _admin, _claims, _reqs, _send, shop  # noqa: F401
from test_order_couple import _post, _row, _status, _to
from test_orders_kept import _html
from test_pay_now import GUEST, OPS, now  # noqa: F401
from test_v11 import _run


@pytest.fixture
def said(now, app_module):  # noqa: F811
    """(guest, the order's page) of a registry gift whose guest says they paid for it"""
    guest, slug, ids = now
    _send(guest, slug, [ids["Kettle"]], ["order"])
    page = "/o/" + app_module.concierge_track_token(_reqs()[0]["id"])
    _post(guest, page + "/paid", page)
    assert _reqs()[0]["paid_said"] and _reqs()[0]["status"] == "quoted"
    return guest, page


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_couple_cant_cancel_it(said, client, app_module, lang):
    words, row, n = i18n.T_EN if lang == "en" else i18n.T_HE, _reqs()[0], len(_to(GUEST))
    gift = unescape(_row(_html(client, "/dashboard", lang), row["claim_id"]))
    assert words["dash_order_write"] in gift and words["dash_release"] not in gift
    page = _post(client, "/claim/%d/release" % row["claim_id"], "/dashboard?lang=" + lang)      # a page left open
    assert app_module.tf("claim_order_said", lang, name="Aunt Rivka") in unescape(page)
    assert _reqs()[0]["status"] == "quoted" and _claims()[0]["status"] == "reserved" and len(_to(GUEST)) == n


def test_once_we_say_nothing_came_in_they_can(said, client, app_module):
    row, admin = _reqs()[0], _admin(app_module)
    _post(admin, "/admin/concierge/%d/not-paid" % row["id"], "/admin/concierge/%d" % row["id"])
    assert "Cancel reservation" in _row(_html(client, "/dashboard"), row["claim_id"])
    _post(client, "/claim/%d/release" % row["claim_id"])
    assert _reqs()[0]["status"] == "cancelled"


def test_nor_the_guest_from_a_page_left_open(said):
    guest, page = said
    n = len(_to(OPS))
    after = _post(guest, page + "/cancel", page)
    assert i18n.T_EN["conc_track_cancel_no"] in unescape(after)
    assert _reqs()[0]["status"] == "quoted" and len(_to(OPS)) == n


def test_saying_no_to_a_new_price_asks_us_to_give_it_back(said):
    guest, page = said
    _run("UPDATE catalog_items SET price_nis=260 WHERE seed_key='t-kettle'")
    after = _post(guest, page + "/answer", page, answer="no", price="260")
    assert i18n.T_EN["conc_track_price_no_paid"] in unescape(after) and _reqs()[0]["status"] == "quoted"
    mail = _to(OPS)[-1]["body"]
    assert "says they paid" in mail and "nothing was paid" not in mail


@pytest.mark.parametrize("lang", ["en", "he"])
def test_saying_yes_to_a_new_price_doesnt_promise_a_link(said, lang):
    guest, page = said
    words = i18n.T_EN if lang == "en" else i18n.T_HE
    _run("UPDATE catalog_items SET price_nis=260 WHERE seed_key='t-kettle'")
    after = unescape(_post(guest, page + "/answer", page + "?lang=" + lang, answer="yes", price="260"))
    row, = _reqs()
    assert (row["status"], row["pay_link"]) == ("new", "") and row["paid_said"]
    assert words["conc_paid_changed"] in after
    assert words["conc_track_price_yes_link"] not in after and words["conc_track_next_new"] not in after
    assert "They say they already paid ₪270" in _to(OPS)[-1]["body"]


def test_a_couple_that_leaves_doesnt_cancel_it(said, client, app_module):
    guest, page = said
    n = len(_to(GUEST))
    client.post("/account/delete", data=dict(csrf_token=get_csrf(_html(client, "/account")), current_password="password1"))
    row, = _reqs()
    assert row["status"] == "quoted" and row["paid_said"] and len(_to(GUEST)) == n
    assert "the guest says they paid" in _to(OPS)[-1]["body"] and "is cancelled" not in _to(OPS)[-1]["body"]
    shown = unescape(_html(guest, page))                    # no link to pay for a gift that has nowhere to go
    assert i18n.T_EN["conc_paid_changed"] in shown and "paypal.me/ourbayis" not in shown
    ours = _admin(app_module).get("/admin/concierge/%d" % row["id"]).get_data(as_text=True)
    assert "The couple deleted their account</strong>, and the reservation went with it" in ours and "The reservation ran out" not in ours


def test_the_couple_says_it_arrived(said, client):
    guest, page = said
    _post(client, "/claim/%d/confirm" % _reqs()[0]["claim_id"])
    assert "says they paid us for it" in _to(OPS)[-1]["body"]
    shown = unescape(_html(guest, page))                    # it used to say "cancel below", with nothing below
    assert i18n.T_EN["conc_paid_changed"] in shown and i18n.T_EN["conc_track_taken_arrived"] not in shown


def test_a_new_price_on_another_gift_of_the_order(now, app_module):  # noqa: F811
    """The guest has a question to answer there, so this gift's page doesn't tell them to wait for us."""
    guest, slug, ids = now
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"])
    first, second = ("/o/" + app_module.concierge_track_token(r["id"]) for r in _reqs())
    _post(guest, first + "/paid", first)
    _run("UPDATE catalog_items SET price_nis=1100 WHERE seed_key='t-platta'")
    page = unescape(_html(guest, first))
    assert i18n.T_EN["conc_track_asking"] in page and i18n.T_EN["conc_paid_changed"] not in page and "paypal.me/ourbayis" not in page
    page = unescape(_html(guest, second))
    assert 'value="yes"' in page and i18n.T_EN["conc_paid_changed"] not in page


def test_an_order_nobody_says_is_paid_for_is_cancelled_as_before(now, client):  # noqa: F811
    guest, slug, ids = now
    _send(guest, slug, [ids["Kettle"]], ["order"])
    _post(client, "/claim/%d/release" % _reqs()[0]["claim_id"])
    assert _reqs()[0]["status"] == "cancelled" and "you don't need to pay" in _to(GUEST)[-1]["body"]
