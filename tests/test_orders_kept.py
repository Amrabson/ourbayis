# -*- coding: utf-8 -*-
"""Orders we place for a guest among their other gifts, and a payment link that no longer fits the total (2026-12-24)."""
import re

import pytest

import i18n
from conftest import get_csrf
from test_basket_order import _admin, _claims, _mails, _reqs, _send, shop  # noqa: F401
from test_v11 import _run

PAY = "https://pay.example/x"


@pytest.fixture
def quoted(shop, app_module, monkeypatch):  # noqa: F811
    """A kettle and a platta asked for together, with a payment link sent for both. (guest, admin, token, urls)"""
    monkeypatch.setattr(app_module, "CONCIERGE_TO", "ops@example.com")
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"])
    admin = _admin(app_module)
    urls = ["/o/" + app_module.concierge_track_token(r["id"]) for r in _reqs()]
    tok = get_csrf(admin.get("/admin/concierge/%d" % _reqs()[0]["id"]).get_data(as_text=True))
    admin.post("/admin/concierge/%d/send-quote" % _reqs()[0]["id"], data=dict(csrf_token=tok, pay_link=PAY))
    return guest, admin, tok, urls


def _html(client, url, lang="en"):
    return client.get(url + "?lang=" + lang).get_data(as_text=True)


def test_no_payment_button_while_a_price_is_being_asked_about(quoted):
    guest, _adm, _tok, (kettle, platta) = quoted
    assert PAY in _html(guest, kettle) and PAY in _html(guest, platta)
    _run("UPDATE catalog_items SET price_nis=260 WHERE seed_key='t-kettle'")
    page, other = _html(guest, kettle), _html(guest, platta)
    assert "Shall we go ahead?" in page and PAY not in page
    # the link is for both, so it's gone from the other one too, which says where to answer
    assert PAY not in other and "Its price has changed. Please answer there first." in other
    assert "Once your payment reaches us" not in other
    assert "המחיר השתנה. ענו שם קודם." in _html(guest, platta, "he")


def test_agreeing_to_a_new_price_takes_the_old_payment_link_away(quoted):
    guest, admin, _tok, (kettle, platta) = quoted
    _run("UPDATE catalog_items SET price_nis=260 WHERE seed_key='t-kettle'")
    r = guest.post(kettle + "/answer", data=dict(csrf_token=get_csrf(_html(guest, kettle)), price="260", answer="yes"),
                   follow_redirects=True).get_data(as_text=True)
    assert "we&#39;ll email you a new payment link" in r and PAY not in r
    assert [(q["status"], q["pay_link"]) for q in _reqs()] == [("new", ""), ("new", "")]
    assert PAY not in _html(guest, platta)
    note = _mails()[-1]
    assert note["to_addr"] == "ops@example.com" and "was for ₪1,350 and is off their page: send a new quote" in note["body"]
    page = admin.get("/admin/concierge/%d" % _reqs()[0]["id"]).get_data(as_text=True)
    assert "The total is now ₪1,410 (the payment link was for ₪1,350): send a new quote" in page


@pytest.mark.parametrize("what", ["reprice", "delivery"])
def test_the_operators_own_change_of_the_total_does_too(quoted, what):
    _guest, admin, tok, _urls = quoted
    _run("UPDATE catalog_items SET price_nis=260 WHERE seed_key='t-kettle'")
    r = admin.post("/admin/concierge/%d/%s" % (_reqs()[0]["id"], what), data=dict(csrf_token=tok, delivery_nis="50"),
                   follow_redirects=True).get_data(as_text=True)
    assert "Send a new quote" in r and [q["status"] for q in _reqs()] == ["new", "new"]


def test_the_link_stays_when_the_total_does(quoted):
    _guest, admin, tok, _urls = quoted
    admin.post("/admin/concierge/%d/delivery" % _reqs()[0]["id"], data=dict(csrf_token=tok, delivery_nis="35"))
    assert [(q["status"], q["pay_link"]) for q in _reqs()] == [("quoted", PAY)] * 2


def test_no_payment_reminder_with_a_link_for_the_old_total(quoted):
    _guest, admin, _tok, _urls = quoted
    _run("UPDATE concierge_requests SET updated_at=datetime('now', '-3 days')")
    url = "/admin/concierge/%d" % _reqs()[0]["id"]
    assert "Payment reminder" in admin.get(url).get_data(as_text=True)
    _run("UPDATE catalog_items SET price_nis=260 WHERE seed_key='t-kettle'")
    assert "Payment reminder" not in admin.get(url).get_data(as_text=True)


