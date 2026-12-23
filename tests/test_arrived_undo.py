# -*- coding: utf-8 -*-
"""The couple pressed "Confirm receipt" by mistake (2026-12-23): it can be taken back, and the guest, who was told the gift
arrived, hears that it hasn't."""
import pytest

import i18n
from conftest import get_csrf
from test_find_gift import _db, _give, _paths, esc, shop  # noqa: F401 (shop is a fixture)
from test_hold_ran_out import _claims
from test_may_come_twice import _couple, _last_mail, _report, _speak, _table

STRINGS = ("dash_unconfirm", "dash_unconfirm_confirm", "claim_unconfirmed_ok", "claim_unconfirmed_told",
           "mail_guest_unconfirmed_subj", "mail_guest_unconfirmed_body", "mail_guest_unconfirmed_reported",
           "mail_guest_unconfirmed_held", "mail_guest_unconfirmed_gone", "mail_guest_unconfirmed_page")


@pytest.mark.parametrize("lang", ["en", "he"])
@pytest.mark.parametrize("reported", [True, False])
def test_receipt_taken_back(client, app_module, shop, lang, reported):
    slug, ids = shop
    T = _table(lang)
    guest, url = _give(app_module, slug, ids["Bowl"])
    if reported:
        _report(guest, url)
    _speak(client, lang)
    cid = _claims()["Rivka"]["id"]
    before = _claims()["Rivka"]
    assert "/not-arrived" not in client.get("/dashboard").get_data(as_text=True)
    page = _couple(client, "confirm", cid)
    assert f"/claim/{cid}/not-arrived" in page and esc(T["dash_unconfirm"]) in page
    page = _couple(client, "not-arrived", cid)
    assert "/not-arrived" not in page and f"/claim/{cid}/confirm" in page and "{" not in _last_mail()["body"]
    row = _claims()["Rivka"]
    assert (row["status"], row["confirmed_at"]) == ("reported" if reported else "reserved", None)
    assert row["expires_at"] == before["expires_at"]
    assert _last_mail()["to_addr"] == "rivka@example.com"
    assert _last_mail()["subject"] == T["mail_guest_unconfirmed_subj"].format(item="Bowl")
    # a guest who only reserved it still has to say they bought it, or the hold runs out
    path = _paths(_last_mail()["body"])
    assert (T["mail_guest_unconfirmed_reported"] in _last_mail()["body"]) == reported
    assert (path == []) == reported and all(guest.get(p).status_code == 200 for p in path)
    if reported:   # and the guest can still say it was too early
        assert url + "/not-yet" in guest.get(url).get_data(as_text=True)


def test_hold_that_ran_out_meanwhile(client, app_module, shop):
    """The hold ends while the gift is marked as received: undoing that must not free the gift at once."""
    slug, ids = shop
    guest, url = _give(app_module, slug, ids["Bowl"])
    cid = _claims()["Rivka"]["id"]
    _couple(client, "confirm", cid)
    _db().execute("UPDATE claims SET expires_at=datetime('now', '-1 day')")
    _couple(client, "not-arrived", cid)
    row = _claims()["Rivka"]
    assert row["status"] == "reserved"
    held = i18n.T_EN["mail_guest_unconfirmed_held"].format(date=i18n.format_date(row["expires_at"][:10], "en"))
    assert held in _last_mail()["body"]
    assert row["expires_at"] > _db().execute("SELECT datetime('now', '+2 days')").fetchone()[0]
    page = guest.get(url).get_data(as_text=True)      # still theirs: to extend, not to reserve again
    assert i18n.T_EN["guest_again_btn"] not in page and i18n.T_EN["guest_longer_btn"] in page


def test_hold_ran_out_and_another_guest_has_it(client, app_module, shop):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    _db().execute("UPDATE claims SET expires_at=datetime('now', '-1 day')")
    _give(app_module, slug, ids["Bowl"], email="", name="Leah")
    cid = _claims()["Rivka"]["id"]
    _couple(client, "confirm", cid)
    _couple(client, "not-arrived", cid)
    assert _claims()["Rivka"]["status"] == "expired" and _claims()["Leah"]["status"] == "reserved"
    assert i18n.T_EN["mail_guest_unconfirmed_gone"] in _last_mail()["body"]    # or she'd buy a second one


def test_general_cash_gift_goes_back_to_sent(client, app_module, shop):
    slug, _ids = shop
    guest = app_module.app.test_client()
    tok = get_csrf(guest.get(f"/r/{slug}").get_data(as_text=True))
    guest.post(f"/r/{slug}/cash", data=dict(csrf_token=tok, guest_name="Dovid", amount="100", form_key="c1"))
    cid = _claims()["Dovid"]["id"]
    _couple(client, "confirm", cid)
    n = _db().execute("SELECT COUNT(*) FROM mail_outbox").fetchone()[0]
    assert i18n.T_EN["claim_unconfirmed_ok"] in _couple(client, "not-arrived", cid)
    assert _claims()["Dovid"]["status"] == "reported"
    assert _db().execute("SELECT COUNT(*) FROM mail_outbox").fetchone()[0] == n   # no address, no email


@pytest.mark.parametrize("sql", ["UPDATE claims SET thanked=1",
                                 "INSERT INTO concierge_requests (status, claim_id, item_price_nis, fee_nis, guest_name,"
                                 " guest_email, recipient_name) SELECT 'delivered', id, 1, 1, 'R', 'r@example.com', 'x'"
                                 " FROM claims"])
def test_not_once_thanked_or_for_a_gift_we_ordered(client, app_module, shop, sql):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    cid = _claims()["Rivka"]["id"]
    _couple(client, "confirm", cid)
    _db().execute(sql)
    assert "/not-arrived" not in _couple(client, "not-arrived", cid)
    assert _claims()["Rivka"]["status"] == "received"


def test_only_the_couple_can_take_it_back(client, app_module, shop):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    cid = _claims()["Rivka"]["id"]
    _couple(client, "confirm", cid)
    stranger = app_module.app.test_client()
    tok = get_csrf(stranger.get("/login").get_data(as_text=True))
    assert "/login" in stranger.post(f"/claim/{cid}/not-arrived", data=dict(csrf_token=tok)).location
    client.post(f"/claim/{cid}/not-arrived")    # no form token
    assert _claims()["Rivka"]["status"] == "received"


def test_every_string_in_both_languages():
    for key in STRINGS:
        assert i18n.T_EN[key] and i18n.T_HE[key] and i18n.T_EN[key] != i18n.T_HE[key], key
