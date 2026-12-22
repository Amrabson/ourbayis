# -*- coding: utf-8 -*-
"""Money for a gift the couple put no price on (fixed 2026-12-22): it was saved as 0 shekels, so the guest's page and
email said to send "₪0" and the couple saw "₪0". Now the amount is up to the guest, who can say it when they report."""
import re

import pytest

import i18n
from conftest import add_item, get_csrf
from test_transfers import _db, _setup


@pytest.fixture
def rug(client):
    """A registry with a rug nobody priced and a bowl at 120."""
    slug = _setup(client)
    add_item(client, name="Rug", price_nis="", url="")
    add_item(client, name="Bowl", price_nis="120", url="")
    ids = {r["name"]: r["id"] for r in _db().execute("SELECT id, name FROM registry_items")}
    return slug, ids


def _give(guest, slug, item_id, lang="en"):
    tok = get_csrf(guest.get(f"/r/{slug}?lang={lang}").get_data(as_text=True))
    r = guest.post(f"/r/{slug}/claim/{item_id}", data=dict(
        csrf_token=tok, guest_name="Rivka", guest_email="rivka@example.com", give="cash", form_key=f"k{item_id}{lang}"))
    assert "/g/" in r.location
    return r.location


def _claim():
    return _db().execute("SELECT * FROM claims ORDER BY id DESC").fetchone()


@pytest.mark.parametrize("lang", ["en", "he"])
def test_guest_is_never_told_to_send_zero(client, app_module, rug, lang):
    slug, ids = rug
    guest, T = app_module.app.test_client(), {"en": i18n.T_EN, "he": i18n.T_HE}[lang]
    gift_window = guest.get(f"/r/{slug}?lang={lang}").get_data(as_text=True)
    assert gift_window.count(T["claim_cash_open"].replace("'", "&#39;")) == 1   # the rug only
    url = _give(guest, slug, ids["Rug"], lang)
    assert _claim()["amount_minor"] is None
    page = guest.get(url).get_data(as_text=True)
    assert "₪0" not in page and T["claim_cash_open"].replace("'", "&#39;") in page
    assert T["guest_reserved_note_cash_open"] in page and 'name="amount"' in page
    mail = _db().execute("SELECT body FROM mail_outbox WHERE to_addr='rivka@example.com'").fetchone()["body"]
    assert "₪0" not in mail and T["mail_guest_next_cash_open"] in mail
    assert "₪0" not in client.get(f"/dashboard?lang={lang}").get_data(as_text=True)


def test_a_priced_gift_keeps_its_amount(app_module, rug):
    slug, ids = rug
    guest = app_module.app.test_client()
    url = _give(guest, slug, ids["Bowl"])
    page = guest.get(url).get_data(as_text=True)
    assert "₪120" in page and 'name="amount"' not in page
    # an amount posted by hand can't change what the couple listed
    guest.post(url + "/report", data=dict(csrf_token=get_csrf(page), amount="5", currency="USD"))
    assert (_claim()["amount_minor"], _claim()["currency"], _claim()["status"]) == (12000, "ILS", "reported")


def test_guest_says_what_they_sent(client, app_module, rug):
    slug, ids = rug
    guest = app_module.app.test_client()
    url = _give(guest, slug, ids["Rug"])
    tok = get_csrf(guest.get(url).get_data(as_text=True))
    for bad in ("lots", "-5"):
        r = guest.post(url + "/report", data=dict(csrf_token=tok, amount=bad, currency="USD"), follow_redirects=True)
        assert i18n.T_EN["guest_amount_bad"].replace("'", "&#39;") in r.get_data(as_text=True)
        assert _claim()["status"] == "reserved"
    guest.post(url + "/report", data=dict(csrf_token=tok, amount="50", currency="USD"))
    assert (_claim()["amount_minor"], _claim()["currency"], _claim()["status"]) == (5000, "USD", "reported")
    assert "$50" in client.get("/dashboard").get_data(as_text=True)


def test_the_amount_can_stay_empty(client, app_module, rug):
    slug, ids = rug
    guest = app_module.app.test_client()
    url = _give(guest, slug, ids["Rug"])
    tok = get_csrf(guest.get(url).get_data(as_text=True))
    guest.post(url + "/report", data=dict(csrf_token=tok, amount="", currency="ILS"))
    assert (_claim()["amount_minor"], _claim()["status"]) == (None, "reported")
    for page in ("/dashboard", "/dashboard/thanks"):
        assert "₪0" not in client.get(page).get_data(as_text=True)


@pytest.mark.parametrize("lang", ["en", "he"])
def test_several_gifts_one_without_a_price(client, app_module, rug, lang):
    slug, ids = rug
    guest, T = app_module.app.test_client(), {"en": i18n.T_EN, "he": i18n.T_HE}[lang]
    esc = lambda key: T[key].replace("'", "&#39;")
    page = guest.get(f"/r/{slug}/basket?items={ids['Rug']}&lang={lang}").get_data(as_text=True)
    assert "₪0" not in page and esc("claim_cash_open") in page
    page = guest.get(f"/r/{slug}/basket?items={ids['Rug']},{ids['Bowl']}&lang={lang}").get_data(as_text=True)
    assert esc("basket_total_open") in page
    r = guest.post(f"/r/{slug}/basket", data=dict(
        csrf_token=get_csrf(page), form_key="b1", guest_name="Rivka", guest_email="rivka@example.com",
        item=[ids["Rug"], ids["Bowl"]]), follow_redirects=True)
    page = r.get_data(as_text=True)
    assert "/b/" in r.request.path and not re.search(r"₪0\b", page)
    assert esc("bpage_any_amount") in page and esc("basket_total_open") in page and "₪120" in page
    mails = [m["body"] for m in _db().execute("SELECT body FROM mail_outbox")]
    assert len(mails) == 2 and not any(re.search(r"₪0\b", m) for m in mails)
    assert any(T["basket_line_cash_open"].format(item="Rug") in m for m in mails)


def test_old_rows_saved_as_zero_are_cleared(app_module, client, rug):
    slug, ids = rug
    _give(app_module.app.test_client(), slug, ids["Rug"])
    db = _db()
    db.execute("UPDATE claims SET amount_minor=0")
    app_module.ob_db._m058_cash_without_a_price(db)
    assert db.execute("SELECT amount_minor FROM claims").fetchone()[0] is None
