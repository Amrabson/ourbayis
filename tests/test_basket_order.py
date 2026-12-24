"""Gifts we order for a guest from their basket: one form, one quote, one payment (2026-12-24, migration 63)."""
import re

import pytest

import i18n
import ob_delivery
from conftest import add_item, create_registry, get_csrf, get_form_key, signup
from test_concierge import admin_login
from test_p2 import _db


@pytest.fixture
def shop(client, app_module):
    """A couple with two KSP gifts and one from IKEA we can order, and one from a store we can't."""
    signup(client)
    create_registry(client)
    db = _db()
    db.execute("UPDATE registries SET visibility='public', delivery_note='12 Rechov Yafo, Jerusalem',"
               " paypal_url='https://paypal.me/sarahdovid'")
    for key, name, store, price, url in (("t-kettle", "Kettle", "KSP", 200, "https://ksp.co.il/web/item/1"),
                                         ("t-platta", "Platta", "KSP", 1000, "https://ksp.co.il/web/item/2"),
                                         ("t-towels", "Towels", "IKEA", 150, "https://www.ikea.com/il/he/p/3")):
        db.execute("INSERT INTO catalog_items (seed_key, name, category, store, url, price_nis, active)"
                   " VALUES (?,?,'kitchen',?,?,?,1)", (key, name, store, url, price))
    db.commit()
    for name, price, url in (("Kettle", "200", "https://ksp.co.il/web/item/1"),
                             ("Platta", "1000", "https://ksp.co.il/web/item/2"),
                             ("Towels", "150", "https://www.ikea.com/il/he/p/3"),
                             ("Lamp", "90", "https://www.amazon.com/dp/B0")):
        add_item(client, name, price, url)
    db.execute("UPDATE registry_items SET catalog_id=(SELECT c.id FROM catalog_items c WHERE c.name=registry_items.name"
               " AND c.seed_key LIKE 't-%'), store=CASE name WHEN 'Towels' THEN 'IKEA' WHEN 'Lamp' THEN 'Amazon' ELSE 'KSP' END")
    db.execute("UPDATE registry_items SET qty_wanted=4 WHERE name='Towels'")
    db.commit()
    ids = {r["name"]: r["id"] for r in db.execute("SELECT id, name FROM registry_items")}
    slug = db.execute("SELECT slug FROM registries").fetchone()[0]
    return app_module.app.test_client(), slug, ids


def _open(guest, slug, ids, lang="en"):
    return guest.get(f"/r/{slug}/basket?items={','.join(map(str, ids))}&lang={lang}").get_data(as_text=True)


def _post(guest, slug, ids, ways, page=None, **extra):
    page = page or _open(guest, slug, ids)
    data = dict(csrf_token=get_csrf(page), form_key=get_form_key(page), item=[str(i) for i in ids],
                guest_name="Aunt Rivka", guest_email="aunt@example.com", message="Mazel tov!")
    data.update({"give_%d" % i: w for i, w in zip(ids, ways)})
    data.update(extra)
    return guest.post(f"/r/{slug}/basket", data=data)


def _send(guest, slug, ids, ways, **extra):
    return _post(guest, slug, ids, ways, **dict(dict(step="order", consent="1", currency="USD"), **extra))


def _reqs():
    return _db().execute("SELECT * FROM concierge_requests ORDER BY id").fetchall()


def _claims():
    return _db().execute("SELECT * FROM claims ORDER BY id").fetchall()


def _mails():
    return _db().execute("SELECT to_addr, subject, body FROM mail_outbox ORDER BY id").fetchall()


def _admin(app_module):
    admin = app_module.app.test_client()
    admin_login(admin)
    return admin


def test_the_basket_offers_it_only_where_we_can_order(shop):
    guest, slug, ids = shop
    page = _open(guest, slug, ids.values())
    for name in ("Kettle", "Platta", "Towels"):
        assert 'name="give_%d" value="order"' % ids[name] in page
    assert 'name="give_%d" value="order"' % ids["Lamp"] not in page and 'name="give_%d" value="cash"' % ids["Lamp"] in page
    assert "Have OurBayis order it for me" in page and "for a small service fee" in page
    assert "אני רוצה שתזמינו בשבילי" in _open(guest, slug, ids.values(), "he")


