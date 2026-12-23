# -*- coding: utf-8 -*-
"""The couple changes the delivery address after guests were given it (2026-12-23): the dashboard says who may not have it
and can email them the new one. Also: an address written only in Hebrew is an address for English guests too."""
import pytest

import i18n
from conftest import add_item, get_csrf
from test_arrived_undo import _couple
from test_find_gift import _basket, _db, _give, _paths, esc, shop  # noqa: F401 (shop is a fixture)
from test_hold_ran_out import _claims, _lapse
from test_may_come_twice import _report, _speak, _table

STRINGS = [k for k in i18n.T_EN if k.startswith(("address_", "mail_address_"))]


def _move(client, address="Rechov Rashi 5, Yerushalayim", **data):
    """Save the registry form with this address; returns the dashboard it leads to."""
    reg = _db().execute("SELECT * FROM registries").fetchone()
    form = {k: reg[k] or "" for k in ("title", "couple_names", "event_type", "event_date", "visibility", "delivery_note_he",
                                      "paypal_url", "stripe_url", "bit_url")}
    form.update(data, delivery_note=address, csrf_token=get_csrf(client.get("/registry/edit").get_data(as_text=True)))
    return client.post("/registry/edit", data=form, follow_redirects=True).get_data(as_text=True)


def _press(client, do):
    tok = get_csrf(client.get("/dashboard").get_data(as_text=True))
    return client.post("/dashboard/new-address", data=dict(csrf_token=tok, do=do),
                       follow_redirects=True).get_data(as_text=True)


def _sent(T):
    subject = T["mail_address_subj"].split("{")[0]
    return [m for m in _db().execute("SELECT * FROM mail_outbox ORDER BY id") if m["subject"].startswith(subject)]


@pytest.mark.parametrize("lang", ["en", "he"])
def test_guests_hear_the_new_address(client, app_module, shop, lang):
    slug, ids = shop
    T = _table(lang)
    add_item(client, name="Towels", price_nis="90", url="https://example.com/towels")
    _move(client, "Old street 1")
    guest, _url = _give(app_module, slug, ids["Bowl"])
    towels = _db().execute("SELECT id FROM registry_items WHERE name='Towels'").fetchone()[0]
    _give(app_module, slug, towels, email="Rivka@example.com")
    _give(app_module, slug, ids["Kettle"], email="", name="Leah")
    _speak(client, lang)
    page = _move(client)
    assert esc(T["address_changed_h"]) in page and esc(T["address_changed_btn"]) in page
    assert esc(i18n.t_count("address_changed_b", 2, lang).format(n=2, names="Rivka, Leah")) in page
    assert esc(T["address_changed_noemail"].format(names="Leah")) in page
    page = _press(client, "mail")
    assert esc(T["address_told_one"]) in page and esc(T["address_changed_h"]) not in page
    mail, = _sent(T)     # two gifts, one address, one email
    assert mail["to_addr"].lower() == "rivka@example.com" and "Rechov Rashi 5" in mail["body"] and "{" not in mail["body"]
    assert "Bowl" in mail["body"] and "Towels" in mail["body"]
    paths = _paths(mail["body"])
    assert len(paths) == 2 and all("Rechov Rashi 5" in guest.get(p).get_data(as_text=True) for p in paths)
    _press(client, "mail")      # a second press, or an old tab
    assert len(_sent(T)) == 1


def test_gifts_given_together_get_one_link(client, app_module, shop):
    slug, ids = shop
    _basket(app_module, slug, [ids["Bowl"], ids["Kettle"]])
    _move(client)
    _press(client, "mail")
    mail, = _sent(i18n.T_EN)
    path, = _paths(mail["body"])
    assert path.startswith("/b/") and "Bowl" in mail["body"] and "Kettle" in mail["body"]


