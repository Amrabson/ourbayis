# -*- coding: utf-8 -*-
"""We'll order it for you (2026-12-07): concierge requests for guests abroad. The site takes no payment; a
request is a row + two emails, and a registry item is reserved while it waits."""
import os
import re
import sqlite3

import i18n
from conftest import create_registry, get_csrf, signup
from test_p1 import admin_login

NEW_KEYS = [k for k in i18n.T_EN if k.startswith(("conc_", "privacy_conc"))]
OWNER = "owner@example.com"


def _db():
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


def _catalog(key="test-kettle", price=400, **extra):
    cols = dict(name="Glass kettle", category="kitchen", price_nis=price, url="https://www.example.com/p/1",
                store="Example Store", seed_key=key, active=1, image="https://www.example.com/p/1.jpg", sort=1)
    cols.update(extra)
    db = _db()
    db.execute("INSERT INTO catalog_items (%s) VALUES (%s)" % (",".join(cols), ",".join("?" * len(cols))),
               list(cols.values()))
    db.commit()
    cid = db.execute("SELECT id FROM catalog_items WHERE seed_key=?", (key,)).fetchone()[0]
    db.close()
    return cid


def _registry(client, cid, chip_in=0):
    """A public registry holding the catalog item; returns (slug, registry item id)."""
    signup(client, email="couple@example.com")
    create_registry(client, couple="Dina & Yossi")
    db = _db()
    reg = db.execute("SELECT id, slug FROM registries").fetchone()
    db.execute("UPDATE registries SET visibility='public', delivery_note='Leave with the neighbour, Herzl 5'")
    db.execute("INSERT INTO registry_items (registry_id, catalog_id, name, category, price_nis, url, store, chip_in)"
               " VALUES (?,?,?,?,?,?,?,?)",
               (reg["id"], cid, "Glass kettle", "kitchen", 400, "https://www.example.com/p/1", "Example Store",
                chip_in))
    db.commit()
    rid = db.execute("SELECT id FROM registry_items").fetchone()[0]
    db.close()
    return reg["slug"], rid


def _post(client, slug, query="", **over):
    tok = get_csrf(client.get(f"/concierge/{slug}{query}").get_data(as_text=True))
    data = dict(csrf_token=tok, guest_name="Dan Cohen", guest_email="dan@example.com", guest_phone="+1 555",
                guest_country="USA", currency="USD", recipient_name="The Levi family", street="Herzl 12",
                city="Beit Shemesh", apt="2", recipient_phone="050-1", note="Mazel tov", consent="1", occasion="any")
    data.update(over)
    return client.post(f"/concierge/{slug}{query}", data=data)


def _rows():
    db = _db()
    r = db.execute("SELECT * FROM concierge_requests ORDER BY id").fetchall()
    db.close()
    return r


def _mails():
    db = _db()
    r = db.execute("SELECT * FROM mail_outbox ORDER BY id").fetchall()
    db.close()
    return r


def _html(client, path):
    return client.get(path).get_data(as_text=True)


# ------------------------------------------------------------------ wording
def test_strings_in_both_languages_and_no_banned_words():
    assert NEW_KEYS
    banned = ("shabbat", "safe", "secure", "best", "top", "#1", "leading", "perfect")
    for k in NEW_KEYS:
        assert i18n.T_EN.get(k) and i18n.T_HE.get(k), k
        low = i18n.T_EN[k].lower()
        assert not any(re.search(r"\b" + re.escape(w), low) for w in banned), (k, low)
        assert not any(re.search(r"\b" + re.escape(w), i18n.T_HE[k].lower()) for w in banned), k
        # same placeholders in both languages
        assert sorted(re.findall(r"\{\w+\}", i18n.T_EN[k])) == sorted(re.findall(r"\{\w+\}", i18n.T_HE[k])), k