def test_the_full_price_comes_first_and_nothing_is_kept_until_it_is_sent(shop):
    guest, slug, ids = shop
    pick = [ids["Kettle"], ids["Platta"], ids["Towels"], ids["Lamp"]]
    r = _post(guest, slug, pick, ["order", "order", "buy", "cash"], **{"qty_%d" % ids["Towels"]: "2"})
    page = r.get_data(as_text=True)
    assert r.status_code == 200 and "We&#39;ll order these for you" in page
    # 200 + 1000, one KSP delivery of 35, fees of 35 and 80
    assert "₪1,200" in page and "₪115" in page and "₪1,350" in page and page.count("₪35<") == 1
    assert "The rest you&#39;re giving yourself." in page
    assert "<li><bdi>Towels ×2</bdi></li><li><bdi>Lamp</bdi></li>" in page
    assert 'value="Aunt Rivka"' in page and ">Mazel tov!</textarea>" in page
    assert 'name="street"' not in page and 'name="consent"' in page
    assert not _reqs() and not _claims() and not _mails()
    # and back to the basket with everything as it was
    back = _post(guest, slug, pick, ["order", "order", "buy", "cash"], page, back="1", step="order", note="Mazel tov!",
                 message="").get_data(as_text=True)
    assert re.search(r'name="give_%d" value="order" checked' % ids["Kettle"], back)
    assert re.search(r'name="give_%d" value="cash" checked' % ids["Lamp"], back) and ">Mazel tov!</textarea>" in back


def test_a_mixed_basket_is_sent_in_one_go(shop):
    guest, slug, ids = shop
    pick = [ids["Kettle"], ids["Platta"], ids["Towels"], ids["Lamp"]]
    r = _send(guest, slug, pick, ["order", "order", "buy", "cash"])
    assert r.status_code == 302 and r.headers["Location"].endswith("/concierge/thanks?done=1")
    a, b = _reqs()
    assert a["together"] == b["together"] == a["id"]
    assert [(q["item_price_nis"], q["delivery_nis"], q["fee_nis"]) for q in (a, b)] == [(200, 35, 35), (1000, 0, 80)]
    assert (a["note"], b["note"], a["currency"], a["street"]) == ("Mazel tov!", "", "USD", "")
    claims = {c["id"]: c for c in _claims()}
    assert len(claims) == 4 and all(c["status"] == "reserved" for c in claims.values())
    assert claims[a["claim_id"]]["group_id"] is None and claims[a["claim_id"]]["message"] == ""
    own = [c for c in claims.values() if c["group_id"]]
    assert sorted(c["kind"] for c in own) == ["cash", "item"]
    # the couple hears once; the guest gets the page for what they give themselves, and one email about the order
    mails = _mails()
    couple = [m for m in mails if m["to_addr"] == "a@b.com"]
    assert [m["subject"] for m in couple] == ["Aunt Rivka reserved 4 gifts"] and "Mazel tov!" in couple[0]["body"]
    mine = [m for m in mails if m["to_addr"] == "aunt@example.com"]
    assert len(mine) == 2 and "Kettle" not in mine[0]["body"] and "Towels" in mine[0]["body"]
    assert mine[1]["subject"] == "We received your request: Kettle and 1 more"
    assert "• Kettle: ₪200\n• Platta: ₪1,000" in mine[1]["body"] and "about ₪1,350" in mine[1]["body"]
    page = guest.get(r.headers["Location"]).get_data(as_text=True)
    assert "Kettle" in page and "Platta" in page and "₪1,350" in page and 'data-basket-ids=""' in page
    rest = re.search(r'href="(/b/[^"]+)"', page).group(1)
    own_page = guest.get(rest).get_data(as_text=True)
    assert "Towels" in own_page and "Kettle" not in own_page
    assert 'data-basket-ids' not in guest.get("/concierge/thanks").get_data(as_text=True)   # a later visit keeps a new basket


