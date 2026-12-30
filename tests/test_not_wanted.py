# -*- coding: utf-8 -*-
"""A gift comes off the registry while a guest has it reserved: the couple removed it, or closed or hid the registry (2026-12-29).
Nobody told the guest, who bought it after all, and we even sent them a reminder to. The overview asks the couple now, and the guest
hears when they don't want it any more (app.holds_in_doubt)."""
import re
from html import unescape

import pytest

import i18n
from conftest import add_item, get_csrf
from test_basket_order import _admin, _reqs, _send, shop as order_shop  # noqa: F401  (a fixture)
from test_find_gift import _basket, _db, _give, _remind, esc, shop  # noqa: F401  (a fixture)
from test_hold_ran_out import _lapse
from test_may_come_twice import _report, _speak, _table


def text(r):
    return r.get_data(as_text=True)


def press(client, url, **data):
    return unescape(text(client.post(url, data=dict(data, csrf_token=get_csrf(text(client.get("/account")))), follow_redirects=True)))


def remove(client, item_id, **headers):
    return client.post(f"/registry/items/{item_id}/update", headers=headers,
                       data=dict(csrf_token=get_csrf(text(client.get("/account"))), delete="1"))


def hide(client):
    _db().execute("UPDATE registries SET visibility='draft', is_public=0")


def asked(client):
    """The part of the overview that asks, or ""."""
    m = re.search(r'<section[^>]* id="holds".*?</section>', text(client.get("/dashboard")), re.S)
    return unescape(m.group(0)) if m else ""


def claims():
    return {r["id"]: r["status"] for r in _db().execute("SELECT id, status FROM claims")}


def mails(to="rivka@example.com"):
    return _db().execute("SELECT * FROM mail_outbox WHERE to_addr=? ORDER BY id", (to,)).fetchall()


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_couple_is_asked_and_the_guest_is_told(client, app_module, shop, lang):  # noqa: F811
    slug, ids = shop
    T = _table(lang)
    guest, page = _give(app_module, slug, ids["Bowl"])
    _speak(client, lang)
    assert asked(client) == ""                                       # still on the registry: nothing to ask
    r = remove(client, ids["Bowl"], **{"X-Requested-With": "fetch"})
    assert r.get_json()["message"] == T["removed_held"].format(item="Bowl", names="Rivka")
    box = asked(client)
    assert T["holds_h_one"] in box and T["holds_removed_single"] in box and "Rivka" in box and T["holds_no"] in box
    assert re.search(r'class="couple-n">1<', text(client.get("/registry/items")))       # and the menu counts it
    before = len(mails())
    done = press(client, "/dashboard/holds", id="1", do="off")
    assert T["holds_told"].split("{")[0] in done and asked(client) == "" and claims() == {1: "cancelled"}
    mail = mails()[before:]
    assert len(mail) == 1 and mail[0]["subject"].startswith(T["mail_guest_released_subj"].split("{")[0])
    assert f"/r/{slug}" in mail[0]["body"]                                               # the registry is open: something else there
    assert T["guest_released_note"] in unescape(text(guest.get(page + "?lang=" + lang)))


def test_they_still_want_it(client, app_module, shop, monkeypatch):  # noqa: F811
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    remove(client, ids["Bowl"])
    _db().execute("UPDATE claims SET created_at=datetime('now', '-6 days')")
    n = len(mails())
    _remind(monkeypatch)
    assert len(mails()) == n                 # not asked to buy what may not be wanted
    assert "Nothing changes for Rivka." in press(client, "/dashboard/holds", id="1", do="keep")
    assert asked(client) == "" and claims() == {1: "reserved"}
    assert "You removed this gift from your registry." in text(client.get("/dashboard"))
    _remind(monkeypatch)
    assert len(mails()) == n + 1             # now it's an ordinary reservation


@pytest.mark.parametrize("lang,says", [("en", "₪200 toward Bowl"), ("he", "עבור Bowl")])
def test_money_toward_a_gift_is_named_as_that(client, app_module, shop, lang, says):  # noqa: F811
    """It said "Rivka: Bowl", as if she was going to buy the whole of it."""
    slug, ids = shop
    _db().execute("UPDATE registries SET paypal_url='https://paypal.me/example'")
    _db().execute("UPDATE registry_items SET chip_in=1, price_nis=900")
    guest = app_module.app.test_client()
    guest.post(f"/r/{slug}/claim/{ids['Bowl']}", data=dict(
        csrf_token=get_csrf(text(guest.get(f"/r/{slug}"))), form_key="c1", guest_name="Rivka", guest_email="rivka@example.com",
        give="chip", chip_amount="200"))
    assert _db().execute("SELECT kind FROM claims").fetchone()["kind"] == "chip"
    remove(client, ids["Bowl"])
    _speak(client, lang)
    assert says in asked(client)


