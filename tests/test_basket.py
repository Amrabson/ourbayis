"""Registry v6: several gifts in one go (/r/<slug>/basket) and their one private page (/b/<token>)."""
import re
import sqlite3
import subprocess
import sys

import pytest

import i18n
from conftest import BASE, add_item, create_registry, get_csrf, get_form_key, signup
from test_p2 import _db


@pytest.fixture
def shop(client, app_module):
    """A couple with three store gifts and one with no store link; (guest client, slug, {name: id})."""
    signup(client)
    create_registry(client)
    db = _db()
    db.execute("UPDATE registries SET visibility='public', delivery_note='12 Rechov Yafo, Jerusalem'")
    db.commit()
    add_item(client, "Kettle", "200", "https://ksp.co.il/web/item/1")
    add_item(client, "Platta", "300", "https://ksp.co.il/web/item/2")
    add_item(client, "Towels", "150", "https://www.ikea.com/il/he/p/3")
    ids = {r["name"]: r["id"] for r in db.execute("SELECT id, name FROM registry_items")}
    db.execute("UPDATE registry_items SET store='KSP' WHERE name IN ('Kettle', 'Platta')")
    db.execute("UPDATE registry_items SET store='IKEA', qty_wanted=4 WHERE name='Towels'")
    db.commit()
    slug = db.execute("SELECT slug FROM registries").fetchone()[0]
    return app_module.app.test_client(), slug, ids


def _pay_link():
    db = _db()
    db.execute("UPDATE registries SET paypal_url='https://paypal.me/sarahdovid'")
    db.commit()


def _open(guest, slug, ids, lang="en"):
    return guest.get(f"/r/{slug}/basket?items={','.join(map(str, ids))}&lang={lang}").get_data(as_text=True)


def _send(guest, slug, ids, page=None, **extra):
    page = page or _open(guest, slug, ids)
    data = dict(csrf_token=get_csrf(page), form_key=get_form_key(page), item=[str(i) for i in ids],
                guest_name="Aunt Rivka", guest_email="aunt@example.com", message="Mazel tov!")
    data.update(extra)
    return guest.post(f"/r/{slug}/basket", data=data)


def _claims():
    return _db().execute("SELECT * FROM claims ORDER BY id").fetchall()


def _token(resp):
    return re.search(r"/b/([^/?]+)", resp.headers["Location"]).group(1)


def test_several_gifts_reserved_together_with_one_link_and_two_emails(shop):
    guest, slug, ids = shop
    page = _open(guest, slug, [ids["Kettle"], ids["Towels"]])
    own = page[page.index('class="basket-list"'):page.index('class="basket-total"')]   # (below it: "Also from KSP")
    assert "Kettle" in own and "Towels" in own and "Platta" not in own and "₪350" in page
    r = _send(guest, slug, [ids["Kettle"], ids["Towels"]], page, **{"qty_%d" % ids["Towels"]: "2"})
    assert r.status_code == 302 and "/b/" in r.headers["Location"]
    claims = _claims()
    assert [(c["qty"], c["kind"], c["status"]) for c in claims] == [(1, "item", "reserved"), (2, "item", "reserved")]
    assert claims[0]["group_id"] == claims[1]["group_id"] is not None
    assert [c["message"] for c in claims] == ["Mazel tov!", ""]     # once, or the keepsake would repeat it
    mails = _db().execute("SELECT to_addr, subject, body FROM mail_outbox ORDER BY id").fetchall()
    assert [m["to_addr"] for m in mails] == ["a@b.com", "aunt@example.com"]
    assert mails[0]["subject"] == "Aunt Rivka reserved 2 gifts"
    assert "• Kettle — from KSP\n• Towels ×2 — from IKEA" in mails[0]["body"] and "Mazel tov!" in mails[0]["body"]
    token = _token(r)
    assert f"/b/{token}" in mails[1]["body"] and "12 Rechov Yafo" in mails[1]["body"]
    assert token not in str([tuple(x) for x in _db().execute("SELECT * FROM claim_groups")])  # only its hash is kept