def test_the_guests_device_remembers_an_order(quoted, shop):  # noqa: F811
    guest, _adm, _tok, (kettle, platta) = quoted
    page = _html(guest, "/concierge/thanks")
    first = _reqs()[0]["id"]
    assert f'data-my-gift="{kettle}" data-key="o{first}"' in page
    assert 'data-name="Order: Kettle and 1 more"' in page and 'data-name-he="הזמנה: ' in page
    assert f'data-my-gift="{platta}" data-key="o{first}"' in _html(guest, platta)   # one line for the two
    # one of them cancelled: what's left is what the device keeps, also from the cancelled one's page
    guest.post(kettle + "/cancel", data=dict(csrf_token=get_csrf(_html(guest, kettle))))
    page = _html(guest, kettle)
    assert f'data-my-gift="{platta}"' in page and "data-gone" not in page and 'data-name="Order: Platta"' in page
    guest.post(platta + "/cancel", data=dict(csrf_token=get_csrf(_html(guest, platta))))
    assert "data-gone" in _html(guest, platta)


def test_find_your_gift_lists_orders_too(shop, app_module, monkeypatch):  # noqa: F811
    monkeypatch.setattr(app_module.ob_mail, "configured", lambda: True)
    monkeypatch.setattr(app_module, "_mail_host_trusted", lambda: True)
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Towels"]], ["order", "buy"])
    page = guest.get("/my-gifts").get_data(as_text=True)
    assert "data-your-gifts" in page
    guest.post("/my-gifts", data=dict(csrf_token=get_csrf(page), email="Aunt@example.com"))
    body = _mails()[-1]["body"]
    order, own = re.search(r"Kettle, for .*\n\S+(/o/\S+)", body), re.search(r"Towels, for .*\n\S+(/g/\S+)", body)
    assert guest.get(order.group(1)).status_code == 200 and guest.get(own.group(1)).status_code == 200


def test_a_thank_you_for_a_gift_we_ordered_is_on_the_orders_page(shop, app_module, client, monkeypatch):  # noqa: F811
    monkeypatch.setattr(app_module.ob_mail, "configured", lambda: True)
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"]], ["order"])
    admin, req = _admin(app_module), _reqs()[0]["id"]
    tok = get_csrf(admin.get(f"/admin/concierge/{req}").get_data(as_text=True))
    admin.post(f"/admin/concierge/{req}/ordered", data=dict(csrf_token=tok, store_order_ref="X1"))
    claim = _claims()[0]["id"]
    page = client.get("/dashboard/thanks").get_data(as_text=True)
    client.post(f"/claim/{claim}/thanked", data=dict(csrf_token=get_csrf(page), back="thanks", send="1", note="It boils so fast!"))
    mail = _mails()[-1]
    assert mail["to_addr"] == "aunt@example.com" and "/g/" not in mail["body"]
    link = re.search(r"/o/\S+", mail["body"]).group(0)
    page = guest.get(link).get_data(as_text=True)
    assert "It boils so fast!" in page and "A thank-you from Sarah &amp; Dovid" in page
    # its /g/ page, which tells a guest to buy the gift, leads there too
    with app_module.app.test_request_context():
        old = "/g/" + app_module.gift_page_token(claim)
    r = guest.get(old)
    assert r.status_code == 302 and "/o/" in r.headers["Location"]
    client.post(f"/claim/{claim}/thanked", data=dict(csrf_token=get_csrf(client.get("/dashboard/thanks").get_data(as_text=True)), do="undo"))
    assert "It boils" not in guest.get(link).get_data(as_text=True)   # "Undo"


def test_a_long_message_reaches_the_order_whole(shop):  # noqa: F811
    guest, slug, ids = shop
    page = guest.get(f"/r/{slug}?lang=en").get_data(as_text=True)
    words = "m" * 900 + " end"
    r = guest.post(f"/r/{slug}/claim/{ids['Kettle']}", data=dict(csrf_token=get_csrf(page), give="order", guest_name="Aunt",
                                                                 guest_email="aunt@example.com", message=words))
    assert r.status_code == 307
    page = guest.post(r.headers["Location"], data=dict(csrf_token=get_csrf(page), give="order", guest_name="Aunt",
                                                       message=words)).get_data(as_text=True)
    assert words in page and re.search(r'name="note"[^>]*maxlength="1000"', page)


def test_the_new_strings_are_in_both_languages():
    for k in ("yours_order_tag", "conc_track_price_yes_link", "conc_track_asking", "ask_closed", "asks_gone",
              "thanks_note_see", "thanks_note_saved", "thanks_note_off"):
        assert i18n.T_EN[k] and re.search("[א-ת]", i18n.T_HE[k])