def test_back_on_the_registry_nothing_is_asked(client, app_module, shop):  # noqa: F811
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    remove(client, ids["Bowl"])
    assert asked(client)
    press(client, f"/registry/items/{ids['Bowl']}/restore")
    assert asked(client) == ""


def test_only_what_a_guest_still_means_to_give(client, app_module, shop):  # noqa: F811
    """Not one that's on its way, one whose time ran out, or one the couple wrote down themselves after a phone call."""
    slug, ids = shop
    guest, page = _give(app_module, slug, ids["Bowl"])
    _report(guest, page)
    _give(app_module, slug, ids["Kettle"], email="dina@example.com", name="Dina")
    _lapse(where="guest_name='Dina'")
    add_item(client, name="Lamp", price_nis="90", url="https://example.com/lamp")
    lamp = _db().execute("SELECT id FROM registry_items WHERE name='Lamp'").fetchone()["id"]
    press(client, "/registry/told", name="Aunt Miriam", gift=str(lamp))
    assert list(claims().values()) == ["reported", "reserved", "reserved"]
    for item in [*ids.values(), lamp]:
        remove(client, item)
    assert _db().execute("SELECT COUNT(*) FROM registry_items WHERE archived=1").fetchone()[0] == 3
    assert asked(client) == ""
    press(client, "/registry/close")
    assert asked(client) == ""


def test_a_closed_registry_asks_about_all_of_them(client, app_module, shop):  # noqa: F811
    """Everything in one answer, and one email to each guest; it doesn't send them to a registry they can't choose from."""
    slug, ids = shop
    _basket(app_module, slug, list(ids.values()))
    add_item(client, name="Lamp", price_nis="90", url="https://example.com/lamp")
    lamp = _db().execute("SELECT id FROM registry_items WHERE name='Lamp'").fetchone()["id"]
    _give(app_module, slug, lamp, email="", name="Dina")
    r = client.post("/registry/close", data=dict(csrf_token=get_csrf(text(client.get("/account"))), back="edit"))
    assert r.location.endswith("/dashboard#holds")
    box = asked(client)
    assert "3 gifts are still reserved" in box and "before you closed the registry" in box and "no email address" in box
    n = len(mails())
    done = press(client, "/dashboard/holds", id=["1", "2", "3"], do="off")
    assert "We emailed Rivka." in done and "We have no email address for Dina" in done
    assert set(claims().values()) == {"cancelled"} and len(mails()) == n + 1
    mail = mails()[-1]
    assert mail["subject"].startswith("Your reservations were released") and "and 1 more" in mail["body"] and "/r/" not in mail["body"]
    # with nothing to ask, closing from the settings stays there
    press(client, "/registry/reopen")
    r = client.post("/registry/close", data=dict(csrf_token=get_csrf(text(client.get("/account"))), back="edit"))
    assert r.location.endswith("/registry/edit#rf-close")


def test_a_hidden_registry(client, app_module, shop, monkeypatch):  # noqa: F811
    """Nobody can open it, so the guest's own page and emails don't lead there, and nobody is reminded to buy."""
    slug, ids = shop
    guest, page = _give(app_module, slug, ids["Bowl"])
    basket = app_module.app.test_client()
    p = text(basket.get(f"/r/{slug}/ask"))
    basket.post(f"/r/{slug}/ask", data=dict(csrf_token=get_csrf(p), name="Dina", email="dina@example.com", body="Which colour?", form_key="q1"))
    hide(client)
    assert "before you hid the registry" in asked(client)
    for path in [page] + [u for u in re.findall(r"/q/[\w.-]+", " ".join(m["body"] for m in mails("dina@example.com")))][:1]:
        for link in set(re.findall(r'href="(/[^"#?]*)', text(guest.get(path)))):
            assert guest.get(link).status_code != 404, (path, link)
    _db().execute("UPDATE claims SET created_at=datetime('now', '-6 days')")
    n = len(mails())
    _remind(monkeypatch)
    assert len(mails()) == n
    press(client, "/claim/1/cancel")
    assert len(mails()) == n + 1 and "/r/" not in mails()[-1]["body"]


def test_no_email_address_is_said(client, app_module, shop):  # noqa: F811
    """"The gift is available again", and the guest who left no address went on to buy it."""
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"], email="", name="Dina")
    done = press(client, "/claim/1/cancel")
    assert "available again" in done and "We have no email address for Dina" in done
    _give(app_module, slug, ids["Bowl"], email="", name="Miri")
    remove(client, ids["Bowl"])
    assert "No, cancel it" in asked(client) and "No, tell them" not in asked(client)
    done = press(client, "/claim/2/cancel")
    assert "available again" not in done and "Reservation cancelled." in done and "for Miri" in done