def test_private_page_groups_by_store_and_keeps_money_together(shop):
    guest, slug, ids = shop
    _pay_link()
    r = _send(guest, slug, list(ids.values()), **{"give_%d" % ids["Towels"]: "cash", "qty_%d" % ids["Towels"]: "3"})
    resp = guest.get(f"/b/{_token(r)}")
    html = resp.get_data(as_text=True)
    assert resp.headers["Cache-Control"] == "no-store" and 'content="noindex' in html
    assert "KSP: 2 gifts" in html and "12 Rechov Yafo" in html
    assert "₪450" in html and "paypal.me/sarahdovid" in html   # 3 × ₪150, through the couple's own link
    assert html.count("/go/") == 2 or html.count('target="_blank" rel="nofollow sponsored') == 2
    he = guest.get(f"/b/{_token(r)}?lang=he").get_data(as_text=True)
    assert "שתי מתנות מ-KSP" in he and "המתנות שלכם" in he


def test_report_some_then_cancel_one_keeps_the_message(shop):
    guest, slug, ids = shop
    token = _token(_send(guest, slug, list(ids.values())))
    a, b, c = [x["id"] for x in _claims()]
    csrf = get_csrf(guest.get(f"/b/{token}").get_data(as_text=True))
    guest.post(f"/b/{token}/report", data=dict(csrf_token=csrf, claim=[str(b), str(c)], report_note="Arriving Thursday"))
    rows = {x["id"]: x for x in _claims()}
    assert [rows[i]["status"] for i in (a, b, c)] == ["reserved", "reported", "reported"]
    assert rows[a]["message"] == "" and rows[b]["message"] == "Mazel tov!"   # travels with a gift that is coming
    mail = _db().execute("SELECT subject, body FROM mail_outbox ORDER BY id DESC").fetchone()
    assert "gifts are on their way" in mail["subject"] and "• Platta" in mail["body"] and "Arriving Thursday" in mail["body"]
    assert "Kettle" not in mail["body"]
    guest.post(f"/b/{token}/cancel", data=dict(csrf_token=csrf, claim=str(a)))
    assert _claims()[0]["status"] == "cancelled"
    # nothing left to do: a second report or a cancel of a reported gift changes nothing
    guest.post(f"/b/{token}/cancel", data=dict(csrf_token=csrf, claim=str(b)))
    assert _claims()[1]["status"] == "reported"


def test_cancelling_the_gift_with_the_message_moves_it(shop):
    guest, slug, ids = shop
    token = _token(_send(guest, slug, list(ids.values())))
    csrf = get_csrf(guest.get(f"/b/{token}").get_data(as_text=True))
    guest.post(f"/b/{token}/cancel", data=dict(csrf_token=csrf, claim=str(_claims()[0]["id"])))
    assert [c["message"] for c in _claims()] == ["", "Mazel tov!", ""]


def test_a_gift_taken_meanwhile_reserves_nothing_and_keeps_what_was_typed(shop, app_module):
    guest, slug, ids = shop
    page = _open(guest, slug, list(ids.values()))
    other = app_module.app.test_client()
    assert _send(other, slug, [ids["Platta"]], guest_name="Uncle").status_code == 302
    r = _send(guest, slug, list(ids.values()), page)
    html = r.get_data(as_text=True)
    assert r.status_code == 409 and len(_claims()) == 1
    assert "Already taken: Platta" in html and 'value="Aunt Rivka"' in html and "Mazel tov!</textarea>" in html
    assert f'data-basket-ids="{ids["Kettle"]},{ids["Towels"]}"' in html
    r = _send(guest, slug, [ids["Kettle"], ids["Towels"]], html)
    assert r.status_code == 302 and len(_claims()) == 3


def test_asking_for_more_than_is_left_says_so(shop, app_module):
    guest, slug, ids = shop
    other = app_module.app.test_client()
    _send(other, slug, [ids["Towels"]], guest_name="Uncle", **{"qty_%d" % ids["Towels"]: "3"})
    r = _send(guest, slug, [ids["Kettle"], ids["Towels"]], **{"qty_%d" % ids["Towels"]: "4"})
    assert r.status_code == 409 and "Only 1 left of Towels" in r.get_data(as_text=True) and len(_claims()) == 1


def test_a_basket_of_one_is_an_ordinary_gift(shop):
    guest, slug, ids = shop
    r = _send(guest, slug, [ids["Kettle"]])
    assert "/g/" in r.headers["Location"]
    assert _claims()[0]["group_id"] is None and _claims()[0]["message"] == "Mazel tov!"


def test_sending_the_same_form_twice_lands_on_the_same_page(shop):
    guest, slug, ids = shop
    page = _open(guest, slug, list(ids.values()))
    first, second = (_send(guest, slug, list(ids.values()), page) for _ in range(2))
    assert first.headers["Location"] == second.headers["Location"] and len(_claims()) == 3


