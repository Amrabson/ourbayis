# -*- coding: utf-8 -*-
"""Small gifts and a store that charges a lot to deliver (2026-12-28): what the gift's window says, the basket's "Also from",
and one "It arrived" for what came together."""
import re
from html import unescape

import ob_delivery
from conftest import get_csrf, get_form_key
from test_basket_order import _claims, _mails, _post, _reqs, _send, shop  # noqa: F401  (a fixture)
from test_together import _run


def _text(r):
    return unescape(r.get_data(as_text=True))


def _window(page, item):
    start = page.index('id="claim-%d"' % item)
    return page[start:page.index("</dialog>", start)]


def _second_ikea(price=69):
    _run("UPDATE registry_items SET store='IKEA', url='https://www.ikea.com/il/he/p/4', price_nis=%d WHERE name='Lamp'" % price)


def test_when_a_charge_is_out_of_proportion():
    assert ob_delivery.dear("IKEA", 69) == 290 and ob_delivery.dear("IKEA", 580) == 290
    assert ob_delivery.dear("IKEA", 581) == 0 and ob_delivery.dear("IKEA", 0) == 0
    assert ob_delivery.dear("KSP", 20) == 0                        # an ordinary parcel's charge
    assert ob_delivery.dear("A shop nobody knows", 20) == 0        # an estimate of ours isn't said as theirs


def test_the_window_says_it_and_starts_from_the_money(shop):  # noqa: F811
    guest, slug, ids = shop
    page = _text(guest.get(f"/r/{slug}?lang=en"))
    box = _window(page, ids["Towels"])
    assert "Delivery from IKEA costs ₪290, even for one small gift." in box and "No delivery to pay" in box
    assert 'value="cash" checked' in box and 'value="buy" checked' not in box
    assert "Add another gift" not in box                           # it's the only one from there
    box = _window(page, ids["Kettle"])
    assert "give-dear" not in box and 'value="buy" checked' in box and 'value="cash" checked' not in box
    _second_ikea()
    box = _window(_text(guest.get(f"/r/{slug}?lang=en")), ids["Towels"])
    assert "Add another gift from IKEA" in box and f'/basket?items={ids["Towels"]}"' in box
    _run("UPDATE registries SET paypal_url=''")                    # no way to send money: the store stays picked
    box = _window(_text(guest.get(f"/r/{slug}?lang=en")), ids["Towels"])
    assert 'value="buy" checked' in box and "₪290" in box
    assert "המשלוח מ-IKEA עולה ₪290" in _text(guest.get(f"/r/{slug}?lang=he"))


def test_the_basket_adds_one_from_the_same_store(shop):  # noqa: F811
    guest, slug, ids = shop
    url = f"/r/{slug}/basket"
    page = _text(guest.get(f"{url}?items={ids['Towels']}&lang=en"))
    assert "Delivery, if you buy from the store yourself:" in page and "₪290" in page and "basket-same" not in page
    _second_ikea()
    page = _text(guest.get(f"{url}?items={ids['Towels']},{ids['Kettle']}"))
    assert "Also from IKEA" in page and f'name="add" value="{ids["Lamp"]}"' in page and "Also from KSP" not in page
    data = dict(csrf_token=get_csrf(page), form_key=get_form_key(page), item=[ids["Towels"], ids["Kettle"]], add=ids["Lamp"],
                guest_name="Rivka", message="Mazel tov!")
    page = _text(guest.post(url, data=data))
    assert f'data-basket-ids="{ids["Towels"]},{ids["Kettle"]},{ids["Lamp"]}"' in page
    assert 'value="Rivka"' in page and "Mazel tov!" in page and not _claims()       # nothing is sent yet
    assert page.count("₪290") == 1 and "Also from KSP" in page                      # one charge for both; KSP's platta is next
    # junk, a gift of somebody else's and one that's gone are not added
    for bad in ("x", "99999"):
        page = _text(guest.post(url, data=dict(data, add=bad, item=[ids["Towels"]])))
        assert f'data-basket-ids="{ids["Towels"]}"' in page
    page = _text(guest.post(url, data=dict({k: v for k, v in data.items() if k != "add"}, item=[ids["Towels"], ids["Lamp"]], remove=ids["Lamp"])))
    assert f'data-basket-ids="{ids["Towels"]}"' in page and "Also from IKEA" not in page    # what they took out isn't offered back
    _run("UPDATE registry_items SET availability='unavailable' WHERE name='Lamp'")
    assert "Also from IKEA" not in _text(guest.get(f"{url}?items={ids['Towels']}"))


def test_the_couples_check_says_what_a_payment_link_is_for(shop, client):  # noqa: F811
    assert "even for one small gift" not in _text(client.get("/registry/check?lang=en"))
    _run("UPDATE registries SET paypal_url=''")
    assert "Delivery from IKEA costs ₪290, even for one small gift. With a payment link" in _text(client.get("/registry/check"))


def _basket(shop, ways=("buy", "buy", "cash")):  # noqa: F811
    guest, slug, ids = shop
    _post(guest, slug, [ids[n] for n in ("Kettle", "Platta", "Towels")], ways)


def test_one_press_for_everything_that_came(shop, client, app_module, monkeypatch):  # noqa: F811
    monkeypatch.setattr(app_module.ob_mail, "configured", lambda: True)
    _basket(shop)
    page = _text(client.get("/dashboard?lang=en"))
    assert page.count('came-with"') == 1 and "All 3 arrived" in page and page.count('name="with"') == 2
    first, others = re.search(r'came-with" method="post" action="/claim/(\d+)/confirm">(.*?)</form>', page, re.S).groups()
    before = len(_mails())
    client.post(f"/claim/{first}/confirm", data=dict(csrf_token=get_csrf(page), **{"with": re.findall(r'name="with" value="(\d+)"', others)}))
    assert {c["status"] for c in _claims()} == {"received"} and all(c["confirmed_at"] for c in _claims())
    sent = _mails()[before:]
    assert len(sent) == 1 and "and 2 more" in sent[0]["body"]
    assert "came-with" not in _text(client.get("/dashboard"))


def test_only_what_came_together_goes_along(shop, client):  # noqa: F811
    _basket(shop)
    _run("UPDATE claims SET group_id=NULL WHERE id=2")
    _run("UPDATE claims SET expires_at='2020-01-01 00:00:00' WHERE id=3")
    page = _text(client.get("/dashboard?lang=en"))
    assert "came-with" not in page
    client.post("/claim/1/confirm", data=dict(csrf_token=get_csrf(page), **{"with": ["2", "3", "x", "1"]}))
    assert [c["status"] for c in _claims()] == ["received", "reserved", "reserved"]


def test_an_order_nobody_paid_for_does_not_go_along(shop, client):  # noqa: F811
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ("order", "order"))
    assert len(_reqs()) == 2
    assert "came-with" not in _text(client.get("/dashboard?lang=en"))