def test_sending_twice_orders_once(shop):
    guest, slug, ids = shop
    page = _open(guest, slug, [ids["Kettle"]])
    first = _send(guest, slug, [ids["Kettle"]], ["order"], page=page)
    again = _send(guest, slug, [ids["Kettle"]], ["order"], page=page)
    assert first.headers["Location"] == again.headers["Location"] and len(_reqs()) == 1 == len(_claims())
    assert _reqs()[0]["together"] == 0
    assert [m["subject"] for m in _mails() if m["to_addr"] == "a@b.com"] == ["Aunt Rivka reserved Kettle"]


def test_it_needs_an_email_and_the_tick(shop):
    guest, slug, ids = shop
    for extra, said in ((dict(guest_email=""), "valid email"), (dict(consent=""), "Please tick the box")):
        r = _send(guest, slug, [ids["Kettle"]], ["order"], **extra)
        assert r.status_code == 400 and said in r.get_data(as_text=True) and 'name="step" value="order"' in r.get_data(as_text=True)
    assert not _reqs() and not _claims()


def test_several_of_one_gift(shop, app_module):
    guest, slug, ids = shop
    qty = {"qty_%d" % ids["Towels"]: "3"}
    page = _post(guest, slug, [ids["Towels"]], ["order"], **qty).get_data(as_text=True)
    assert "×3</span>" in page and "(3 × ₪150)" in page and "₪450" in page
    _send(guest, slug, [ids["Towels"]], ["order"], **qty)
    q = _reqs()[0]
    assert [c["qty"] for c in _claims()] == [3] and (q["qty"], q["item_price_nis"], q["fee_nis"]) == (3, 450, 36)
    mails = [m for m in _mails() if m["to_addr"] == "aunt@example.com"]
    assert mails[0]["subject"] == "We received your request: Towels ×3" and "Item price ₪450" in mails[0]["body"]
    admin = _admin(app_module)
    page = admin.get(f"/admin/concierge/{q['id']}").get_data(as_text=True)
    assert "× 3</strong>" in page and "₪450</strong> for all 3 (₪150 each)" in page and "price changed" not in page.lower()
    # the store raises the price of one: the guest is asked about all three
    db = _db()
    db.execute("UPDATE catalog_items SET price_nis=200 WHERE name='Towels'")
    db.commit()
    url = "/o/" + app_module.concierge_track_token(q["id"])
    track = guest.get(url).get_data(as_text=True)
    assert "3 of them now come to ₪600" in track and 'name="price" value="600"' in track
    guest.post(url + "/answer", data=dict(csrf_token=get_csrf(track), price="600", answer="yes"))
    assert (_reqs()[0]["item_price_nis"], _reqs()[0]["fee_nis"]) == (600, 48)


def test_no_more_than_are_still_wanted(shop):
    guest, slug, ids = shop
    r = _send(guest, slug, [ids["Towels"]], ["order"], **{"qty_%d" % ids["Towels"]: "9"})
    assert r.status_code == 409 and not _reqs() and not _claims()