@pytest.mark.parametrize("items", ["", "abc", "-1", "999999", "1e9", "99999999999999999999999", ",,,"])
def test_junk_in_the_basket_link_is_an_empty_basket(shop, items):
    guest, slug, _ids = shop
    r = guest.get(f"/r/{slug}/basket?items={items}")
    assert r.status_code == 200 and "Your basket is empty" in r.get_data(as_text=True)


def test_only_giveable_gifts_of_this_registry_get_in(shop, client, app_module):
    guest, slug, ids = shop
    db = _db()
    db.execute("INSERT INTO users (email, name, pw_hash) VALUES ('x@y.com', 'X', 'x')")
    uid = db.execute("SELECT id FROM users WHERE email='x@y.com'").fetchone()[0]
    db.execute("INSERT INTO registries (user_id, slug, title, couple_names, visibility) VALUES (?, 'other', 'Other', 'O', 'public')", (uid,))
    other = db.execute("SELECT id FROM registries WHERE slug='other'").fetchone()[0]
    db.execute("INSERT INTO registry_items (registry_id, name, price_nis, url) VALUES (?, 'Not ours', 10, 'https://a.co')", (other,))
    foreign = db.execute("SELECT id FROM registry_items WHERE name='Not ours'").fetchone()[0]
    db.execute("UPDATE registries SET paypal_url='https://paypal.me/sarahdovid' WHERE slug=?", (slug,))
    db.execute("UPDATE registry_items SET chip_in=1, qty_wanted=1 WHERE name='Platta'")
    db.execute("UPDATE registry_items SET archived=1 WHERE name='Towels'")
    db.commit()
    r = _send(guest, slug, [ids["Kettle"], ids["Platta"], ids["Towels"], foreign])
    html = r.get_data(as_text=True)
    assert "Not ours" not in html and "Towels" not in html and not _claims()
    card = guest.get(f"/r/{slug}?lang=en").get_data(as_text=True)
    assert f'data-basket-add="{ids["Kettle"]}"' in card and f'data-basket-add="{ids["Platta"]}"' not in card


def test_closed_and_draft_registries_take_no_baskets(shop):
    guest, slug, ids = shop
    page = _open(guest, slug, list(ids.values()))
    db = _db()
    db.execute("UPDATE registries SET closed_at=datetime('now')")
    db.commit()
    assert _send(guest, slug, list(ids.values()), page).headers["Location"].endswith(f"/r/{slug}")
    db.execute("UPDATE registries SET closed_at=NULL, visibility='draft'")
    db.commit()
    assert guest.get(f"/r/{slug}/basket?items={ids['Kettle']}").status_code == 404
    assert _send(guest, slug, list(ids.values()), page).status_code == 404 and not _claims()


def test_remove_button_and_missing_name_send_nothing(shop):
    guest, slug, ids = shop
    r = _send(guest, slug, list(ids.values()), remove=str(ids["Kettle"]), guest_name="Aunt")
    html = r.get_data(as_text=True)
    gifts = html[html.index('class="basket-list"'):]              # (over it: "Taken out of your basket: Kettle", with Undo)
    assert r.status_code == 200 and "Kettle" not in gifts and "Platta" in gifts and 'value="Aunt"' in html
    r = _send(guest, slug, list(ids.values()), guest_name="  ")
    assert r.status_code == 400 and "Please add your name" in r.get_data(as_text=True) and not _claims()


def test_honeypot_and_unknown_token(shop):
    guest, slug, ids = shop
    _send(guest, slug, list(ids.values()), website="spam")
    assert not _claims()
    assert guest.get("/b/nope").status_code == 404
    csrf = get_csrf(_open(guest, slug, [ids["Kettle"]]))
    for what in ("report", "cancel", "email"):
        assert guest.post(f"/b/nope/{what}", data=dict(csrf_token=csrf, claim="1", email="a@b.co")).status_code == 404


def test_one_guest_cannot_touch_another_baskets_gifts(shop, app_module):
    guest, slug, ids = shop
    token = _token(_send(guest, slug, [ids["Kettle"], ids["Platta"]]))
    other = app_module.app.test_client()
    _send(other, slug, [ids["Towels"]], guest_name="Uncle")
    theirs = _claims()[-1]["id"]
    csrf = get_csrf(guest.get(f"/b/{token}").get_data(as_text=True))
    guest.post(f"/b/{token}/cancel", data=dict(csrf_token=csrf, claim=str(theirs)))
    guest.post(f"/b/{token}/report", data=dict(csrf_token=csrf, claim=str(theirs)))
    assert _claims()[-1]["status"] == "reserved"


