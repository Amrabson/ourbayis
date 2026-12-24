"""The couple has OurBayis order what nobody gave (2026-12-24, migration 64)."""
import re

import pytest

import i18n
from conftest import get_csrf, get_form_key
from test_basket_order import _admin, _claims, _mails, _reqs, _send, shop  # noqa: F401  (shop is a fixture)
from test_p2 import _db

ADDRESS = dict(guest_name="Sarah", guest_email="a@b.com", recipient_name="Sarah & Dovid", street="12 Yafo", apt="4",
               city="Jerusalem", recipient_phone="0521234567", currency="ILS", consent="1", note="After six, please")


@pytest.fixture
def couple(client, shop):  # noqa: F811
    guest, slug, ids = shop
    return client, guest, slug, ids


def _choose(client, ids, **extra):
    page = client.get("/registry/left/order").get_data(as_text=True)
    return client.post("/registry/left/order", data=dict(csrf_token=get_csrf(page), item=[str(i) for i in ids], **extra))


def _order(client, ids, **extra):
    page = _choose(client, ids).get_data(as_text=True)
    data = dict(ADDRESS, csrf_token=get_csrf(page), form_key=get_form_key(page), step="order", item=[str(i) for i in ids])
    data.update(extra)
    return client.post("/registry/left/order", data=data)


def _item(ids, name):
    return _db().execute("SELECT * FROM registry_items WHERE id=?", (ids[name],)).fetchone()


def test_offered_only_with_something_to_order(couple, app_module, monkeypatch):
    client, guest, slug, ids = couple
    assert "Choose what to order" in client.get("/registry/left").get_data(as_text=True)
    page = client.get("/registry/left/order").get_data(as_text=True)
    assert 'value="%d"' % ids["Towels"] in page and "×4" in page and 'value="%d"' % ids["Lamp"] not in page
    assert " checked" not in page and client.get("/registry/left/order?all=1").get_data(as_text=True).count(" checked") == 3
    assert guest.get("/registry/left/order").status_code == 302   # only for the couple
    monkeypatch.setattr(app_module, "CONCIERGE_ON", False)
    assert "Choose what to order" not in client.get("/registry/left").get_data(as_text=True)
    assert client.get("/registry/left/order").status_code == 404


def test_the_price_first_and_nothing_happens_until_it_is_sent(couple):
    client, guest, slug, ids = couple
    assert _choose(client, []).status_code == 400
    page = _choose(client, [ids["Kettle"], ids["Towels"]]).get_data(as_text=True)
    # 200 + 4 x 150; the fee is per gift: 35 and 48
    assert "₪800" in page and "₪83" in page and 'name="street"' in page and "comes off your registry" in page
    assert 'value="a@b.com"' in page and not _reqs() and not _item(ids, "Kettle")["archived"]
    assert _choose(client, [ids["Kettle"]], back="1").get_data(as_text=True).count(" checked") == 1
    for extra, said in ((dict(street=""), "check the highlighted fields"), (dict(consent=""), i18n.T_EN["conc_err_consent"]), (dict(guest_email="x"), i18n.T_EN["conc_err_email"])):
        r = _order(client, [ids["Kettle"]], **extra)
        assert r.status_code == 400 and not _reqs() and said in r.get_data(as_text=True)