def test_the_promise_says_nothing_is_charged_and_no_card_fields(client):
    _catalog()
    page = _html(client, "/concierge/test-kettle")
    assert "Nothing is charged now" in page and "never takes payment" in page
    assert not re.search(r'name="(card|cc|cvv|cardnumber)', page, re.I)
    he = _html(client, "/concierge/test-kettle?lang=he")
    assert "לא מחייבים אתכם בכלום" in he


# ------------------------------------------------------------------ entry points
def test_buttons_only_for_buyable_items_and_not_when_off(client, app_module, monkeypatch):
    _catalog()
    _catalog(key="no-url", url="")
    _catalog(key="no-price", price=0)
    _catalog(key="gone", availability="unavailable")
    assert "/concierge/test-kettle" in _html(client, "/catalog/test-kettle")
    assert "/concierge/test-kettle" in _html(client, "/send/test-kettle")
    assert "/concierge/test-kettle?for=bris" in _html(client, "/send/test-kettle?for=bris")
    for k in ("no-price", "gone"):
        assert "/concierge/" not in _html(client, f"/catalog/{k}")
        assert client.get(f"/concierge/{k}").status_code == 404
    assert client.get("/concierge/no-url").status_code == 404
    assert client.get("/concierge/nothing-here").status_code == 404
    monkeypatch.setattr(app_module, "CONCIERGE_ON", False)
    assert "/concierge/" not in _html(client, "/catalog/test-kettle")
    assert "/concierge/" not in _html(client, "/send/test-kettle")
    assert client.get("/concierge/test-kettle").status_code == 404
    assert client.post("/concierge/test-kettle", data={}).status_code in (400, 404)
    assert client.get("/concierge/thanks").status_code == 404


def _give(client, slug, rid, **over):
    """What the gift's window sends when a guest picks "Have OurBayis order it"."""
    page = _html(client, f"/r/{slug}")
    return client.post(f"/r/{slug}/claim/{rid}", data=dict(dict(
        csrf_token=get_csrf(page), form_key="k1", give="order", guest_name="Aunt Rivka",
        guest_email="rivka@example.com", message="Mazal tov!"), **over))


ORDER = 'name="give" value="order"'


def test_registry_dialog_offers_ordering_only_for_store_items(client):
    cid = _catalog()
    slug, rid = _registry(client, cid)
    guest = client.application.test_client()
    page = _html(guest, f"/r/{slug}")
    # a choice like the others, that says in a line what it is; the sum is on the next page
    assert ORDER in page and "Have OurBayis order it for me" in page
    assert "for a small service fee. We&#39;ll email you the total with a payment link." in page and "₪35" not in page
    db = _db()
    db.execute("UPDATE registry_items SET chip_in=1")
    db.commit()
    assert ORDER not in _html(guest, f"/r/{slug}")
    # a couple's own item (no catalog row) from a store we know: ordered by its link (round 11)
    db.execute("UPDATE registry_items SET chip_in=0, catalog_id=NULL")
    db.commit()
    assert ORDER in _html(guest, f"/r/{slug}")
    assert f"/concierge/link?reg={slug}&ri={rid}" in _give(guest, slug, rid).headers["Location"]
    # ...but not from a store abroad that the catalog doesn't use
    db.execute("UPDATE registry_items SET url='https://www.amazon.com/dp/B0'")
    db.commit()
    assert ORDER not in _html(guest, f"/r/{slug}")
    r = _give(guest, slug, rid)  # a window left open since before
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/r/{slug}#item-{rid}")


