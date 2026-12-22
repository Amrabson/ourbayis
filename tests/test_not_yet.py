# -*- coding: utf-8 -*-
"""A guest who pressed "I've bought/sent it" too early can take it back (2026-12-22): the gift returns to reserved, or a
general cash gift is cancelled, and the couple, who were told it was on its way, are told it isn't."""
import pytest

import i18n
from conftest import add_item, get_csrf
from test_transfers import _db as _open, _setup


def _db():
    db = _open()
    db.isolation_level = None   # each UPDATE is saved at once, so the site is never locked out
    return db


def esc(text):
    return text.replace("'", "&#39;")


@pytest.fixture
def reg(client):
    slug = _setup(client)
    add_item(client, name="Rug", price_nis="", url="")
    add_item(client, name="Bowl", price_nis="120", url="https://example.com/bowl")
    return slug, {r["name"]: r["id"] for r in _db().execute("SELECT id, name FROM registry_items")}


def _give(guest, slug, item_id, give="buy"):
    tok = get_csrf(guest.get(f"/r/{slug}").get_data(as_text=True))
    return guest.post(f"/r/{slug}/claim/{item_id}", data=dict(
        csrf_token=tok, guest_name="Rivka", give=give, form_key=f"k{item_id}")).location


def _post(guest, page_url, action, **data):
    tok = get_csrf(guest.get(page_url).get_data(as_text=True))
    return guest.post(f"{page_url}/{action}", data=dict(csrf_token=tok, **data), follow_redirects=True)


def _claim():
    return _db().execute("SELECT * FROM claims ORDER BY id DESC").fetchone()


def _last_mail():
    return _db().execute("SELECT * FROM mail_outbox ORDER BY id DESC").fetchone()


@pytest.mark.parametrize("lang", ["en", "he"])
def test_taken_back_goes_to_reserved_and_the_couple_hears(client, app_module, reg, lang):
    slug, ids = reg
    client.get(f"/?lang={lang}")   # the couple reads their email in this language
    _db().execute("UPDATE users SET lang=?", (lang,))
    T = {"en": i18n.T_EN, "he": i18n.T_HE}[lang]
    guest = app_module.app.test_client()
    guest.get(f"/?lang={lang}")
    url = _give(guest, slug, ids["Bowl"])
    assert "/not-yet" not in guest.get(url).get_data(as_text=True)
    page = _post(guest, url, "report", report_note="Order 55").get_data(as_text=True)
    assert "/not-yet" in page and esc(T["guest_not_yet_btn"]) in page
    db = _db()
    db.execute("UPDATE claims SET expires_at='2020-01-01 00:00:00', thanked=1")   # reported long ago
    page = _post(guest, url, "not-yet").get_data(as_text=True)
    assert esc(T["guest_not_yet_done"]) in page and "/not-yet" not in page
    c = _claim()
    assert (c["status"], c["report_note"], c["reported_at"], c["thanked"]) == ("reserved", "", None, 0)
    assert c["expires_at"] > app_module._utc_stamp()   # never handed back already run out
    mail = _last_mail()
    assert mail["subject"] == T["mail_not_yet_subj"].format(name="Rivka", item="Bowl")
    assert i18n.format_date(c["expires_at"][:10], lang) in mail["body"] and "{" not in mail["body"]
    _post(guest, url, "report")   # and they can say it again when it's true
    assert _claim()["status"] == "reported"


def test_not_after_the_couple_confirmed_or_for_a_concierge_order(client, app_module, reg):
    slug, ids = reg
    guest = app_module.app.test_client()
    url = _give(guest, slug, ids["Bowl"])
    _post(guest, url, "report")
    db = _db()
    db.execute("INSERT INTO claim_events (claim_id, event, actor, note) VALUES (?,'reported','owner','concierge order')",
               (_claim()["id"],))
    assert "/not-yet" not in guest.get(url).get_data(as_text=True)
    _post(guest, url, "not-yet")
    assert _claim()["status"] == "reported"
    db.execute("DELETE FROM claim_events WHERE actor='owner'")
    db.execute("UPDATE claims SET status='received'")
    n = db.execute("SELECT COUNT(*) FROM mail_outbox").fetchone()[0]
    _post(guest, url, "not-yet")
    assert _claim()["status"] == "received"
    assert db.execute("SELECT COUNT(*) FROM mail_outbox").fetchone()[0] == n