def test_reminder_goes_out_once_per_basket(shop):
    import os
    guest, slug, ids = shop
    _send(guest, slug, list(ids.values()))
    db = _db()
    db.execute("DELETE FROM mail_outbox")
    db.execute("UPDATE claims SET created_at='2020-01-01 00:00:00'")
    db.commit()
    env = dict(os.environ, OB_BASE_URL="https://example.com")
    for _ in range(2):
        subprocess.run([sys.executable, "manage.py", "remind-claims"], cwd=BASE, env=env, check=True, capture_output=True)
    mails = _db().execute("SELECT subject FROM mail_outbox").fetchall()
    assert [m[0] for m in mails] == ["A gentle reminder about your gift: Kettle and 2 more"]


def test_new_strings_are_translated():
    keys = [k for k in i18n.T_EN if k.startswith(("basket_", "bpage_", "mail_reserved_many", "mail_reported_many", "mail_guest_many"))]
    assert len(keys) > 40
    for k in keys:
        he = i18n.T_HE[k]
        assert re.search("[א-ת]", he) or k.endswith("_one"), k
        assert set(re.findall(r"{\w+}", he)) == set(re.findall(r"{\w+}", i18n.T_EN[k])) or k.endswith(("_one", "_two")), k


def test_basket_page_opened_bare_asks_the_browser_for_its_list(shop):
    """Without ?items= the page can't know the basket; it must not tell the browser "empty". A basket that was emptied
    here (the last gift removed) must stay empty."""
    guest, slug, ids = shop
    assert "data-basket-bare" in guest.get(f"/r/{slug}/basket").get_data(as_text=True)
    html = guest.get(f"/r/{slug}/basket?items={ids['Kettle']}").get_data(as_text=True)
    assert "data-basket-bare" not in html
    r = guest.post(f"/r/{slug}/basket", data=dict(csrf_token=get_csrf(html), item=ids["Kettle"], remove=ids["Kettle"]))
    assert "data-basket-bare" not in r.get_data(as_text=True)


# ------------------------------------------------------------------ after sending (scheduled run 3 of 2026-12-24)
@pytest.mark.parametrize("names", [["Kettle", "Towels"], ["Towels"]])
def test_a_sent_basket_is_emptied_under_the_name_the_registry_uses(shop, names):
    """The registry keeps the basket by registry id; the page after sending must empty that same one, for one gift too,
    or the guest is told the gifts they just gave are still waiting to be sent."""
    guest, slug, ids = shop
    key = re.search(r'data-basket="([^"]+)"', guest.get(f"/r/{slug}").get_data(as_text=True)).group(1)
    r = _send(guest, slug, [ids[n] for n in names])
    page = guest.get(r.headers["Location"]).get_data(as_text=True)
    assert f'data-basket-sync="{key}" data-basket-ids=""' in page
    # opened again later it leaves a new basket alone
    assert "data-basket-sync" not in guest.get(r.headers["Location"].split("?")[0]).get_data(as_text=True)


def test_a_gift_given_on_its_own_leaves_the_basket_alone(shop):
    guest, slug, ids = shop
    page = guest.get(f"/r/{slug}").get_data(as_text=True)
    r = guest.post(f"/r/{slug}/claim/{ids['Kettle']}", data=dict(csrf_token=get_csrf(page), guest_name="Rivka", kind="buy", qty=1))
    assert "data-basket-sync" not in guest.get(r.headers["Location"]).get_data(as_text=True)


def test_a_store_picture_that_fails_leaves_its_drawing(shop):
    """app.js hides a picture that doesn't load; the drawing after it holds the column, or the text falls into it."""
    guest, slug, ids = shop
    db = _db()
    db.execute("UPDATE registry_items SET image='https://ksp.co.il/shop/items/512/1.jpg'")
    db.commit()
    basket = _open(guest, slug, [ids["Kettle"], ids["Towels"]]).split('class="basket-total"')[0]
    sent = guest.get(_send(guest, slug, [ids["Kettle"], ids["Towels"]]).headers["Location"]).get_data(as_text=True)
    for page in (basket, sent):
        assert len(re.findall(r'<img class="basket-thumb"[^>]*><span class="basket-thumb basket-thumb-ill pic-alt"', page)) == 2