def test_picking_order_brings_the_typed_details_and_reserves_nothing_yet(client):
    cid = _catalog()
    slug, rid = _registry(client, cid)
    guest = client.application.test_client()
    r = _give(guest, slug, rid)
    assert r.status_code == 307 and f"/concierge/test-kettle?reg={slug}&ri={rid}" in r.headers["Location"]
    assert "Rivka" not in r.headers["Location"] and "rivka" not in r.headers["Location"]
    # a browser sends the same form on after a 307; Flask's test client doesn't
    page = guest.post(r.headers["Location"], data=dict(
        csrf_token=get_csrf(_html(guest, f"/r/{slug}")), form_key="k2", give="order", guest_name="Aunt Rivka",
        guest_email="rivka@example.com", message="Mazal tov!")).get_data(as_text=True)
    assert 'value="Aunt Rivka"' in page and 'value="rivka@example.com"' in page and ">Mazal tov!</textarea>" in page
    assert "Dina &amp; Yossi" in page and 'name="street"' not in page   # still this couple's gift, no address asked
    assert 'class="flash err"' not in page and not _rows()
    assert _db().execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 0
    # sending the form is what reserves it
    assert _post(guest, "test-kettle", f"?reg={slug}&ri={rid}", reg=slug, ri=rid).status_code == 302
    assert _db().execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 1
    # and someone who picks it a moment later is told it's taken
    r = _give(client.application.test_client(), slug, rid) if ORDER in _html(client, f"/r/{slug}") else None
    late = guest.post(f"/r/{slug}/claim/{rid}", data=dict(csrf_token=get_csrf(_html(guest, "/contact")), give="order",
                                                         form_key="k3", guest_name="Late"))
    assert r is None and late.status_code == 302 and "/concierge/" not in late.headers["Location"]


def test_order_is_offered_when_the_couple_has_no_way_to_get_money(client):
    cid = _catalog()
    slug, _rid = _registry(client, cid)
    db = _db()
    db.execute("UPDATE registries SET paypal_url=''")
    db.commit()
    page = _html(client.application.test_client(), f"/r/{slug}?lang=he")
    assert ORDER in page and 'name="give" value="buy"' in page and 'name="give" value="cash"' not in page
    assert "אני רוצה שתזמינו בשבילי" in page


# ------------------------------------------------------------------ the form
def test_form_shows_fee_estimate_and_fee_formula(client, app_module):
    _catalog(price=400)  # 8% = 32 -> the 35 minimum
    _catalog(key="big", price=1000)  # 8% = 80
    page = _html(client, "/concierge/test-kettle")
    assert "₪475" in page and "₪35" in page
    assert "₪1,120" in _html(client, "/concierge/big")
    assert app_module.concierge_fee(400) == 35 and app_module.concierge_fee(1000) == 80
    assert re.search(r'data-est="\$\d+', page)  # the USD estimate is there
    assert 'name="street"' in page and 'name="consent"' in page


def test_registry_variant_has_no_address_fields(client):
    cid = _catalog()
    slug, rid = _registry(client, cid)
    page = _html(client.application.test_client(), f"/concierge/test-kettle?reg={slug}&ri={rid}")
    assert 'name="street"' not in page and 'name="recipient_name"' not in page
    assert "Dina &amp; Yossi" in page and "at the address they gave us" in page
    # a bad reg falls back to the address form
    page = _html(client.application.test_client(), f"/concierge/test-kettle?reg={slug}&ri=99999")
    assert 'name="street"' in page


