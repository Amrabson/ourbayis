# -*- coding: utf-8 -*-
"""Round 11 (2026-12-19): "We'll order it" for any Israeli store's product, by a link the guest pastes or from a
couple's own registry item. A guest's post never fetches the link (only the operator's "Read the store's page"),
and the site never takes a payment."""
from conftest import get_csrf, signup, create_registry
from test_concierge import _catalog, _db, _rows, _mails
from test_p1 import admin_login

LINK = "https://www.shop-example.co.il/product/123"


def _link_post(client, query="", **over):
    tok = get_csrf(client.get("/concierge/link" + query).get_data(as_text=True))
    data = dict(csrf_token=tok, guest_name="Dan Cohen", guest_email="dan@example.com", guest_phone="+1 555",
                guest_country="USA", currency="USD", recipient_name="The Levi family", street="Herzl 12",
                city="Beit Shemesh", apt="2", recipient_phone="050-1", note="Mazel tov", consent="1", occasion="any",
                link_url=LINK, link_name="Blue linen tablecloth, 160x220", link_price="250")
    data.update(over)
    return client.post("/concierge/link" + query, data=data)


def _own_item_registry(client, url=LINK, price=300, image="https://www.shop-example.co.il/i.jpg"):
    signup(client, email="couple@example.com")
    create_registry(client, couple="Dina & Yossi")
    db = _db()
    reg = db.execute("SELECT id, slug FROM registries").fetchone()
    db.execute("UPDATE registries SET visibility='public'")
    db.execute("INSERT INTO registry_items (registry_id, catalog_id, name, name_he, category, price_nis, url, store,"
               " image) VALUES (?,NULL,?,?,?,?,?,?,?)",
               (reg["id"], "Linen tablecloth", "מפת פשתן", "home", price, url, "Shop Example", image))
    db.commit()
    rid = db.execute("SELECT id FROM registry_items ORDER BY id DESC").fetchone()[0]
    db.close()
    return reg["slug"], rid


