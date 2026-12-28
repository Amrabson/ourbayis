# -*- coding: utf-8 -*-
"""Order packet on the concierge admin page (2026-12-16): the checkout fields split and translated for the
operator, the store link (plain first, affiliate-tagged apart), a price-change warning and save-and-mark-ordered."""
import ob_packet
from conftest import get_csrf
from test_concierge import _catalog, _db, _post, _registry, _rows
from test_p1 import admin_login


# ------------------------------------------------------------------ pure helpers
def test_split_street_both_orders_and_hebrew():
    assert ob_packet.split_street("Herzl 12") == ("Herzl", "12")
    assert ob_packet.split_street("12 Herzl St") == ("Herzl", "12")
    assert ob_packet.split_street("12B Herzl Street") == ("Herzl", "12B")
    assert ob_packet.split_street("רחוב הרצל 12") == ("הרצל", "12")
    assert ob_packet.split_street("Rechov Rashi 5א") == ("Rashi", "5א")
    assert ob_packet.split_street("Nachal Dolev 23/4") == ("Nachal Dolev", "23/4")
    assert ob_packet.split_street("HaRav Kook") == ("HaRav Kook", "")
    assert ob_packet.split_street("") == ("", "")


def test_split_name():
    assert ob_packet.split_name("Dina Levi") == ("Dina", "Levi")
    assert ob_packet.split_name("Chaya Sara Levi") == ("Chaya Sara", "Levi")
    assert ob_packet.split_name("The Levi family") == ("", "Levi")
    assert ob_packet.split_name("משפחת כהן") == ("", "כהן")
    assert ob_packet.split_name("Moshe") == ("Moshe", "")


def test_phone_il():
    for typed in ("+972 52 123 4567", "00972-52-1234567", "052.123.4567", "521234567"):
        assert ob_packet.phone_il(typed) == ("052-1234567", "0521234567"), typed
    assert ob_packet.phone_il("02-6543210") == ("02-6543210", "026543210")
    assert ob_packet.phone_il("+1 555 123 4567") == ("", "")
    assert ob_packet.phone_il("050-1") == ("", "")


def test_city_he_spellings():
    for typed in ("Beit Shemesh", "Beit-Shemesh", "bet shemesh", "RBS"):
        assert ob_packet.city_he(typed) == "בית שמש", typed
    assert ob_packet.city_he("Jerusalem") == "ירושלים"
    assert ob_packet.city_he("ירושלים") == "ירושלים"
    assert ob_packet.city_he("Kiryath Gat") == "קרית גת"
    assert ob_packet.city_he("Springfield") == ""


# ------------------------------------------------------------------ admin page
def _admin(app_module):
    admin = app_module.app.test_client()
    admin_login(admin)
    return admin


def test_packet_fields_for_an_address_request(client, app_module):
    _catalog(name_he="קומקום זכוכית")
    _post(client, "test-kettle", recipient_name="Dina Levi", street="12 Herzl St", city="Beit Shemesh",
          recipient_phone="+972 52 123 4567")
    page = _admin(app_module).get("/admin/concierge/1").get_data(as_text=True)
    assert 'id="packet"' in page and "Order packet" in page
    assert "Waiting for payment" in page
    assert "קומקום זכוכית" in page
    assert 'href="https://www.example.com/p/1"' in page and "Open at the store" in page
    for value in ("Dina", "Levi", "Herzl", "בית שמש", "0521234567", "typed: Beit Shemesh"):
        assert value in page, value
    assert "With your affiliate tag" not in page  # no rule matches example.com
    assert "Copy the whole packet" in page


def test_packet_text_block():
    row = dict(id=7, registry_id=None, item_price_nis=400, recipient_name="Dina Levi", street="Herzl 12", apt="3",
               city="Jerusalem", recipient_phone="0521234567", note="Mazel tov")
    item = dict(name="Glass kettle", name_he="", store="KSP")
    text = ob_packet.packet_text(row, item, "https://ksp.co.il/item/1")
    assert text.startswith("Order #7")
    for line in ("Store: KSP", "Link: https://ksp.co.il/item/1", "Expected price: ₪400", "First name: Dina",
                 "House number: 12", "City (Hebrew): ירושלים", "Apartment: 3", "Gift note: Mazel tov"):
        assert line in text, line


def test_packet_for_registry_shows_delivery_note(client, app_module):
    cid = _catalog()
    slug, rid = _registry(client, cid)
    guest = client.application.test_client()
    _post(guest, "test-kettle", query=f"?reg={slug}&ri={rid}", reg=slug, ri=str(rid), street="", city="",
          recipient_name="", recipient_phone="")
    assert _rows()[0]["registry_id"]
    page = _admin(app_module).get("/admin/concierge/1").get_data(as_text=True)
    assert "Couple's delivery note" in page and "Leave with the neighbour, Herzl 5" in page
    assert "House number" not in page