# ------------------------------------------------------------------ posting
def test_post_stores_server_fee_and_sends_both_emails(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", OWNER)
    _catalog(price=400)
    r = _post(client, "test-kettle", fee_nis="1", item_price_nis="1", fee="1")  # tampered fields are ignored
    assert r.status_code == 302 and r.headers["Location"].endswith("/concierge/thanks")
    row = _rows()[0]
    assert (row["fee_nis"], row["item_price_nis"], row["status"]) == (35, 400, "new")
    assert row["guest_email"] == "dan@example.com" and row["street"] == "Herzl 12" and row["currency"] == "USD"
    mails = {m["to_addr"]: m for m in _mails()}
    assert set(mails) == {"dan@example.com", OWNER}
    assert "Nothing is charged now" in mails["dan@example.com"]["body"]
    assert "₪475" in mails["dan@example.com"]["body"]
    assert "/admin/concierge/%d" % row["id"] in mails[OWNER]["body"]
    thanks = client.get("/concierge/thanks")
    assert thanks.status_code == 200 and "Request received" in thanks.get_data(as_text=True)


def test_post_in_hebrew_emails_the_guest_in_hebrew(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", OWNER)
    _catalog()
    client.get("/?lang=he")
    _post(client, "test-kettle")
    assert _rows()[0]["lang"] == "he"
    body = [m for m in _mails() if m["to_addr"] == "dan@example.com"][0]["body"]
    assert "לא מחייבים אתכם בכלום" in body


def test_post_rejects_bad_input(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "rate_limited", lambda *a, **k: False)
    _catalog()
    assert _post(client, "test-kettle", consent="").status_code == 200
    assert _post(client, "test-kettle", guest_email="nope").status_code == 200
    assert _post(client, "test-kettle", guest_name="").status_code == 200
    assert _post(client, "test-kettle", street="").status_code == 200
    r = _post(client, "test-kettle", website="http://spam.example")  # honeypot
    assert r.status_code == 302 and "/thanks" not in r.headers["Location"]
    assert _rows() == []
    page = _post(client, "test-kettle", consent="").get_data(as_text=True)
    assert "tick the box" in page and "Dan Cohen" in page  # what was typed stays


def test_rate_limit(client):
    _catalog()
    codes = [_post(client, "test-kettle").status_code for _ in range(7)]
    assert codes[:5] == [302] * 5 and codes[-1] == 429


def test_no_personal_data_in_any_url(client, app_module):
    _catalog()
    r = _post(client, "test-kettle", guest_name="Zelda Zed", guest_email="zed@example.com", street="Unique Street 9")
    loc = r.headers["Location"]
    assert loc.endswith("/concierge/thanks") and "?" not in loc
    page = client.get("/concierge/thanks").get_data(as_text=True)
    for bit in ("zed", "Zelda", "Unique"):
        assert bit not in loc
    assert "href=\"/concierge/thanks?" not in page
    assert "Unique Street" not in page


# ------------------------------------------------------------------ registry reservation
def test_registry_request_reserves_and_admin_cancel_releases(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", OWNER)
    cid = _catalog()
    slug, rid = _registry(client, cid)
    guest = client.application.test_client()
    r = _post(guest, "test-kettle", query=f"?reg={slug}&ri={rid}", reg=slug, ri=str(rid), street="", city="",
              recipient_name="")
    assert r.status_code == 302
    row = _rows()[0]
    assert row["registry_id"] and row["claim_id"] and row["street"] == ""
    db = _db()
    claim = db.execute("SELECT * FROM claims WHERE id=?", (row["claim_id"],)).fetchone()
    assert (claim["status"], claim["kind"], claim["guest_email"], claim["item_id"]) == (
        "reserved", "item", "dan@example.com", rid)
    assert "Reserved" in guest.get(f"/r/{slug}").get_data(as_text=True) or "Gifted" in guest.get(f"/r/{slug}").get_data(as_text=True)
    # the couple is told, like any reservation
    assert any(m["to_addr"] == "couple@example.com" for m in _mails())
    # nobody else can take the single unit
    r2 = _post(client.application.test_client(), "test-kettle", query=f"?reg={slug}&ri={rid}", reg=slug, ri=str(rid))
    assert r2.status_code == 200 and len(_rows()) == 1
    # admin cancels: the reservation is released
    admin = app_module.app.test_client()
    admin_login(admin)
    tok = get_csrf(admin.get(f"/admin/concierge/{row['id']}").get_data(as_text=True))
    admin.post(f"/admin/concierge/{row['id']}/status", data=dict(csrf_token=tok, status="cancelled"))
    claim = _db().execute("SELECT status FROM claims WHERE id=?", (row["claim_id"],)).fetchone()
    assert claim["status"] == "cancelled"
    assert _rows()[0]["status"] == "cancelled"


# ------------------------------------------------------------------ privacy of the address
def test_delivered_and_cancelled_clear_the_address(client, app_module):
    _catalog()
    admin = app_module.app.test_client()
    admin_login(admin)
    for status in ("delivered", "cancelled"):
        _post(client, "test-kettle")
        row = _rows()[-1]
        assert row["street"] == "Herzl 12"
        tok = get_csrf(admin.get(f"/admin/concierge/{row['id']}").get_data(as_text=True))
        admin.post(f"/admin/concierge/{row['id']}/status", data=dict(csrf_token=tok, status=status))
        row = _rows()[-1]
        assert (row["street"], row["apt"], row["city"], row["recipient_phone"]) == ("", "", "", "")
        assert row["guest_name"] == "Dan Cohen" and row["status"] == status


def test_privacy_page_mentions_it_in_both_languages(client):
    assert "Orders we place for you" in _html(client, "/privacy")
    assert "הזמנות שאנחנו מבצעים בשבילכם" in _html(client, "/privacy?lang=he")


# ------------------------------------------------------------------ admin
def test_admin_pages_need_admin(client):
    _catalog()
    _post(client, "test-kettle")
    for path in ("/admin/concierge", "/admin/concierge/1"):
        r = client.get(path)
        assert r.status_code in (302, 401, 403) and "Order #" not in r.get_data(as_text=True)
    tok = get_csrf(client.get("/contact").get_data(as_text=True))
    r = client.post("/admin/concierge/1/status", data=dict(csrf_token=tok, status="paid"))
    assert r.status_code in (302, 401, 403)
    assert _rows()[0]["status"] == "new"


def test_admin_list_status_changes_notes_and_quote(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    admin = app_module.app.test_client()
    admin_login(admin)
    home = admin.get("/admin").get_data(as_text=True)
    assert "Send the quote" in home and "/admin/concierge/1" in home
    lst = admin.get("/admin/concierge").get_data(as_text=True)
    assert "Glass kettle" in lst and "dan@example.com" in lst
    assert "Glass kettle" not in admin.get("/admin/concierge?status=paid").get_data(as_text=True)
    detail = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "[PAYMENT LINK]" in detail and "₪475" in detail and "Herzl 12" in detail
    tok = get_csrf(detail)
    for s in ("quoted", "paid", "ordered"):
        admin.post("/admin/concierge/1/status", data=dict(csrf_token=tok, status=s))
        assert _rows()[0]["status"] == s
    assert admin.post("/admin/concierge/1/status", data=dict(csrf_token=tok, status="bogus")).status_code == 400
    admin.post("/admin/concierge/1/save", data=dict(csrf_token=tok, admin_note="paid by PayPal", store_order_ref="KSP-77"))
    row = _rows()[0]
    assert (row["admin_note"], row["store_order_ref"]) == ("paid by PayPal", "KSP-77")


def test_quote_text_in_english_and_hebrew(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    he = app_module.app.test_client()
    he.get("/?lang=he")
    _post(he, "test-kettle")
    admin = app_module.app.test_client()
    admin_login(admin)
    en_page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "Thank you for asking us to order" in en_page and "Item price: ₪400" in en_page
    he_page = admin.get("/admin/concierge/2").get_data(as_text=True)
    assert "תודה ששלחתם בקשה" in he_page and "מחיר הפריט: ₪400" in he_page


def test_manage_insights_counts_new_requests(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    import ob_db
    db = ob_db.connect(app_module.DB_PATH)
    assert app_module.insights_data(db)["catalog"]["concierge_new"] == 1
    funnel = {r["name"]: r["n"] for r in db.execute("SELECT name, SUM(n) AS n FROM funnel_events GROUP BY name")}
    assert funnel.get("concierge_request") == 1 and funnel.get("view:concierge_page", 0) >= 1
    db.close()