def test_an_order_takes_the_gifts_off_the_registry(couple, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", "owner@example.com")
    client, guest, slug, ids = couple
    r = _order(client, [ids["Kettle"], ids["Towels"]])
    assert r.status_code == 302 and "/concierge/thanks" in r.headers["Location"]
    reqs = {q["item_price_nis"]: q for q in _reqs()}
    kettle, towels = reqs[200], reqs[600]
    assert (towels["qty"], towels["fee_nis"], kettle["street"], kettle["registry_id"], kettle["claim_id"]) == (
        4, 48, "12 Yafo", None, None)
    assert kettle["together"] == towels["together"] and kettle["record_id"] and towels["record_id"]
    assert _item(ids, "Kettle")["archived"] and _item(ids, "Towels")["archived"] and not _claims()
    assert "Kettle" not in guest.get(f"/r/{slug}").get_data(as_text=True)
    thanks = client.get(r.headers["Location"]).get_data(as_text=True)
    assert "Towels ×4" in thanks and 'href="/registry/left"' in thanks
    mine = [m for m in _mails() if m["to_addr"] == "a@b.com"]
    assert len(mine) == 1 and "delivered to Sarah & Dovid, 12 Yafo 4, Jerusalem" in mine[0]["body"]
    owner = [m for m in _mails() if m["to_addr"] == "owner@example.com"][-1]
    assert "for their own home" in owner["body"] and "0521234567" in owner["body"]
    track = client.get("/o/" + app_module.concierge_track_token(towels["id"])).get_data(as_text=True)
    assert "×4</span>" in track
    # it's followed on "What's left to buy"; it can't be put back by hand, and it hasn't arrived yet
    left = client.get("/registry/left").get_data(as_text=True)
    assert "We&#39;re ordering these for you" in left and "Towels ×4" in left and "/back" not in left
    tok = get_csrf(left)
    client.post(f"/registry/items/{ids['Kettle']}/restore", data=dict(csrf_token=tok))
    assert client.post(f"/registry/left/{kettle['record_id']}/back", data=dict(csrf_token=tok)).status_code == 404
    assert _item(ids, "Kettle")["archived"]
    assert "Kettle" not in client.get("/registry/receipts").get_data(as_text=True)
    assert f"/registry/items/{ids['Kettle']}/restore" not in client.get("/registry/items").get_data(as_text=True)
    # the owner's page has the address in boxes; once delivered it's on the receipts page, dated
    admin = _admin(app_module)
    page = admin.get(f"/admin/concierge/{kettle['id']}").get_data(as_text=True)
    assert "for their own home" in page and "House number" in page and "After six, please" in page
    admin.post(f"/admin/concierge/{kettle['id']}/status", data=dict(csrf_token=get_csrf(page), status="delivered"))
    assert "Kettle" in client.get("/registry/receipts").get_data(as_text=True)
    assert _db().execute("SELECT got_on FROM home_records WHERE id=?", (kettle["record_id"],)).fetchone()[0]
    assert "Your order has been delivered: Kettle." in admin.get(f"/admin/concierge/{kettle['id']}").get_data(as_text=True)


@pytest.mark.parametrize("who", ["couple", "owner"])
def test_cancelling_puts_it_back(couple, app_module, who):
    client, guest, slug, ids = couple
    _order(client, [ids["Kettle"]])
    q = _reqs()[0]
    if who == "couple":
        url = "/o/" + app_module.concierge_track_token(q["id"])
        client.post(url + "/cancel", data=dict(csrf_token=get_csrf(client.get(url).get_data(as_text=True))))
    else:
        admin = _admin(app_module)
        page = admin.get(f"/admin/concierge/{q['id']}").get_data(as_text=True)
        admin.post(f"/admin/concierge/{q['id']}/status", data=dict(csrf_token=get_csrf(page), status="cancelled"))
    assert _reqs()[0]["status"] == "cancelled" and not _item(ids, "Kettle")["archived"]
    assert not _db().execute("SELECT 1 FROM home_records").fetchone()
    assert "Kettle" in guest.get(f"/r/{slug}").get_data(as_text=True)


def test_only_what_guests_do_not_give(couple, app_module):
    client, guest, slug, ids = couple
    _send(guest, slug, [ids["Towels"]], ["buy"])   # a guest gives one of the four
    _order(client, [ids["Towels"]])
    q = _reqs()[0]
    assert (q["qty"], q["item_price_nis"]) == (3, 450)
    assert (_item(ids, "Towels")["qty_wanted"], _item(ids, "Towels")["archived"]) == (1, 0)
    url = "/o/" + app_module.concierge_track_token(q["id"])
    client.post(url + "/cancel", data=dict(csrf_token=get_csrf(client.get(url).get_data(as_text=True))))
    assert _item(ids, "Towels")["qty_wanted"] == 4


def test_a_guest_was_quicker(couple):
    client, guest, slug, ids = couple
    _send(guest, slug, [ids["Kettle"]], ["buy"])
    r = _order(client, [ids["Platta"]], item=[str(ids["Kettle"]), str(ids["Platta"])])
    page = r.get_data(as_text=True)
    assert r.status_code == 409 and "was just given" in page and not _reqs()
    assert 'value="%d"' % ids["Platta"] in page and 'name="item" value="%d"' % ids["Kettle"] not in page


def test_sending_twice_orders_once(couple):
    client, guest, slug, ids = couple
    page = _choose(client, [ids["Kettle"]]).get_data(as_text=True)
    data = dict(ADDRESS, csrf_token=get_csrf(page), form_key=get_form_key(page), step="order", item=str(ids["Kettle"]))
    for _ in range(2):
        assert "/concierge/thanks" in client.post("/registry/left/order", data=data).headers["Location"]
    assert len(_reqs()) == 1


def test_the_gift_window_passes_on_how_many(couple):
    client, guest, slug, ids = couple
    page = guest.get(f"/r/{slug}").get_data(as_text=True)
    r = guest.post(f"/r/{slug}/claim/{ids['Towels']}", data=dict(csrf_token=get_csrf(page), guest_name="Rivka", give="order", qty="2"))
    assert r.status_code == 307
    form = guest.post(r.headers["Location"], data=dict(csrf_token=get_csrf(page), guest_name="Rivka", give="order", qty="2"))
    html = form.get_data(as_text=True)
    assert "(2 × ₪150)" in html and re.search(r'name="qty" value="2"', html)
    guest.post(r.headers["Location"].split("?")[0], data=dict(
        csrf_token=get_csrf(html), reg=slug, ri=ids["Towels"], qty="2", guest_name="Rivka", guest_email="r@example.com", consent="1"))
    assert _reqs()[0]["qty"] == 2 and _claims()[0]["qty"] == 2


def test_a_gift_from_their_own_link_shows_the_price_too(couple):
    client, guest, slug, ids = couple
    db = _db()
    db.execute("UPDATE registry_items SET catalog_id=NULL WHERE name='Kettle'")
    db.commit()
    html = guest.get(f"/concierge/link?reg={slug}&ri={ids['Kettle']}").get_data(as_text=True)
    assert "₪270" in html and "How the price works" not in html   # 200 + 35 + 35
    assert "How the price works" in guest.get("/concierge/link").get_data(as_text=True)


def test_hebrew(couple):
    client, guest, slug, ids = couple
    client.get("/lang/he")
    assert "לבחור מה להזמין" in client.get("/registry/left").get_data(as_text=True)
    assert "זה ירד מהרשימה" in _choose(client, [ids["Kettle"]]).get_data(as_text=True)
    assert {k for k in i18n.T_EN if k.startswith("left_order")} == {k for k in i18n.T_HE if k.startswith("left_order")}


def test_send_a_gift_offers_it_only_when_the_service_is_on(client, app_module, monkeypatch):
    assert "or have us order it for you" in client.get("/send").get_data(as_text=True)
    monkeypatch.setattr(app_module, "CONCIERGE_ON", False)
    page = client.get("/send").get_data(as_text=True)
    assert "have us order it" not in page and "You order and pay at the store." in page