def test_needs_the_form_token_and_the_private_link(app_module, reg):
    slug, ids = reg
    guest = app_module.app.test_client()
    url = _give(guest, slug, ids["Bowl"])
    _post(guest, url, "report")
    assert guest.post(url + "/not-yet").status_code == 400
    assert _claim()["status"] == "reported"
    tok = get_csrf(guest.get(url).get_data(as_text=True))
    assert guest.post("/g/nope/not-yet", data=dict(csrf_token=tok)).status_code == 404


def test_a_general_cash_gift_is_cancelled(client, app_module, reg):
    slug, _ = reg
    guest = app_module.app.test_client()
    tok = get_csrf(guest.get(f"/r/{slug}").get_data(as_text=True))
    url = guest.post(f"/r/{slug}/cash", data=dict(
        csrf_token=tok, guest_name="Rivka", amount="100", currency="USD", form_key="c1")).location
    assert esc(i18n.T_EN["guest_not_sent_btn"]) in guest.get(url).get_data(as_text=True)
    page = _post(guest, url, "not-yet").get_data(as_text=True)
    assert esc(i18n.T_EN["guest_not_sent_note"]) in page and i18n.T_EN["guest_cancelled_note"] not in page
    assert _claim()["status"] == "cancelled"
    assert _last_mail()["subject"] == i18n.T_EN["mail_not_sent_subj"].format(name="Rivka")


def test_several_gifts_one_taken_back(client, app_module, reg):
    slug, ids = reg
    guest = app_module.app.test_client()
    page = guest.get(f"/r/{slug}/basket?items={ids['Rug']},{ids['Bowl']}").get_data(as_text=True)
    url = guest.post(f"/r/{slug}/basket", data=dict(
        csrf_token=get_csrf(page), form_key="b1", guest_name="Rivka", message="Mazel tov",
        item=[ids["Rug"], ids["Bowl"]])).location.split("?")[0]
    claims = {r["item_id"]: r["id"] for r in _db().execute("SELECT id, item_id FROM claims")}
    page = _post(guest, url, "report", claim=list(claims.values())).get_data(as_text=True)
    assert page.count("/not-yet") == 2
    page = _post(guest, url, "not-yet", claim=claims[ids["Bowl"]]).get_data(as_text=True)
    assert page.count("/not-yet") == 1
    rows = {r["item_id"]: r for r in _db().execute("SELECT * FROM claims")}
    assert rows[ids["Bowl"]]["status"] == "reserved" and rows[ids["Rug"]]["status"] == "reported"
    assert [r["message"] for r in rows.values() if r["message"]] == ["Mazel tov"]
    # another guest's gift can't be named by its id
    other = _give(app_module.app.test_client(), slug, ids["Bowl"]) or ""
    assert "/g/" not in other   # still held


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_amount_a_guest_typed_is_what_they_sent(client, app_module, reg, lang):
    """Wrong in the first version: after reporting $50 for a gift with no price, the page said "Amount to send: $50"
    and that it was the couple's listed price; the couple's email left the amount out."""
    slug, ids = reg
    T = {"en": i18n.T_EN, "he": i18n.T_HE}[lang]
    _db().execute("UPDATE users SET lang=?", (lang,))
    guest = app_module.app.test_client()
    guest.get(f"/?lang={lang}")
    url = _give(guest, slug, ids["Rug"], give="cash")
    page = _post(guest, url, "report", amount="50", currency="USD").get_data(as_text=True)
    assert T["guest_sent_line"] in page and "$50" in page
    assert T["guest_send_amount"] not in page and esc(T["guest_pay_provider_hint"]) not in page
    assert T["mail_reported_amount"].format(amount="$50") in _last_mail()["body"]
    _post(guest, url, "not-yet")
    assert _claim()["amount_minor"] is None and 'name="amount"' in guest.get(url).get_data(as_text=True)


def test_pay_buttons_go_once_they_said_it_was_sent(app_module, reg):
    slug, ids = reg
    guest = app_module.app.test_client()
    url = _give(guest, slug, ids["Rug"], give="cash")
    assert 'class="btn btn-gold pay-btn"' in guest.get(url).get_data(as_text=True)
    assert "pay-btn" not in _post(guest, url, "report", amount="").get_data(as_text=True)
    assert 'class="btn btn-gold pay-btn"' in _post(guest, url, "not-yet").get_data(as_text=True)