def test_link_page_and_request(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", "owner@example.com")
    page = client.get("/concierge/link").get_data(as_text=True)
    assert "Link to the product" in page and "8% of the item" in page
    r = _link_post(client)
    assert r.status_code == 302 and r.headers["Location"].endswith("/concierge/thanks")
    row = _rows()[0]
    assert row["catalog_id"] is None and row["link_url"] == LINK
    assert (row["link_name"], row["link_store"]) == ("Blue linen tablecloth, 160x220", "shop-example.co.il")
    assert (row["item_price_nis"], row["fee_nis"]) == (250, app_module.concierge_fee(250))
    assert row["delivery_exact"] == 0  # unknown store: an estimate the operator corrects
    mails = {m["to_addr"]: m for m in _mails()}
    guest, owner = mails["dan@example.com"], mails["owner@example.com"]
    assert guest["to_addr"] == "dan@example.com" and "check the price and the store's delivery charge" in guest["body"]
    assert "FROM A LINK" in owner["body"] and LINK in owner["body"]
    thanks = client.get("/concierge/thanks").get_data(as_text=True)
    assert "Blue linen tablecloth" in thanks and "/catalog/item-0" not in thanks


def test_link_rejects_foreign_or_bad_links_and_prices(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "rate_limited", lambda *a, **k: False)  # many posts from one test address
    for url in ("https://www.amazon.com/dp/1", "http://shop.co.il/p/1", "javascript:alert(1)", "https://co.il/x"):
        _link_post(client.application.test_client(), link_url=url)
    assert _rows() == []
    c = client.application.test_client()
    page = _link_post(c, link_price="0").get_data(as_text=True)
    assert "Enter the price shown" in page and _rows() == []
    _link_post(c, link_price="99999")
    assert _rows() == []
    for bad in ("inf", "1e400", "nan", "abc"):  # "inf" used to raise OverflowError (a 500)
        r = _link_post(c, link_price=bad)
        assert r.status_code == 200 and "Enter the price shown" in r.get_data(as_text=True)
    assert _rows() == []
    _link_post(c, link_price="₪1,250")
    assert _rows()[0]["item_price_nis"] == 1250


def test_known_catalog_store_host_uses_its_delivery_rule(client, app_module):
    _catalog(store="KSP", url="https://ksp.co.il/web/item/1")
    _link_post(client, link_url="https://ksp.co.il/web/item/999", link_price="500")
    row = _rows()[0]
    assert row["link_store"] == "KSP" and (row["delivery_nis"], row["delivery_exact"]) == (35, 1)


def test_couple_own_item_gets_order_link_and_reserves(client, app_module):
    slug, rid = _own_item_registry(client)
    guest = client.application.test_client()
    page = guest.get("/r/" + slug).get_data(as_text=True)
    assert 'name="give" value="order"' in page
    form = guest.get(f"/concierge/link?reg={slug}&ri={rid}").get_data(as_text=True)
    assert "Linen tablecloth" in form and 'name="link_url"' not in form and "recipient_name" not in form
    # posted link fields are ignored: the registry's own item is ordered
    _link_post(guest, query=f"?reg={slug}&ri={rid}", reg=slug, ri=str(rid), link_url="https://evil.co.il/x",
               link_price="1", street="", city="", recipient_name="")
    row = _rows()[0]
    assert (row["link_url"], row["item_price_nis"], row["link_name_he"]) == (LINK, 300, "מפת פשתן")
    assert row["registry_id"] and row["claim_id"] and row["link_image"].startswith("https://")


def test_no_order_link_for_foreign_store_items(client, app_module):
    slug, rid = _own_item_registry(client, url="https://www.amazon.com/dp/B0")
    page = client.application.test_client().get(f"/concierge/link?reg={slug}&ri={rid}").get_data(as_text=True)
    assert 'name="link_url"' in page  # falls back to the plain paste-a-link form


def test_admin_sees_link_request_and_sets_price(client, app_module):
    _link_post(client)
    admin = app_module.app.test_client()
    admin_login(admin)
    detail = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "from a link" in detail and "Not from the catalog" in detail and f'href="{LINK}"' in detail
    assert "Blue linen tablecloth" in detail
    lst = admin.get("/admin/concierge").get_data(as_text=True)
    assert "Blue linen tablecloth" in lst and ">link<" in lst
    assert "Blue linen" in admin.get("/admin/concierge?q=linen").get_data(as_text=True)
    tok = get_csrf(detail)
    admin.post("/admin/concierge/1/link-price", data=dict(csrf_token=tok, price="279"))
    row = _rows()[0]
    assert (row["item_price_nis"], row["fee_nis"]) == (279, app_module.concierge_fee(279))
    # no "price changed" question: the request's own price is the product's price
    page = client.application.test_client().get("/o/" + app_module.concierge_track_token(1)).get_data(as_text=True)
    assert "Shall we go ahead?" not in page and "Blue linen tablecloth" in page
    # the whole flow still works: quote, paid, ordered
    admin.post("/admin/concierge/1/send-quote", data=dict(csrf_token=tok, pay_link="https://paypal.me/x/100"))
    assert "Blue linen tablecloth" in _mails()[-1]["subject"] + _mails()[-1]["body"]
    admin.post("/admin/concierge/1/status", data=dict(csrf_token=tok, status="paid"))
    assert admin.post("/admin/concierge/1/link-price", data=dict(csrf_token=tok, price="300")).status_code == 302
    assert _rows()[0]["item_price_nis"] == 279  # not after payment
    admin.post("/admin/concierge/1/ordered", data=dict(csrf_token=tok, store_order_ref="SE-1"))
    assert _rows()[0]["status"] == "ordered"
    assert "shop-example.co.il" in admin.get("/admin/concierge.csv").get_data(as_text=True)


def test_link_entry_points_and_hebrew(client, app_module):
    _catalog()
    assert "/concierge/link" in client.get("/concierge/test-kettle").get_data(as_text=True)
    assert "/concierge/link" in client.get("/send").get_data(as_text=True)
    he = client.application.test_client()
    he.get("/?lang=he")
    page = he.get("/concierge/link").get_data(as_text=True)
    assert "קישור למוצר" in page and "נזמין אותה בשבילכם" in page


def test_link_off_when_concierge_off(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "CONCIERGE_ON", False)
    assert client.get("/concierge/link").status_code == 404
    assert "/concierge/link" not in client.get("/send").get_data(as_text=True)


def test_link_taken_out_of_pasted_share_text_and_bare_address(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "rate_limited", lambda *a, **k: False)
    page = client.get("/concierge/link").get_data(as_text=True)
    assert 'name="link_url" type="text" inputmode="url"' in page  # the browser doesn't refuse share text
    _link_post(client, link_url="Look what I found! " + LINK + "?ref=wa.")
    _link_post(client.application.test_client(), link_url="www.shop-example.co.il/product/7")
    _link_post(client.application.test_client(), link_url="see amazon.com/dp/1")  # still refused
    assert sorted(r["link_url"] for r in _rows()) == [LINK + "?ref=wa", "https://www.shop-example.co.il/product/7"]


def test_link_price_typed_with_shekel_words(app_module):
    p = app_module.form_price
    assert [p(x) for x in ("250", "1,250", "₪1,250.90", "250 ש״ח", '250 ש"ח', "NIS 250", "250.")] == [
        250, 1250, 1251, 250, 250, 250, 250]
    assert [p(x) for x in ("", "abc", "inf", "nan", "1e400", "-5")] == [0] * 6
    assert p("9" * 40) > app_module.CONCIERGE_LINK_MAX_NIS   # refused


def test_store_price_moves_a_known_stores_delivery(client, app_module):
    _catalog(store="Baby Star", url="https://www.baby-star.co.il/p/1")
    _link_post(client, link_url="https://www.baby-star.co.il/p/2", link_price="300")
    assert (_rows()[0]["delivery_nis"], _rows()[0]["delivery_exact"]) == (29, 1)
    admin = app_module.app.test_client()
    admin_login(admin)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    r = admin.post("/admin/concierge/1/link-price", data=dict(csrf_token=tok, price="400"), follow_redirects=True)
    assert (_rows()[0]["item_price_nis"], _rows()[0]["delivery_nis"]) == (400, 0)  # free from 349
    assert "delivery now ₪0" in r.get_data(as_text=True)
    # once the operator typed the delivery charge, a later price leaves it alone
    admin.post("/admin/concierge/1/delivery", data=dict(csrf_token=tok, delivery_nis="45"))
    admin.post("/admin/concierge/1/link-price", data=dict(csrf_token=tok, price="200"))
    assert (_rows()[0]["item_price_nis"], _rows()[0]["delivery_nis"]) == (200, 45)


def _read_info(**over):
    info = dict(ok=True, error=None, url=LINK, host="shop-example.co.il", name="Blue linen tablecloth 160x220",
                price="279.90", currency="ILS", image="https://www.shop-example.co.il/img/7.jpg", brand=None,
                site_name="Shop Example", stock="in_stock")
    info.update(over)
    return info


def test_admin_reads_the_store_page_on_request(client, app_module, monkeypatch):
    calls = []
    monkeypatch.setattr(app_module.ob_linkinfo, "lookup", lambda url, **k: calls.append(url) or _read_info())
    _link_post(client)
    assert calls == []  # a guest's post never fetches the link
    admin = app_module.app.test_client()
    admin_login(admin)
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "Read the store's page" in page and calls == []
    tok = get_csrf(page)
    page = admin.post("/admin/concierge/1/read-link", data=dict(csrf_token=tok),
                      follow_redirects=True).get_data(as_text=True)
    assert calls == [LINK]
    assert "The store's page shows" in page and "Blue linen tablecloth 160x220" in page
    assert "₪280" in page and "in stock" in page and "Not the same as the request: the guest typed ₪250" in page
    assert 'name="price" type="number" min="1" max="' in page and 'value="280"' in page  # price form takes the read one
    row = _rows()[0]
    assert row["link_image"] == "https://www.shop-example.co.il/img/7.jpg"  # no picture before: keep the store's
    assert row["item_price_nis"] == 250  # nothing changes until the operator uses the price
    log = _db().execute("SELECT text FROM concierge_log WHERE kind='read'").fetchall()
    assert len(log) == 1 and "₪280" in log[0][0] and "in stock" in log[0][0]
    # the guest's tracking page and the packet now have the picture
    assert "img/7.jpg" in admin.get("/admin/concierge/1").get_data(as_text=True)


def test_admin_read_out_of_stock_unreadable_and_not_a_link(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module.ob_linkinfo, "lookup", lambda url, **k: _read_info(stock="out_of_stock", price=None))
    _link_post(client)
    admin = app_module.app.test_client()
    admin_login(admin)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    page = admin.post("/admin/concierge/1/read-link", data=dict(csrf_token=tok),
                      follow_redirects=True).get_data(as_text=True)
    assert "out of stock" in page and "Not the same as the request" not in page  # no price read: nothing to compare
    monkeypatch.setattr(app_module.ob_linkinfo, "lookup",
                        lambda url, **k: dict(_read_info(ok=False, name=None), error="fetch_failed", status=403))
    page = admin.post("/admin/concierge/1/read-link", data=dict(csrf_token=tok),
                      follow_redirects=True).get_data(as_text=True)
    assert "Couldn&#39;t read the store&#39;s page (the store refused)" in page and "The store's page shows" not in page
    # a catalog request has no link of its own to read
    _catalog()
    c2 = app_module.app.test_client()
    from test_concierge import _post
    monkeypatch.setattr(app_module, "rate_limited", lambda *a, **k: False)
    _post(c2, "test-kettle")
    cat_id = _db().execute("SELECT MAX(id) FROM concierge_requests").fetchone()[0]
    assert "Read the store's page" not in admin.get("/admin/concierge/%d" % cat_id).get_data(as_text=True)
    r = admin.post("/admin/concierge/%d/read-link" % cat_id, data=dict(csrf_token=tok), follow_redirects=True)
    assert "Only a request from a link" in r.get_data(as_text=True)
    assert admin.post("/admin/concierge/999/read-link", data=dict(csrf_token=tok)).status_code == 404