def test_packet_ready_when_paid_and_warns_on_price_change(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    admin.post("/admin/concierge/1/status", data=dict(csrf_token=tok, status="paid"))
    db = _db()
    db.execute("UPDATE catalog_items SET price_nis=450 WHERE seed_key='test-kettle'")
    db.commit()
    db.close()
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "packet-ready" in page and "Paid: ready to order" in page
    assert "₪450" in page and "The price has changed" in page


def test_affiliate_link_offered_separately(client, app_module):
    _catalog()
    db = _db()
    db.execute("INSERT INTO affiliate_rules (host, kind, param, value, active) VALUES"
               " ('example.com', 'param', 'aff', 'ob1', 1)")
    db.commit()
    db.close()
    _post(client, "test-kettle")
    page = _admin(app_module).get("/admin/concierge/1").get_data(as_text=True)
    assert "With your affiliate tag" in page and "aff=ob1" in page
    assert 'href="https://www.example.com/p/1"' in page  # the plain link stays the main button
    db = _db()
    assert db.execute("SELECT clicks FROM affiliate_rules").fetchone()[0] == 0  # viewing counts no click
    db.close()


def test_save_and_mark_ordered(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    r = admin.post("/admin/concierge/1/ordered", data=dict(csrf_token=tok, store_order_ref=""))
    assert r.status_code == 302 and _rows()[0]["status"] == "new"
    admin.post("/admin/concierge/1/ordered", data=dict(csrf_token=tok, store_order_ref="KSP-123"))
    row = _rows()[0]
    assert (row["status"], row["store_order_ref"]) == ("ordered", "KSP-123")
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "store order KSP-123" in page and "Update order number" in page
    admin.post("/admin/concierge/1/status", data=dict(csrf_token=tok, status="delivered"))
    admin.post("/admin/concierge/1/ordered", data=dict(csrf_token=tok, store_order_ref="X"))
    assert _rows()[0]["store_order_ref"] == "KSP-123"
    closed = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "Closed (delivered)" in closed and "Copy the whole packet" not in closed


def test_ordered_needs_admin(client):
    _catalog()
    _post(client, "test-kettle")
    tok = get_csrf(client.get("/contact").get_data(as_text=True))
    r = client.post("/admin/concierge/1/ordered", data=dict(csrf_token=tok, store_order_ref="X"))
    assert r.status_code in (302, 401, 403)
    assert _rows()[0]["status"] == "new"


def test_split_apt():
    assert ob_packet.split_apt("apt 4, floor 2") == ("4", "2")
    assert ob_packet.split_apt("Apartment 4 / 2nd floor") == ("4", "2")
    assert ob_packet.split_apt("דירה 4 קומה 2") == ("4", "2")
    assert ob_packet.split_apt("Floor 3, apt. 9") == ("9", "3")
    assert ob_packet.split_apt("3rd floor") == ("", "3")
    assert ob_packet.split_apt("12B") == ("12B", "")
    assert ob_packet.split_apt("ground floor, back door") == ("ground floor, back door", "")


def test_packet_splits_apartment_and_floor(client, app_module):
    _catalog()
    _post(client, "test-kettle", apt="apt 4, floor 2")
    page = _admin(app_module).get("/admin/concierge/1").get_data(as_text=True)
    assert ">Apartment<" in page and ">Floor<" in page and 'data-copy="2"' in page


def test_guest_update_emails_by_stage(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    he = app_module.app.test_client()
    he.get("/?lang=he")
    _post(he, "test-kettle")
    admin = _admin(app_module)
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "Email the guest" not in page  # nothing to tell yet
    tok = get_csrf(page)
    admin.post("/admin/concierge/1/ordered", data=dict(csrf_token=tok, store_order_ref="KSP-9"))
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "Glass kettle has been ordered" in page and "(store order KSP-9)" in page
    admin.post("/admin/concierge/1/status", data=dict(csrf_token=tok, status="delivered"))
    assert "has been delivered" in admin.get("/admin/concierge/1").get_data(as_text=True)
    admin.post("/admin/concierge/2/ordered", data=dict(csrf_token=tok, store_order_ref="KSP-10"))
    assert "מספר הזמנה בחנות: KSP-10" in admin.get("/admin/concierge/2").get_data(as_text=True)


def test_price_change_email_and_reprice(client, app_module):
    _catalog(price=400)
    _post(client, "test-kettle")
    db = _db()
    db.execute("UPDATE catalog_items SET price_nis=500 WHERE seed_key='test-kettle'")
    db.commit()
    db.close()
    admin = _admin(app_module)
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "the price has changed" in page and "it is now ₪500 (it was ₪400)" in page
    assert "use ₪500" in page
    tok = get_csrf(page)
    admin.post("/admin/concierge/1/reprice", data=dict(csrf_token=tok))
    row = _rows()[0]
    assert (row["item_price_nis"], row["fee_nis"]) == (500, app_module.concierge_fee(500))
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "The price has changed" not in page and "the price has changed" not in page
    admin.post("/admin/concierge/1/status", data=dict(csrf_token=tok, status="ordered"))
    admin.post("/admin/concierge/1/reprice", data=dict(csrf_token=tok))
    assert _rows()[0]["item_price_nis"] == 500


# ------------------------------------------------------------------ round 2: what needs doing
def _flag(app_module, **r):
    base = dict(status="new", price_now=400, item_price_nis=400, age_days=0, stage_days=0)
    base.update(r)
    f = app_module.concierge_flag(base)
    return f[0] if f else None


def test_concierge_flag_rules(app_module):
    assert _flag(app_module) == "quote"
    assert app_module.concierge_flag(dict(status="new", price_now=400, item_price_nis=400, age_days=2,
                                          stage_days=2))[1] == "quote overdue"
    assert _flag(app_module, status="quoted") is None
    assert _flag(app_module, status="quoted", stage_days=4) == "chase"
    assert _flag(app_module, status="paid") == "order"
    assert _flag(app_module, status="paid", price_now=450) == "price"
    assert _flag(app_module, status="ordered", stage_days=2) is None
    assert _flag(app_module, status="ordered", stage_days=8) == "track"
    assert _flag(app_module, status="ordered", price_now=450, stage_days=1) is None  # already bought
    assert _flag(app_module, status="delivered", stage_days=30) is None
    assert _flag(app_module, status="cancelled") is None


def test_todo_list_and_admin_home(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    _post(client.application.test_client(), "test-kettle", guest_name="Second Guest")
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    admin.post("/admin/concierge/2/status", data=dict(csrf_token=tok, status="paid"))
    home = admin.get("/admin").get_data(as_text=True)
    assert "Send the quote" in home and "Paid: order it" in home and "/admin/concierge?todo=1" in home
    page = admin.get("/admin/concierge?todo=1").get_data(as_text=True)
    assert "To do (2)" in page and "paid: order it" in page and "send the quote" in page
    assert page.index("Second Guest") < page.index("Dan Cohen")  # the paid one comes first
    assert "/admin/concierge/2#packet" in page
    admin.post("/admin/concierge/2/ordered", data=dict(csrf_token=tok, store_order_ref="K-1"))
    admin.post("/admin/concierge/1/status", data=dict(csrf_token=tok, status="cancelled"))
    page = admin.get("/admin/concierge?todo=1").get_data(as_text=True)
    assert "Nothing to do" in page and "To do (0)" in page


def test_registry_packet_shows_couple_contact(client, app_module):
    cid = _catalog()
    slug, rid = _registry(client, cid)
    db = _db()
    db.execute("UPDATE registries SET city='Beit Shemesh'")
    db.commit()
    db.close()
    guest = client.application.test_client()
    _post(guest, "test-kettle", query=f"?reg={slug}&ri={rid}", reg=slug, ri=str(rid), street="", city="",
          recipient_name="", recipient_phone="")
    page = _admin(app_module).get("/admin/concierge/1").get_data(as_text=True)
    assert 'href="mailto:couple@example.com"' in page and "phone number for the courier" in page
    assert "בית שמש" in page and "on the registry: Beit Shemesh" in page


# ------------------------------------------------------------------ round 3: sending from the page, history
def _outbox():
    db = _db()
    r = db.execute("SELECT * FROM mail_outbox ORDER BY id").fetchall()
    db.close()
    return r


def test_send_quote_with_payment_link(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "CONCIERGE_TO", "ops@example.com")
    _catalog()
    _post(client, "test-kettle")
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    before = len(_outbox())
    admin.post("/admin/concierge/1/send-quote", data=dict(csrf_token=tok, pay_link="javascript:alert(1)"))
    admin.post("/admin/concierge/1/send-quote", data=dict(csrf_token=tok, pay_link="http://pay.example.com/x"))
    assert len(_outbox()) == before and _rows()[0]["status"] == "new"
    admin.post("/admin/concierge/1/send-quote", data=dict(csrf_token=tok, pay_link="https://paypal.me/ourbayis/130USD"))
    mail = _outbox()[-1]
    assert mail["to_addr"] == "dan@example.com"
    blob = " ".join(str(mail[k]) for k in mail.keys())
    assert "https://paypal.me/ourbayis/130USD" in blob and "[PAYMENT LINK]" not in blob
    assert "ops@example.com" in blob  # replies go to the operator
    assert _rows()[0]["status"] == "quoted"
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "Quote sent" in page and "payment link on paypal.me" in page and "Status: new -&gt; quoted" in page
    assert "Send the quote again" in page and "already sent on" in page


def test_no_quote_after_payment(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    admin.post("/admin/concierge/1/status", data=dict(csrf_token=tok, status="paid"))
    before = len(_outbox())
    admin.post("/admin/concierge/1/send-quote", data=dict(csrf_token=tok, pay_link="https://paypal.me/x"))
    assert len(_outbox()) == before
    assert 'name="pay_link"' not in admin.get("/admin/concierge/1").get_data(as_text=True)


def test_send_update_emails_and_history(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    before = len(_outbox())
    admin.post("/admin/concierge/1/send/ordered", data=dict(csrf_token=tok))  # not ordered yet: refused
    assert len(_outbox()) == before
    admin.post("/admin/concierge/1/ordered", data=dict(csrf_token=tok, store_order_ref="KSP-5"))
    admin.post("/admin/concierge/1/send/ordered", data=dict(csrf_token=tok))
    blob = " ".join(str(v) for v in _outbox()[-1])
    assert "has been ordered" in blob and "KSP-5" in blob
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "Sent: It&#39;s ordered" in page and "Ordered at the store (order KSP-5)" in page
    assert "Send again" in page
    assert admin.post("/admin/concierge/1/send/bogus", data=dict(csrf_token=tok)).status_code == 302
    assert len(_outbox()) == before + 1


def test_send_routes_need_admin(client):
    _catalog()
    _post(client, "test-kettle")
    tok = get_csrf(client.get("/contact").get_data(as_text=True))
    before = len(_outbox())
    for path, data in (("/admin/concierge/1/send-quote", dict(pay_link="https://paypal.me/x")),
                       ("/admin/concierge/1/send/ordered", {})):
        r = client.post(path, data=dict(csrf_token=tok, **data))
        assert r.status_code in (302, 401, 403)
    assert len(_outbox()) == before and _rows()[0]["status"] == "new"


# ------------------------------------------------------------------ round 4: tracking page, registry sync, money
import re as _re


def _track_link():
    for m in reversed(_outbox()):
        found = _re.search(r"http[^\s\"<]*/o/([A-Za-z0-9_.\-]+)", m["body"])
        if found:
            return "/o/" + found.group(1)
    return None


def test_tracking_link_in_confirmation_and_page(client, app_module):
    _catalog()
    _post(client, "test-kettle", recipient_name="Dina Levi", street="Herzl 12", city="Jerusalem",
          recipient_phone="0521234567")
    link = _track_link()
    assert link, "the confirmation email carries the tracking link"
    thanks = client.get("/concierge/thanks", follow_redirects=True).get_data(as_text=True)
    assert link in thanks
    page = app_module.app.test_client().get(link).get_data(as_text=True)
    assert "Your gift order" in page and "Request received" in page and 'aria-current="step"' in page
    assert "Going to Dina Levi, Jerusalem" in page
    assert "Herzl" not in page and "0521234567" not in page  # no street or phone
    assert "noindex" in page
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    admin.post("/admin/concierge/1/status", data=dict(csrf_token=tok, status="paid"))
    admin.post("/admin/concierge/1/ordered", data=dict(csrf_token=tok, store_order_ref="KSP-77"))
    page = app_module.app.test_client().get(link).get_data(as_text=True)
    assert "Ordered from Example Store" in page and "Store order number: KSP-77" in page
    assert "We&#39;ll email you when it has arrived" in page or "We'll email you when it has arrived" in page


def test_tracking_token_cannot_be_forged(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    _post(client.application.test_client(), "test-kettle", guest_name="Other")
    c = app_module.app.test_client()
    assert c.get("/o/1").status_code == 404
    assert c.get("/o/garbage.token").status_code == 404
    good = app_module.concierge_track_token(1)
    assert c.get("/o/" + good).status_code == 200
    assert c.get("/o/" + good[:-2] + ("aa" if not good.endswith("aa") else "bb")).status_code == 404
    assert "Disallow: /o/" in c.get("/robots.txt").get_data(as_text=True)


def test_tracking_hebrew_and_cancelled(client, app_module):
    _catalog(name_he="קומקום זכוכית")
    he = app_module.app.test_client()
    he.get("/?lang=he")
    _post(he, "test-kettle")
    page = he.get("/o/" + app_module.concierge_track_token(1)).get_data(as_text=True)
    assert "הזמנת המתנה שלכם" in page and "הבקשה התקבלה" in page and "קומקום זכוכית" in page
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    admin.post("/admin/concierge/1/status", data=dict(csrf_token=tok, status="cancelled"))
    page = he.get("/o/" + app_module.concierge_track_token(1)).get_data(as_text=True)
    assert "הבקשה בוטלה" in page and "track-steps" not in page


def test_sent_emails_carry_tracking_link(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    admin.post("/admin/concierge/1/send-quote", data=dict(csrf_token=tok, pay_link="https://paypal.me/x/1"))
    body = _outbox()[-1]["body"]
    assert "https://paypal.me/x/1" in body and "/o/" + app_module.concierge_track_token(1) in body


def test_registry_gift_becomes_reported_when_ordered(client, app_module):
    cid = _catalog()
    slug, rid = _registry(client, cid)
    guest = client.application.test_client()
    _post(guest, "test-kettle", query=f"?reg={slug}&ri={rid}", reg=slug, ri=str(rid), street="", city="",
          recipient_name="", recipient_phone="")
    claim_id = _rows()[0]["claim_id"]
    before = len(_outbox())
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    admin.post("/admin/concierge/1/ordered", data=dict(csrf_token=tok, store_order_ref="K-1"))
    db = _db()
    claim = db.execute("SELECT * FROM claims WHERE id=?", (claim_id,)).fetchone()
    ev = db.execute("SELECT event, actor FROM claim_events WHERE claim_id=? ORDER BY id DESC", (claim_id,)).fetchone()
    db.close()
    assert claim["status"] == "reported" and claim["reported_at"]
    assert (ev["event"], ev["actor"]) == ("reported", "owner")
    new = _outbox()[before:]
    assert any(m["to_addr"] == "couple@example.com" and "on its way" in m["subject"] for m in new)
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "Registry gift marked as on its way" in page
    # a second "ordered" doesn't email the couple again
    n = len(_outbox())
    admin.post("/admin/concierge/1/ordered", data=dict(csrf_token=tok, store_order_ref="K-2"))
    assert len(_outbox()) == n


def test_money_record_and_earnings(client, app_module, monkeypatch):
    monkeypatch.setitem(app_module.ob_money.RATES, "USD", 3.7)
    _catalog(price=400)
    _post(client, "test-kettle")
    _post(client.application.test_client(), "test-kettle", guest_name="Second")
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    r = admin.post("/admin/concierge/1/money", data=dict(csrf_token=tok, paid_amount="abc", paid_currency="USD",
                                                       store_paid_nis="400"))
    assert r.status_code == 302 and _rows()[0]["paid_minor"] == 0
    admin.post("/admin/concierge/1/money", data=dict(csrf_token=tok, paid_amount="135.00", paid_currency="USD",
                                                   store_paid_nis="435"))
    row = _rows()[0]
    assert (row["paid_minor"], row["paid_currency"], row["store_paid_nis"]) == (13500, "USD", 435)
    v = app_module.concierge_money_view(row)
    assert v["kept"] == 500 - 435 + (v["paid_ils"] // 100 - 500)  # 135 USD at 3.7 ≈ ₪499
    assert 60 <= v["kept"] <= 66
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "Kept about ₪" in page
    for i in (1, 2):
        admin.post(f"/admin/concierge/{i}/ordered", data=dict(csrf_token=tok, store_order_ref="K%d" % i))
    lst = admin.get("/admin/concierge").get_data(as_text=True)
    assert "2</strong> ordered or delivered" in lst and "1 without money recorded" in lst
    assert "kept on the 1 with money recorded" in lst


# ------------------------------------------------------------------ round 5: closing the loop
def test_couple_confirming_receipt_delivers_the_request(client, app_module):
    cid = _catalog()
    slug, rid = _registry(client, cid)  # `client` is now the couple, logged in
    guest = client.application.test_client()
    _post(guest, "test-kettle", query=f"?reg={slug}&ri={rid}", reg=slug, ri=str(rid), street="", city="",
          recipient_name="", recipient_phone="")
    claim_id = _rows()[0]["claim_id"]
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    admin.post("/admin/concierge/1/ordered", data=dict(csrf_token=tok, store_order_ref="K-1"))
    ctok = get_csrf(client.get("/dashboard").get_data(as_text=True))
    client.post(f"/claim/{claim_id}/confirm", data=dict(csrf_token=ctok))
    assert _rows()[0]["status"] == "delivered"
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "The couple confirmed it arrived" in page
    track = app_module.app.test_client().get("/o/" + app_module.concierge_track_token(1)).get_data(as_text=True)
    assert "It has arrived" in track


def test_operator_digest(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "CONCIERGE_TO", "ops@example.com")
    monkeypatch.setattr(app_module, "il_rest_day", lambda d: False)  # the digest never goes out on Shabbos/Yom Tov
    _catalog()
    with app_module.app.test_request_context("/", base_url="https://ourbayis.example"):
        import ob_db
        db = ob_db.connect(app_module.DB_PATH)
        app_module.g.db = db
        assert app_module.send_concierge_digest(db) == 0  # nothing due, nothing sent
    _post(client, "test-kettle")
    _post(client.application.test_client(), "test-kettle", guest_name="Paid Guest")
    d = _db()
    d.execute("UPDATE concierge_requests SET status='paid' WHERE id=2")
    d.commit()
    d.close()
    with app_module.app.test_request_context("/", base_url="https://ourbayis.example"):
        db = ob_db.connect(app_module.DB_PATH)
        app_module.g.db = db
        assert app_module.send_concierge_digest(db) == 2
        db.commit()
    mail = _outbox()[-1]
    assert mail["to_addr"] == "ops@example.com" and mail["subject"] == "Concierge: 2 to do today"
    assert mail["body"].index("Paid: order it") < mail["body"].index("Send the quote")
    assert "https://ourbayis.example/admin/concierge/2" in mail["body"]


def test_daily_runs_the_digest():
    import manage
    import inspect
    assert "concierge-digest" in inspect.getsource(manage.cmd_daily)


def _price_up(to=500):
    db = _db()
    db.execute("UPDATE catalog_items SET price_nis=? WHERE seed_key='test-kettle'", (to,))
    db.commit()
    db.close()


def _answer(app_module, answer, price=500):
    c = app_module.app.test_client()
    link = "/o/" + app_module.concierge_track_token(1)
    tok = get_csrf(c.get(link).get_data(as_text=True))
    return c, c.post(link + "/answer", data=dict(csrf_token=tok, answer=answer, price=str(price)),
                     follow_redirects=True).get_data(as_text=True)


def test_guest_agrees_to_new_price(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "CONCIERGE_TO", "ops@example.com")
    _catalog(price=400)
    _post(client, "test-kettle")
    page = app_module.app.test_client().get("/o/" + app_module.concierge_track_token(1)).get_data(as_text=True)
    assert "Shall we go ahead?" not in page
    _price_up(500)
    page = app_module.app.test_client().get("/o/" + app_module.concierge_track_token(1)).get_data(as_text=True)
    assert "the item is now ₪500" in page and "Yes, go ahead" in page
    c, after = _answer(app_module, "yes")
    row = _rows()[0]
    assert (row["item_price_nis"], row["fee_nis"]) == (500, app_module.concierge_fee(500))
    assert "We&#39;ll go ahead at the new price" in after or "We'll go ahead at the new price" in after
    assert "Shall we go ahead?" not in after
    mail = _outbox()[-1]
    assert mail["to_addr"] == "ops@example.com" and "agreed to the new price" in mail["body"]
    assert "collect the difference" not in mail["body"]


def test_paid_guest_agrees_and_operator_collects_difference(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "CONCIERGE_TO", "ops@example.com")
    _catalog(price=400)
    _post(client, "test-kettle")
    d = _db()
    d.execute("UPDATE concierge_requests SET status='paid'")
    d.commit()
    d.close()
    _price_up(500)
    _answer(app_module, "yes")
    assert "collect the difference" in _outbox()[-1]["body"]


def test_guest_declines_new_price(client, app_module):
    _catalog(price=400)
    _post(client, "test-kettle")
    _price_up(500)
    _, stale = _answer(app_module, "no", price=450)  # an out-of-date page changes nothing
    assert _rows()[0]["status"] == "new"
    _, after = _answer(app_module, "no")
    assert _rows()[0]["status"] == "cancelled" and "Nothing was charged" in after


def test_paid_guest_declining_asks_for_refund(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "CONCIERGE_TO", "ops@example.com")
    _catalog(price=400)
    _post(client, "test-kettle")
    d = _db()
    d.execute("UPDATE concierge_requests SET status='paid'")
    d.commit()
    d.close()
    _price_up(500)
    _answer(app_module, "no")
    assert _rows()[0]["status"] == "paid"
    assert "refund them" in _outbox()[-1]["body"]


def test_answer_needs_a_valid_token(client, app_module):
    _catalog(price=400)
    _post(client, "test-kettle")
    _price_up(500)
    c = app_module.app.test_client()
    tok = get_csrf(c.get("/o/" + app_module.concierge_track_token(1)).get_data(as_text=True))
    assert c.post("/o/1/answer", data=dict(csrf_token=tok, answer="no", price="500")).status_code == 404
    assert _rows()[0]["status"] == "new"


def test_no_next_step_line_while_price_question_open(client, app_module):
    _catalog(price=400)
    _post(client, "test-kettle")
    _price_up(500)
    page = app_module.app.test_client().get("/o/" + app_module.concierge_track_token(1)).get_data(as_text=True)
    assert "Shall we go ahead?" in page and "track-next" not in page


def test_owed_difference_blocks_ordering_until_received(client, app_module):
    _catalog(price=400)
    _post(client, "test-kettle")
    d = _db()
    d.execute("UPDATE concierge_requests SET status='paid'")
    d.commit()
    d.close()
    _price_up(500)
    _answer(app_module, "yes")
    row = _rows()[0]
    assert row["owed_nis"] == app_module._concierge_total(row) - (400 + row["delivery_nis"] + app_module.concierge_fee(400))
    assert app_module.concierge_flag(dict(row, price_now=500, age_days=0, stage_days=0))[0] == "owed"
    admin = _admin(app_module)
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "more to collect first" in page and "packet-ready" not in page
    lst = admin.get("/admin/concierge?todo=1").get_data(as_text=True)
    assert "more to collect before ordering" in lst and "paid: order it" not in lst
    tok = get_csrf(page)
    admin.post("/admin/concierge/1/owed-received", data=dict(csrf_token=tok))
    assert _rows()[0]["owed_nis"] == 0
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "packet-ready" in page and "Difference of ₪" in page


# ------------------------------------------------------------------ round 6: paying, reminders, search, export
def test_paypalme_prefill(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "CONCIERGE_PAYPALME", "ourbayis")
    monkeypatch.setitem(app_module.ob_money.RATES, "USD", 3.7)
    _catalog(price=400)
    _post(client, "test-kettle")  # pays in USD
    row = _rows()[0]
    link = app_module.concierge_paypalme_link(row)
    total = app_module._concierge_total(row)
    import math
    assert link == "https://paypal.me/ourbayis/%dUSD" % math.ceil(total / 3.7)
    page = _admin(app_module).get("/admin/concierge/1").get_data(as_text=True)
    assert 'value="%s"' % link in page and "Filled in from your PayPal.me" in page
    monkeypatch.setattr(app_module, "CONCIERGE_PAYPALME", "")
    assert app_module.concierge_paypalme_link(row) == ""


def test_pay_button_on_tracking_page_and_reminder(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    link = "/o/" + app_module.concierge_track_token(1)
    assert "Waiting for your payment" not in app_module.app.test_client().get(link).get_data(as_text=True)
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    admin.post("/admin/concierge/1/send-quote", data=dict(csrf_token=tok, pay_link="https://paypal.me/ob/130USD"))
    assert _rows()[0]["pay_link"] == "https://paypal.me/ob/130USD"
    page = app_module.app.test_client().get(link).get_data(as_text=True)
    assert "Waiting for your payment" in page and 'href="https://paypal.me/ob/130USD"' in page
    # no reminder straight after the quote; two days later there is one
    assert "Payment reminder" not in admin.get("/admin/concierge/1").get_data(as_text=True)
    d = _db()
    d.execute("UPDATE concierge_requests SET updated_at=datetime('now', '-3 days')")
    d.commit()
    d.close()
    assert "Payment reminder" in admin.get("/admin/concierge/1").get_data(as_text=True)
    admin.post("/admin/concierge/1/send/remind", data=dict(csrf_token=tok))
    mail = _outbox()[-1]
    assert mail["subject"].startswith("A reminder:") and "https://paypal.me/ob/130USD" in mail["body"]
    # once paid, the button goes
    admin.post("/admin/concierge/1/status", data=dict(csrf_token=tok, status="paid"))
    assert "Waiting for your payment" not in app_module.app.test_client().get(link).get_data(as_text=True)


def test_list_search(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    _post(client.application.test_client(), "test-kettle", guest_name="Rivka Stein", guest_email="rivka@example.com")
    admin = _admin(app_module)
    page = admin.get("/admin/concierge?q=rivka").get_data(as_text=True)
    assert "Rivka Stein" in page and "Dan Cohen" not in page
    page = admin.get("/admin/concierge?q=%231").get_data(as_text=True)
    assert "Dan Cohen" in page and "Rivka Stein" not in page
    page = admin.get("/admin/concierge?status=new&q=dan").get_data(as_text=True)
    assert "Dan Cohen" in page and "Rivka Stein" not in page
    assert "Nothing here yet" in admin.get("/admin/concierge?q=zzz%25").get_data(as_text=True)


def test_csv_export(client, app_module):
    _catalog()
    _post(client, "test-kettle", street="Herzl 12", recipient_phone="0521234567", guest_name="=HYPERLINK(1)")
    admin = _admin(app_module)
    r = admin.get("/admin/concierge.csv")
    text = r.get_data(as_text=True)
    assert r.mimetype == "text/csv" and "concierge-orders.csv" in r.headers["Content-Disposition"]
    assert text.splitlines()[0].startswith("id,created_at,status,item")
    assert "Glass kettle" in text and "Herzl" not in text and "0521234567" not in text
    assert "=HYPERLINK" not in text.replace("'=HYPERLINK", "")  # formula-safe
    assert app_module.app.test_client().get("/admin/concierge.csv").status_code in (302, 401, 403)


# ------------------------------------------------------------------ round 7: WhatsApp, Shabbos-aware timing, stats
from datetime import date as _date, datetime as _dt


def test_working_days_and_rest_days(app_module):
    A = app_module
    thu, fri, sat, sun, mon = (_date(2026, 12, d) for d in (17, 18, 19, 20, 21))
    assert A.il_rest_day(sat) and not A.il_rest_day(fri)
    assert [A.il_working_day(d) for d in (thu, fri, sat, sun, mon)] == [True, False, False, True, True]
    assert A.working_days_between(thu, sun) == 0 and A.working_days_between(thu, mon) == 1
    assert A.il_rest_day(_date(2027, 4, 22))  # first day of Pesach 5787
    assert not A.il_working_day(_date(2027, 4, 22))


def test_quote_overdue_counts_working_days(app_module, monkeypatch):
    A = app_module
    base = dict(status="new", price_now=400, item_price_nis=400, age_days=9, stage_days=9)
    # request Thursday 20:00 Israel time (18:00 UTC in winter)
    row = dict(base, created_at="2026-12-17 18:00:00")
    monkeypatch.setattr(A, "il_now", lambda: _dt(2026, 12, 20, 10, 0))  # Sunday: still due today
    assert A.concierge_flag(row)[1] == "send the quote"
    monkeypatch.setattr(A, "il_now", lambda: _dt(2026, 12, 21, 9, 0))  # Monday: overdue
    assert A.concierge_flag(row)[1] == "quote overdue"


def test_digest_skips_shabbos(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "CONCIERGE_TO", "ops@example.com")
    _catalog()
    _post(client, "test-kettle")
    import ob_db
    monkeypatch.setattr(app_module, "il_now", lambda: _dt(2026, 12, 19, 8, 0))  # Shabbos
    with app_module.app.test_request_context("/", base_url="https://ourbayis.example"):
        db = ob_db.connect(app_module.DB_PATH)
        app_module.g.db = db
        assert app_module.send_concierge_digest(db) == 0
    monkeypatch.setattr(app_module, "il_now", lambda: _dt(2026, 12, 20, 8, 0))  # Sunday
    with app_module.app.test_request_context("/", base_url="https://ourbayis.example"):
        db = ob_db.connect(app_module.DB_PATH)
        app_module.g.db = db
        assert app_module.send_concierge_digest(db) == 1


def test_whatsapp_handoff(client, app_module):
    _catalog()
    _post(client, "test-kettle", guest_phone="+1 718 555 0100")
    admin = _admin(app_module)
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "Send the quote on WhatsApp" in page
    tok = get_csrf(page)
    r = admin.post("/admin/concierge/1/whatsapp/quote", data=dict(csrf_token=tok))
    assert r.status_code == 302 and r.headers["Location"].startswith("https://wa.me/17185550100?text=")
    from urllib.parse import unquote
    text = unquote(r.headers["Location"].split("text=", 1)[1])
    assert "Total: ₪" in text and "/o/" + app_module.concierge_track_token(1) in text
    assert "WhatsApp opened: quote" in admin.get("/admin/concierge/1").get_data(as_text=True)
    assert admin.post("/admin/concierge/1/whatsapp/delivered", data=dict(csrf_token=tok)).status_code == 400
    # no phone: no button, and the route refuses
    _post(client.application.test_client(), "test-kettle", guest_phone="")
    assert "on WhatsApp" not in admin.get("/admin/concierge/2").get_data(as_text=True)
    r = admin.post("/admin/concierge/2/whatsapp/quote", data=dict(csrf_token=tok))
    assert "wa.me" not in r.headers.get("Location", "")


def test_service_stats(client, app_module):
    _catalog()
    for name in ("A", "B", "C", "D"):
        _post(client.application.test_client(), "test-kettle", guest_name=name)
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    admin.post("/admin/concierge/1/send-quote", data=dict(csrf_token=tok, pay_link="https://paypal.me/x/1"))
    admin.post("/admin/concierge/2/status", data=dict(csrf_token=tok, status="paid"))
    admin.post("/admin/concierge/3/status", data=dict(csrf_token=tok, status="cancelled"))
    import ob_db
    db = ob_db.connect(app_module.DB_PATH)
    st = app_module.concierge_stats(db)
    assert (st["n"], st["quoted"], st["paid"], st["ordered"], st["cancelled"]) == (4, 50, 25, 0, 1)
    assert st["median_quote_h"] is not None and st["median_quote_h"] < 1
    page = admin.get("/admin/concierge").get_data(as_text=True)
    assert "Last 90 days: <strong>4</strong> requests" in page and "50% quoted" in page


def test_utc_to_israel(app_module):
    assert app_module.utc_to_il(_dt(2026, 12, 17, 18, 0)) == _dt(2026, 12, 17, 20, 0)  # winter, +2
    assert app_module.utc_to_il(_dt(2026, 7, 1, 18, 0)) == _dt(2026, 7, 1, 21, 0)  # summer, +3


# ------------------------------------------------------------------ round 8: find my order, gift note, feedback
def _find(c, email, **extra):
    tok = get_csrf(c.get("/concierge/find").get_data(as_text=True))
    return c.post("/concierge/find", data=dict(csrf_token=tok, email=email, **extra), follow_redirects=True)


def test_find_my_order_emails_links(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    _post(client.application.test_client(), "test-kettle")
    _post(client.application.test_client(), "test-kettle", guest_email="other@example.com")
    assert "Find your order" in client.get("/concierge/test-kettle").get_data(as_text=True)
    c = app_module.app.test_client()
    before = len(_outbox())
    page = _find(c, "DAN@example.com").get_data(as_text=True)
    assert "If we have gift orders under that address" in page
    mail = _outbox()[-1]
    assert len(_outbox()) == before + 1 and mail["to_addr"] == "DAN@example.com"
    for i in (1, 2):
        assert "/o/" + app_module.concierge_track_token(i) in mail["body"]
    assert "/o/" + app_module.concierge_track_token(3) not in mail["body"]


def test_find_reveals_nothing_for_unknown_or_spam(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    c = app_module.app.test_client()
    before = len(_outbox())
    page = _find(c, "nobody@example.com").get_data(as_text=True)
    assert "If we have gift orders under that address" in page and len(_outbox()) == before
    _find(c, "dan@example.com", website="http://spam")
    assert len(_outbox()) == before
    assert "doesn" in _find(c, "not-an-email").get_data(as_text=True)


def test_gift_note_reaches_the_couple(client, app_module):
    cid = _catalog()
    slug, rid = _registry(client, cid)
    guest = client.application.test_client()
    _post(guest, "test-kettle", query=f"?reg={slug}&ri={rid}", reg=slug, ri=str(rid), street="", city="",
          recipient_name="", recipient_phone="", note="Mazel tov from Aunt Miriam!")
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    admin.post("/admin/concierge/1/ordered", data=dict(csrf_token=tok, store_order_ref="K-1"))
    mail = [m for m in _outbox() if m["to_addr"] == "couple@example.com"][-1]
    assert "Mazel tov from Aunt Miriam!" in mail["body"]


def test_feedback_after_delivery(client, app_module):
    _catalog()
    _post(client, "test-kettle", guest_name="Miriam Katz")
    link = "/o/" + app_module.concierge_track_token(1)
    c = app_module.app.test_client()
    assert "How did we do?" not in c.get(link).get_data(as_text=True)
    tok = get_csrf(c.get("/contact").get_data(as_text=True))
    assert c.post(link + "/feedback", data=dict(csrf_token=tok, rating="5")).status_code == 404  # not delivered
    admin = _admin(app_module)
    atok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    admin.post("/admin/concierge/1/status", data=dict(csrf_token=atok, status="delivered"))
    page = c.get(link).get_data(as_text=True)
    assert "How did we do?" in page and 'name="rating"' in page
    c.post(link + "/feedback", data=dict(csrf_token=tok, rating="9"))
    assert _rows()[0]["rating"] == 0
    c.post(link + "/feedback", data=dict(csrf_token=tok, rating="5", feedback="Smooth and quick!", public="1"))
    row = _rows()[0]
    assert (row["rating"], row["feedback"], row["feedback_public"]) == (5, "Smooth and quick!", 1)
    assert "you rated us 5 out of 5" in c.get(link).get_data(as_text=True)
    detail = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "5/5" in detail and "may be quoted on the site" in detail and "Smooth and quick!" in detail
    lst = admin.get("/admin/concierge").get_data(as_text=True)
    assert "rated 5.0/5 by 1" in lst and "Smooth and quick!" in lst and "Miriam, 5/5" in lst


def test_feedback_not_public_without_text(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    d = _db()
    d.execute("UPDATE concierge_requests SET status='delivered'")
    d.commit()
    d.close()
    link = "/o/" + app_module.concierge_track_token(1)
    c = app_module.app.test_client()
    tok = get_csrf(c.get(link).get_data(as_text=True))
    c.post(link + "/feedback", data=dict(csrf_token=tok, rating="4", public="1"))
    assert (_rows()[0]["rating"], _rows()[0]["feedback_public"]) == (4, 0)


# ------------------------------------------------------------------ round 9: guest cancel, guest message, delivery date
def _sql(q, *args):
    d = _db()
    d.execute(q, args)
    d.commit()
    d.close()


def _track(app_module, req_id=1):
    c = app_module.app.test_client()
    link = "/o/" + app_module.concierge_track_token(req_id)
    return c, link, c.get(link).get_data(as_text=True)


def test_guest_cancels_unpaid_request(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "CONCIERGE_TO", "ops@example.com")
    _catalog()
    _post(client, "test-kettle")
    c, link, page = _track(app_module)
    assert "Cancel my request" in page and "data-confirm=" in page
    after = c.post(link + "/cancel", data=dict(csrf_token=get_csrf(page)), follow_redirects=True).get_data(as_text=True)
    row = _rows()[0]
    assert row["status"] == "cancelled" and row["street"] == "" and row["recipient_phone"] == ""
    assert "Your request is cancelled" in after and "Cancel my request" not in after
    mail = _outbox()[-1]
    assert mail["to_addr"] == "ops@example.com" and "the guest cancelled" in mail["subject"]
    hist = _admin(app_module).get("/admin/concierge/1").get_data(as_text=True)
    assert "Guest cancelled from their tracking page" in hist


def test_guest_cannot_cancel_once_paid(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    _sql("UPDATE concierge_requests SET status='paid'")
    c, link, page = _track(app_module)
    assert "Cancel my request" not in page
    after = c.post(link + "/cancel", data=dict(csrf_token=get_csrf(page)), follow_redirects=True).get_data(as_text=True)
    assert _rows()[0]["status"] == "paid" and "can&#39;t be cancelled here" in after.replace("can't", "can&#39;t")
    assert c.post("/o/1/cancel", data=dict(csrf_token=get_csrf(page))).status_code == 404


def test_guest_cancel_frees_registry_reservation(client, app_module):
    cid = _catalog()
    slug, rid = _registry(client, cid)
    guest = client.application.test_client()
    _post(guest, "test-kettle", query=f"?reg={slug}&ri={rid}", reg=slug, ri=str(rid), street="", city="",
          recipient_name="", recipient_phone="")
    claim_id = _rows()[0]["claim_id"]
    assert claim_id
    c, link, page = _track(app_module)
    c.post(link + "/cancel", data=dict(csrf_token=get_csrf(page)))
    d = _db()
    st = d.execute("SELECT status FROM claims WHERE id=?", (claim_id,)).fetchone()[0]
    d.close()
    assert st not in ("reserved", "reported")


def test_guest_message_flags_and_clears(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "CONCIERGE_TO", "ops@example.com")
    _catalog()
    _post(client, "test-kettle", guest_email="miriam@example.com")
    c, link, page = _track(app_module)
    assert "Write to us" in page
    tok = get_csrf(page)
    c.post(link + "/message", data=dict(csrf_token=tok, message="   "))
    assert _rows()[0]["guest_msg_unread"] == 0
    after = c.post(link + "/message", data=dict(csrf_token=tok, message="Please deliver after 4pm"),
                   follow_redirects=True).get_data(as_text=True)
    assert "we&#39;ve got your message" in after or "we've got your message" in after
    assert _rows()[0]["guest_msg_unread"] == 1
    mail = _outbox()[-1]
    assert mail["to_addr"] == "ops@example.com" and mail["reply_to"] == "miriam@example.com"
    assert "Please deliver after 4pm" in mail["body"]
    admin = _admin(app_module)
    detail = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "The guest wrote" in detail and "Please deliver after 4pm" in detail
    assert "the guest wrote: answer them" in admin.get("/admin/concierge?todo=1").get_data(as_text=True)
    # the reply flag outranks everything else
    d = _db()
    r = d.execute("SELECT r.*, 0 AS price_now, 0 AS age_days, 0 AS stage_days FROM concierge_requests r").fetchone()
    d.close()
    assert app_module.concierge_flag(r)[0] == "reply"
    admin.post("/admin/concierge/1/answered", data=dict(csrf_token=get_csrf(detail)))
    assert _rows()[0]["guest_msg_unread"] == 0
    assert "The guest wrote" not in admin.get("/admin/concierge/1").get_data(as_text=True)


def test_sending_the_guest_anything_clears_the_message_flag(client, app_module):
    _catalog()
    _post(client, "test-kettle", guest_phone="+1 718 555 0100")
    _sql("UPDATE concierge_requests SET guest_msg_unread=1")
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    admin.post("/admin/concierge/1/whatsapp/quote", data=dict(csrf_token=tok))
    assert _rows()[0]["guest_msg_unread"] == 0
    _sql("UPDATE concierge_requests SET guest_msg_unread=1")
    admin.post("/admin/concierge/1/send-quote", data=dict(csrf_token=tok, pay_link="https://paypal.me/x/100"))
    assert _rows()[0]["guest_msg_unread"] == 0


def test_no_message_box_once_cancelled(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    _sql("UPDATE concierge_requests SET status='cancelled'")
    c, link, page = _track(app_module)
    assert "Write to us" not in page
    assert c.post(link + "/message", data=dict(csrf_token=get_csrf(c.get("/contact").get_data(as_text=True)),
                                               message="hi")).status_code == 404


def test_parse_and_show_eta(app_module, monkeypatch):
    monkeypatch.setattr(app_module, "il_now", lambda: _dt(2026, 12, 18, 12, 0))
    assert app_module.parse_eta("2026-12-25") == "2026-12-25"
    assert app_module.parse_eta("2026-02-30") == ""
    assert app_module.parse_eta("25/12/2026") == ""
    assert app_module.parse_eta("2030-01-01") == ""
    assert app_module.parse_eta("") == ""
    assert app_module.eta_text("2026-12-25") == "25.12.2026" and app_module.eta_text("") == ""


def test_ordered_with_eta_then_late(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "il_now", lambda: _dt(2026, 12, 18, 12, 0))
    _catalog()
    _post(client, "test-kettle")
    _sql("UPDATE concierge_requests SET status='paid'")
    admin = _admin(app_module)
    detail = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert 'name="eta_date"' in detail
    admin.post("/admin/concierge/1/ordered", data=dict(csrf_token=get_csrf(detail), store_order_ref="KSP-1",
                                                      eta_date="2026-12-22"))
    row = _rows()[0]
    assert (row["status"], row["eta_date"]) == ("ordered", "2026-12-22")
    _, _, page = _track(app_module)
    assert "Expected by 22 December 2026" in page
    detail = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "expected 22.12.2026" in detail and "expected by 22.12.2026" in detail  # header + history
    assert "should arrive by 22 December 2026" in detail  # the "it's ordered" email
    # a week later, still due in the future: no "check delivery" nag
    _sql("UPDATE concierge_requests SET updated_at=datetime('now', '-8 days')")
    d = _db()
    q = ("SELECT r.*, 0 AS price_now, 0 AS age_days, julianday('now') - julianday(r.updated_at) AS stage_days"
         " FROM concierge_requests r")
    assert app_module.concierge_flag(d.execute(q).fetchone()) is None
    monkeypatch.setattr(app_module, "il_now", lambda: _dt(2026, 12, 23, 9, 0))
    flag = app_module.concierge_flag(d.execute(q).fetchone())
    d.close()
    assert flag[0] == "late" and "22.12.2026" in flag[1]
    _, _, page = _track(app_module)
    assert "We&#39;re checking with them" in page or "We're checking with them" in page
    assert "Late:" in admin.get("/admin/concierge/1").get_data(as_text=True)


def test_track_page_hebrew_round9(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    c = app_module.app.test_client()
    c.get("/?lang=he")
    page = c.get("/o/" + app_module.concierge_track_token(1)).get_data(as_text=True)
    assert "כתבו לנו" in page and "ביטול הבקשה" in page


# ------------------------------------------------------------------ round 10: write to the guest, conversation
def test_operator_writes_to_guest_and_conversation_shows(client, app_module):
    _catalog()
    _post(client, "test-kettle", guest_name="Miriam Katz", guest_email="miriam@example.com")
    c, link, page = _track(app_module)
    c.post(link + "/message", data=dict(csrf_token=get_csrf(page), message="Can it come after 4pm?\nThanks"))
    admin = _admin(app_module)
    detail = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert 'id="write"' in detail and "Answer here" in detail
    tok = get_csrf(detail)
    admin.post("/admin/concierge/1/note", data=dict(csrf_token=tok, text="   "))
    assert _rows()[0]["guest_msg_unread"] == 1  # an empty note sends nothing
    admin.post("/admin/concierge/1/note", data=dict(csrf_token=tok, text="Yes, I've asked the store for after 4pm."))
    assert _rows()[0]["guest_msg_unread"] == 0
    mail = _outbox()[-1]
    assert mail["to_addr"] == "miriam@example.com" and mail["subject"].startswith("About your gift order")
    assert mail["body"].startswith("Hi Miriam Katz,") and "after 4pm." in mail["body"]
    assert "/o/" + app_module.concierge_track_token(1) in mail["body"]
    page = c.get(link).get_data(as_text=True)
    assert "Can it come after 4pm?\nThanks" in page  # line breaks kept
    assert page.index("Can it come after 4pm?") < page.index("asked the store for after 4pm")
    assert "conc-conv-us" in page and "conc-conv-you" in page
    detail = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "We wrote: Yes" in detail  # history


def test_note_in_hebrew_and_long_messages_kept(client, app_module):
    _catalog()
    he = client.application.test_client()
    he.get("/?lang=he")
    _post(he, "test-kettle", guest_name="שרה לוי")
    long = "א" * 900
    admin = _admin(app_module)
    admin.post("/admin/concierge/1/note", data=dict(csrf_token=get_csrf(admin.get("/admin/concierge/1").get_data(
        as_text=True)), text=long))
    mail = _outbox()[-1]
    assert mail["subject"].startswith("לגבי הזמנת המתנה שלכם") and mail["body"].startswith("שלום שרה לוי,")
    conv = None
    d = _db()
    d.row_factory = __import__("sqlite3").Row
    with app_module.app.app_context():
        conv = app_module.concierge_conversation(d, 1)
    d.close()
    assert conv == [dict(who="us", text=long, at=conv[0]["at"])]