def test_taken_or_no_longer_orderable_comes_back_to_the_basket(shop):
    guest, slug, ids = shop
    db = _db()
    db.execute("UPDATE catalog_items SET availability='unavailable' WHERE name='Platta'")
    db.commit()
    for step in ({}, dict(step="order", consent="1")):
        r = _post(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"], **step)
        assert r.status_code == 409 and "We can&#39;t order Platta for you any more" in r.get_data(as_text=True)
    assert not _reqs() and not _claims()


def test_a_closed_service_is_not_offered(shop, app_module, monkeypatch):
    guest, slug, ids = shop
    monkeypatch.setattr(app_module, "CONCIERGE_ON", False)
    assert 'value="order"' not in _open(guest, slug, ids.values())
    assert _send(guest, slug, [ids["Kettle"]], ["order"]).status_code == 409 and not _reqs()


def test_one_quote_and_one_payment_for_all(shop, app_module):
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"])
    a, b = _reqs()
    admin = _admin(app_module)
    page = admin.get(f"/admin/concierge/{b['id']}").get_data(as_text=True)
    assert "Asked for together with" in page and "Payment link for ₪1,350 (2 gifts)" in page
    tok = get_csrf(page)
    admin.post(f"/admin/concierge/{b['id']}/send-quote", data=dict(csrf_token=tok, pay_link="https://pay.example/x"))
    quotes = [m for m in _mails() if "https://pay.example/x" in m["body"]]
    assert len(quotes) == 1 and "Total: ₪1,350" in quotes[0]["body"] and "• Kettle: ₪200" in quotes[0]["body"]
    assert [(q["status"], q["pay_link"]) for q in _reqs()] == [("quoted", "https://pay.example/x")] * 2
    track = guest.get("/o/" + app_module.concierge_track_token(a["id"])).get_data(as_text=True)
    assert "Total for all 2 gifts: ₪1,350" in track and "Ordered together with" in track and "Platta" in track
    admin.post(f"/admin/concierge/{a['id']}/status", data=dict(csrf_token=tok, status="paid"))
    assert [q["status"] for q in _reqs()] == ["paid", "paid"]
    admin.post(f"/admin/concierge/{a['id']}/status", data=dict(csrf_token=tok, status="ordered"))
    assert [q["status"] for q in _reqs()] == ["ordered", "paid"]   # each is ordered at its own store


def test_cancelling_one_after_the_quote_asks_for_a_new_quote(shop, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", "owner@example.com")
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"])
    a, b = _reqs()
    admin = _admin(app_module)
    tok = get_csrf(admin.get(f"/admin/concierge/{a['id']}").get_data(as_text=True))
    admin.post(f"/admin/concierge/{a['id']}/send-quote", data=dict(csrf_token=tok, pay_link="https://pay.example/x"))
    url = "/o/" + app_module.concierge_track_token(a["id"])
    guest.post(url + "/cancel", data=dict(csrf_token=get_csrf(guest.get(url).get_data(as_text=True))))
    a, b = _reqs()
    assert (a["status"], b["status"], b["pay_link"]) == ("cancelled", "new", "")
    assert b["delivery_nis"] == 35   # the delivery sat on the one that's gone
    assert "#%d now needs a new quote" % b["id"] in _mails()[-1]["body"]
    assert "Total: ₪1,115" in admin.get(f"/admin/concierge/{b['id']}").get_data(as_text=True)


def test_delivery_is_charged_once_per_store():
    plain = dict(category="kitchen", option_group="", price_nis=0)
    fridge = dict(category="appliances", option_group="fridge", price_nis=3000)
    q = ob_delivery.quotes_together([("Bug", 200, plain), ("KSP", 100, plain), ("Bug", 200, plain), ("KSP", 3000, fridge),
                                     ("", 50, plain), ("", 60, plain)])
    assert q[0] == (0, True) and q[2] == (0, True)        # 400 together: free, though 200 alone isn't
    assert q[1] == (35, True) and q[3] == ob_delivery.delivery_quote("KSP", 3000, fridge)
    assert q[4] == q[5] == ob_delivery.delivery_quote("", 50, plain)
    assert ob_delivery.quotes_together([("KSP", 100, plain)]) == [ob_delivery.delivery_quote("KSP", 100, plain)]


def test_hebrew_order_page_and_emails(shop):
    guest, slug, ids = shop
    pick = [ids["Kettle"], ids["Platta"]]
    he = _open(guest, slug, pick, "he")
    page = _post(guest, slug, pick, ["order", "order"], he).get_data(as_text=True)
    assert "נזמין את אלה בשבילכם" in page and "₪1,350" in page
    _send(guest, slug, pick, ["order", "order"], page=he)
    assert any("המתנות ₪1,200 + משלוח ₪35" in m["body"] for m in _mails())
    assert {k for k in i18n.T_EN if k.startswith("border_")} == {k for k in i18n.T_HE if k.startswith("border_")}