def test_only_guests_with_something_to_send(client, app_module, shop):
    slug, ids = shop
    head = esc(i18n.T_EN["address_changed_h"])
    assert head not in _move(client, "Street 1")            # nobody reserved anything
    guest, url = _give(app_module, slug, ids["Bowl"])
    _db().execute("UPDATE registries SET preferences_json='{}'")
    assert head not in _move(client, "Street 1 \r\n")       # the same address
    assert head not in _move(client, "")                    # no new one to tell
    assert head in _move(client, "Street 2")
    _report(guest, url)
    assert head in client.get("/dashboard").get_data(as_text=True)     # on its way, maybe to the old address
    cid = _claims()["Rivka"]["id"]
    assert head not in _couple(client, "confirm", cid)
    _db().execute("UPDATE claims SET status='reserved'")
    assert head in client.get("/dashboard").get_data(as_text=True)
    _lapse()
    assert head not in client.get("/dashboard").get_data(as_text=True)


@pytest.mark.parametrize("sql", ["UPDATE claims SET created_at=datetime('now', '+1 minute')",     # saw the new one
                                 "UPDATE claims SET kind='cash', amount_minor=12000",             # nothing to deliver
                                 "INSERT INTO concierge_requests (status, claim_id, item_price_nis, fee_nis, guest_name,"
                                 " guest_email, recipient_name) SELECT 'paid', id, 1, 1, 'R', 'r@example.com', 'x'"
                                 " FROM claims"])                                                 # we order it
def test_guests_who_need_no_email(client, app_module, shop, sql):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    assert esc(i18n.T_EN["address_changed_h"]) in _move(client)
    _db().execute(sql)
    assert esc(i18n.T_EN["address_changed_h"]) not in client.get("/dashboard").get_data(as_text=True)
    _press(client, "mail")
    assert _sent(i18n.T_EN) == []


def test_they_already_know(client, app_module, shop):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    _move(client)
    assert esc(i18n.T_EN["address_changed_h"]) not in _press(client, "known")
    assert _sent(i18n.T_EN) == []


def test_without_email_the_note_has_no_send_button(client, app_module, shop, monkeypatch):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    monkeypatch.delenv("OB_SMTP_HOST")
    page = _move(client)
    assert esc(i18n.T_EN["address_changed_h"]) in page and i18n.T_EN["address_changed_btn"] not in page


def test_only_the_couple(client, app_module, shop):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    _move(client)
    stranger = app_module.app.test_client()
    tok = get_csrf(stranger.get("/login").get_data(as_text=True))
    assert "/login" in stranger.post("/dashboard/new-address", data=dict(csrf_token=tok, do="mail")).location
    client.post("/dashboard/new-address", data=dict(do="mail"))     # no form token
    assert _sent(i18n.T_EN) == []


def test_a_hebrew_only_address_reaches_english_guests(client, app_module, shop):
    slug, ids = shop
    _move(client, "", delivery_note_he="רחוב רש״י 5")
    guest, url = _give(app_module, slug, ids["Bowl"])
    assert "רחוב רש״י 5" in guest.get(url).get_data(as_text=True)
    assert "רחוב רש״י 5" in _last_mail_to("rivka@example.com")
    _db().execute("UPDATE registry_items SET url='' WHERE name='Bowl'")
    assert "רחוב רש״י 5" in guest.get(url).get_data(as_text=True)       # a gift without a store link


def test_a_hebrew_only_address_on_the_several_gifts_page(client, app_module, shop):
    slug, ids = shop
    _move(client, "", delivery_note_he="רחוב רש״י 5")
    _basket(app_module, slug, [ids["Bowl"], ids["Kettle"]])
    body = _last_mail_to("rivka@example.com")
    assert "רחוב רש״י 5" in body
    path, = _paths(body)
    assert "רחוב רש״י 5" in app_module.app.test_client().get(path).get_data(as_text=True)


def _last_mail_to(address):
    return _db().execute("SELECT body FROM mail_outbox WHERE to_addr=? ORDER BY id DESC", (address,)).fetchone()[0]


def test_every_string_in_both_languages():
    assert len(STRINGS) == 11
    for key in STRINGS:
        assert i18n.T_EN[key] and i18n.T_HE[key] and i18n.T_EN[key] != i18n.T_HE[key], key