def test_answered_already(client, app_module, shop):  # noqa: F811
    slug, ids = shop
    guest, page = _give(app_module, slug, ids["Bowl"])
    remove(client, ids["Bowl"])
    _report(guest, page)                                             # the guest was quicker
    n = len(mails())
    assert "the guest has just bought it" in press(client, "/dashboard/holds", id="1", do="off")
    assert claims() == {1: "reported"} and len(mails()) == n


def test_only_their_own(client, app_module, shop):  # noqa: F811
    from conftest import create_registry, signup
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    remove(client, ids["Bowl"])
    other = app_module.app.test_client()
    signup(other, "other@example.com")
    create_registry(other, title="Theirs")
    press(other, "/dashboard/holds", id="1", do="off")
    assert claims() == {1: "reserved"}
    assert client.post("/dashboard/holds", data=dict(id="1", do="off")).status_code == 400   # and never without the token


def test_gifts_we_were_asked_to_order(client, order_shop):  # noqa: F811
    """An unpaid order of three gifts and a registry that closed: one email to the guest, and the order is off. A paid one isn't asked about."""
    guest, slug, ids = order_shop
    names = ["Kettle", "Platta", "Towels"]
    _send(guest, slug, [ids[n] for n in names], ["order"] * 3)
    assert {r["status"] for r in _reqs()} == {"new"} and len(_reqs()) == 3
    _db().execute("UPDATE concierge_requests SET status='paid' WHERE id=(SELECT MIN(id) FROM concierge_requests)")
    press(client, "/registry/close")
    box = asked(client)
    assert "2 gifts are still reserved" in box
    n = len(mails("aunt@example.com"))
    press(client, "/dashboard/holds", id=re.findall(r'name="id" value="(\d+)"', box), do="off")
    assert sorted(r["status"] for r in _reqs()) == ["cancelled", "cancelled", "paid"]
    new = mails("aunt@example.com")[n:]
    assert len(new) == 1 and "closed their registry" in new[0]["body"] and "and 1 more" in new[0]["body"]


def test_we_hear_about_a_gift_we_were_paid_for(client, app_module, order_shop, monkeypatch):  # noqa: F811
    """The couple isn't asked about that one: there's money to give back. We'd have ordered it all the same."""
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", "owner@example.com")
    monkeypatch.setattr(app_module, "CONCIERGE_TO", "")
    guest, slug, ids = order_shop
    _send(guest, slug, [ids["Kettle"], ids["Towels"]], ["order"] * 2)
    paid, unpaid = [r["id"] for r in _reqs()]
    _db().execute("UPDATE concierge_requests SET status='paid' WHERE id=?", (paid,))
    n = len(mails("owner@example.com"))
    for name in ("Kettle", "Towels"):
        remove(client, ids[name])
    mail, = mails("owner@example.com")[n:]
    assert mail["subject"] == "Concierge #%d: the couple removed the gift" % paid and "Ask the couple before you order it" in mail["body"]
    box = asked(client)
    assert "Towels" in box and "Kettle" not in box
    admin = _admin(app_module)
    page = lambda i: text(admin.get("/admin/concierge/%d" % i))  # noqa: E731
    assert "Ask them before you order it." in page(paid) and "wait for that before you quote it" in page(unpaid)
    press(client, "/dashboard/holds", id=str(_reqs()[1]["claim_id"]), do="keep")
    assert "removed this gift from their registry" not in page(unpaid)


@pytest.mark.parametrize("lang", ["en", "he"])
def test_deleting_the_account_tells_the_guests(client, app_module, shop, lang):  # noqa: F811
    slug, ids = shop
    T = _table(lang)
    _basket(app_module, slug, list(ids.values()))
    _speak(client, lang)
    assert T["account_delete_held_two" if lang == "he" else "account_delete_held"].format(n=2) in unescape(text(client.get("/account")))
    n = len(mails())
    press(client, "/account/delete", current_password="password1")
    assert claims() == {}
    new = mails()[n:]
    assert len(new) == 1 and new[0]["subject"].startswith(T["mail_guest_released_many_subj"].split("{")[0]) and "/r/" not in new[0]["body"]


def test_strings_in_both_languages():
    keys = [k for k in i18n.T_EN if k.startswith(("holds_", "account_delete_held", "mail_guest_released", "mail_released_"))]
    assert len(keys) > 25
    for k in keys + ["removed_held", "dash_off_reg", "dash_release_confirm_off", "claim_released_off"]:
        en, he = i18n.T_EN[k], i18n.T_HE[k]
        assert re.search("[א-ת]", he) and not re.search("[א-ת]", en)
        assert set(re.findall(r"{\w+}", en)) - {"{n}"} == set(re.findall(r"{\w+}", he)) - {"{n}"}, k
