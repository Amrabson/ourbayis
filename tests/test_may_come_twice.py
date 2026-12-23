# -*- coding: utf-8 -*-
"""A gift that may come twice (2026-12-23): reported after the hold ran out while another guest is giving it. The couple
reads it in the email and on the dashboard. Also: the several-gifts email asked for again never lists a gift that isn't
held any more."""
import pytest

import i18n
from conftest import get_csrf
from test_find_gift import _basket, _db, _give, esc, shop  # noqa: F401 (shop is a fixture)
from test_hold_ran_out import _claims, _lapse

STRINGS = ("dash_over_note", "mail_reported_twice", "mail_guest_many_again_body")


def _table(lang):
    return {"en": i18n.T_EN, "he": i18n.T_HE}[lang]


def _couple(client, action, claim_id):
    tok = get_csrf(client.get("/dashboard").get_data(as_text=True))
    return client.post(f"/claim/{claim_id}/{action}", data=dict(csrf_token=tok),
                       follow_redirects=True).get_data(as_text=True)


def _report(guest, url, **data):
    tok = get_csrf(guest.get(url).get_data(as_text=True))
    return guest.post(url + "/report", data=dict(csrf_token=tok, **data))


def _last_mail():
    return _db().execute("SELECT * FROM mail_outbox ORDER BY id DESC").fetchone()


def _speak(client, lang):
    client.get(f"/?lang={lang}")
    _db().execute("UPDATE users SET lang=?", (lang,))
    _db().execute("UPDATE claims SET lang=?", (lang,))


@pytest.mark.parametrize("lang", ["en", "he"])
def test_a_gift_that_may_come_twice(client, app_module, shop, lang):
    slug, ids = shop
    T = _table(lang)
    guest, url = _give(app_module, slug, ids["Bowl"])
    _lapse()
    _give(app_module, slug, ids["Bowl"], email="", name="Leah")
    _speak(client, lang)
    assert esc(T["dash_over_note"]) not in client.get("/dashboard").get_data(as_text=True)
    _report(guest, url, report_note="Order 55")
    assert T["mail_reported_twice"].format(item="Bowl") in _last_mail()["body"] and "Order 55" in _last_mail()["body"]
    assert client.get("/dashboard").get_data(as_text=True).count(esc(T["dash_over_note"])) == 2
    _couple(client, "cancel", _claims()["Leah"]["id"])
    assert esc(T["dash_over_note"]) not in client.get("/dashboard").get_data(as_text=True)


def test_late_but_nobody_else_has_it(client, app_module, shop):
    slug, ids = shop
    guest, url = _give(app_module, slug, ids["Bowl"])
    _lapse()
    _report(guest, url)
    assert "come twice" not in _last_mail()["body"]
    assert i18n.T_EN["dash_over_note"] not in client.get("/dashboard").get_data(as_text=True)


def test_several_gifts_name_only_the_one_that_may_come_twice(app_module, shop):
    slug, ids = shop
    _basket(app_module, slug, [ids["Bowl"], ids["Kettle"]])
    _lapse()
    _give(app_module, slug, ids["Bowl"], email="", name="Leah")
    guest, path = _basket_page(app_module)
    tok = get_csrf(guest.get(path).get_data(as_text=True))
    guest.post(path + "/report", data=dict(csrf_token=tok, claim=[r[0] for r in _db().execute(
        "SELECT id FROM claims WHERE guest_name='Rivka'")]))
    assert i18n.T_EN["mail_reported_twice"].format(item="Bowl") in _last_mail()["body"]


def test_late_report_taken_back_after_others_started_chipping_in(app_module, shop):
    """Run 1 of 2026-12-23 sent it back to expired only when another guest had the whole gift."""
    slug, ids = shop
    guest, url = _give(app_module, slug, ids["Bowl"])
    _lapse()
    _db().execute("INSERT INTO claims (registry_id, item_id, guest_name, qty, kind, status, amount_minor, currency)"
                  " SELECT registry_id, item_id, 'Leah', 0, 'chip', 'reported', 4000, 'ILS' FROM claims")
    _report(guest, url)
    assert i18n.T_EN["mail_reported_twice"].format(item="Bowl") in _last_mail()["body"]
    tok = get_csrf(guest.get(url).get_data(as_text=True))
    guest.post(url + "/not-yet", data=dict(csrf_token=tok))
    assert _claims()["Rivka"]["status"] == "expired"


def _basket_page(app_module):
    guest = app_module.app.test_client()
    gid = _db().execute("SELECT id FROM claim_groups").fetchone()[0]
    with app_module.app.test_request_context("/"):
        return guest, "/b/" + app_module.gift_page_token(None, gid)


def _email_again(app_module, lang):
    guest, path = _basket_page(app_module)
    tok = get_csrf(guest.get(path + "?lang=" + lang).get_data(as_text=True))
    guest.post(path + "/email", data=dict(csrf_token=tok, email="rivka@example.com"))
    return _last_mail()["body"]


@pytest.mark.parametrize("lang", ["en", "he"])
def test_several_gifts_email_lists_only_what_is_held(app_module, shop, lang):
    slug, ids = shop
    many, again = (_table(lang)[k].split("{")[0] for k in ("mail_guest_many_body", "mail_guest_many_again_body"))
    _basket(app_module, slug, [ids["Bowl"], ids["Kettle"]])
    body = _email_again(app_module, lang)
    assert body.startswith(many) and "Bowl" in body and "Kettle" in body
    _lapse(where="item_id=%d" % ids["Bowl"])
    body = _email_again(app_module, lang)
    assert body.startswith(many) and "Bowl" not in body and "Kettle" in body
    _db().execute("UPDATE claims SET status='reported' WHERE item_id=?", (ids["Kettle"],))
    body = _email_again(app_module, lang)
    assert body.startswith(again) and "Bowl" in body and "Kettle" in body and "{" not in body


def test_every_string_in_both_languages():
    for key in STRINGS:
        assert i18n.T_EN[key] and i18n.T_HE[key] and i18n.T_EN[key] != i18n.T_HE[key], key
    for key in ("guest_save_link_hint", "bpage_save_hint"):   # "Find your gift" is another way back
        assert "only way" not in i18n.T_EN[key] and "היחידה" not in i18n.T_HE[key]
