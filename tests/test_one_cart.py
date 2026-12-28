# -*- coding: utf-8 -*-
"""Several gifts of one order, bought at the store in one go (2026-12-28): marked together, one email to the couple and one to the
guest. Until now each was marked by itself, and a set of five was five emails to each of them."""
import re
from datetime import date, timedelta
from html import unescape

import pytest

from i18n import format_date
from test_basket_order import _admin, _mails, _reqs, _send, shop  # noqa: F401  (a fixture)
from test_order_couple import _post, _status, _to
from test_together import _in, _links, _order, _run, _start

GUEST, COUPLE = "aunt@example.com", "a@b.com"
ETA, LATER = ((date.today() + timedelta(days=n)).isoformat() for n in (17, 23))   # (a set day in January passed, and the emails left it out)


@pytest.fixture
def paid(shop, app_module):  # noqa: F811
    """A kettle and a platta from KSP and towels from IKEA, asked for together and paid for."""
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Platta"], ids["Towels"]], ["order"] * 3, note="Mazel tov!", message="Mazel tov!")
    admin = _admin(app_module)
    _status(admin, _reqs()[0]["id"], "paid")
    return admin, [r["id"] for r in _reqs()]


def _page(admin, req):
    return unescape(admin.get(f"/admin/concierge/{req}").get_data(as_text=True))


def _ordered(admin, req, **data):
    return unescape(_post(admin, f"/admin/concierge/{req}/ordered", f"/admin/concierge/{req}", **dict(dict(store_order_ref="K1"), **data)))


def _with(page):
    """The gifts offered beside this one: {id: ticked}."""
    return {int(i): bool(c) for i, c in re.findall(r'name="with" value="(\d+)"( checked)?', page)}


def test_the_packet_has_all_that_goes_in_the_same_cart(paid):
    admin, (kettle, platta, towels) = paid
    page = _page(admin, kettle)
    assert _with(page) == {platta: True} and "Put these in the same cart" in page and "https://ksp.co.il/web/item/2" in page
    assert _with(_page(admin, platta)) == {kettle: True} and "Mazel tov!" in _page(admin, platta).split("Add the gift note")[1][:600]
    assert _with(_page(admin, towels)) == {} and "Put these in the same cart" not in _page(admin, towels)


def test_what_isnt_ready_stays_out(paid):
    admin, (kettle, platta, _towels) = paid
    _run("UPDATE concierge_requests SET owed_nis=40 WHERE id=?", platta)
    assert _with(_page(admin, kettle)) == {}
    _run("UPDATE concierge_requests SET owed_nis=0 WHERE id=?", platta)
    _run("UPDATE catalog_items SET price_nis=1100 WHERE seed_key='t-platta'")             # the guest has to hear about it first
    assert _with(_page(admin, kettle)) == {}
    _run("UPDATE catalog_items SET price_nis=1000 WHERE seed_key='t-platta'")
    _run("UPDATE concierge_requests SET status='quoted' WHERE id=?", platta)
    assert _with(_page(admin, kettle)) == {}


def test_a_gift_that_isnt_free_any_more_stays_out(paid):
    """Its page says to write to the guest before ordering it, so another gift's page can't put it in the cart."""
    admin, (kettle, platta, _towels) = paid
    _run("UPDATE claims SET status='expired' WHERE id=(SELECT claim_id FROM concierge_requests WHERE id=?)", platta)
    _run("UPDATE registry_items SET archived=1 WHERE name='Platta'")
    assert "gift isn't free any more" in _page(admin, platta)
    assert _with(_page(admin, kettle)) == {}
    _ordered(admin, kettle, **{"with": [platta]})
    assert [r["status"] for r in _reqs()] == ["ordered", "paid", "paid"]


def test_what_the_couple_confirmed_isnt_announced_again(paid, client):
    """The guest got the registry's own "your gift arrived" for the kettle."""
    admin, (kettle, platta, _towels) = paid
    _ordered(admin, kettle, **{"with": [platta]})
    _post(client, f"/claim/{_reqs()[0]['claim_id']}/confirm")
    _status(admin, platta, "delivered")
    assert [r["status"] for r in _reqs()] == ["delivered", "delivered", "paid"]
    _post(admin, f"/admin/concierge/{platta}/send/delivered", f"/admin/concierge/{platta}")
    assert "The gift you sent, Platta, has been delivered." in _to(GUEST)[-1]["body"]


def test_one_order_is_one_email_to_the_couple(paid):
    admin, (kettle, platta, towels) = paid
    before = len(_to(COUPLE))
    said = _ordered(admin, kettle, eta_date=ETA, store_paid_nis="1230", **{"with": [platta, towels]})
    assert "Marked 2 gifts as ordered (store order K1)." in said and f"Still to order: #{towels} Towels at IKEA." in said
    rows = _reqs()
    assert [(r["status"], r["store_order_ref"]) for r in rows] == [("ordered", "K1"), ("ordered", "K1"), ("paid", "")]   # IKEA isn't KSP
    assert sum(r["store_paid_nis"] for r in rows[:2]) == 1230 and rows[0]["store_paid_nis"] < 300 < rows[1]["store_paid_nis"]
    mail, = _to(COUPLE)[before:]
    assert mail["subject"] == "Aunt Rivka's gifts are on their way"
    assert f"• Kettle\n• Platta\n\nWe ordered them from KSP. They should arrive by {format_date(ETA, 'en')}." in mail["body"]
    assert mail["body"].count("Mazel tov!") == 1 and "reports having bought" not in mail["body"]
    assert {c["status"] for c in _run("SELECT status FROM claims WHERE item_id IN (SELECT id FROM registry_items WHERE store='KSP')")} == {"reported"}


def test_one_email_to_the_guest_and_the_others_know(paid):
    admin, (kettle, platta, _towels) = paid
    _ordered(admin, kettle, eta_date=ETA, **{"with": [platta]})
    page = _page(admin, platta)
    assert "The guest hasn't been told yet: It's ordered (one email for 2 gifts)" in page
    _post(admin, f"/admin/concierge/{kettle}/send/ordered", f"/admin/concierge/{kettle}")
    mail = _to(GUEST)[-1]
    assert mail["subject"] == "We've ordered Kettle and 1 more"
    assert f"We've ordered these from KSP (store order K1), and they should arrive by {format_date(ETA, 'en')}:\n• Kettle\n• Platta\n" in mail["body"]
    assert "hasn't been told yet" not in _page(admin, platta)


def test_one_that_was_left_out_is_told_by_itself(paid):
    admin, (kettle, platta, _towels) = paid
    _ordered(admin, kettle)                                                                 # its box was unticked
    assert [r["status"] for r in _reqs()] == ["ordered", "paid", "paid"]
    assert _to(COUPLE)[-1]["subject"] == "Aunt Rivka's gift is on its way: Kettle"
    assert "is on its way: Kettle. We ordered it from KSP." in _to(COUPLE)[-1]["body"]
    _post(admin, f"/admin/concierge/{kettle}/send/ordered", f"/admin/concierge/{kettle}")
    assert _to(GUEST)[-1]["subject"] == "Kettle has been ordered"
    _ordered(admin, platta)                                                                 # the same order at the store after all
    _post(admin, f"/admin/concierge/{platta}/send/ordered", f"/admin/concierge/{platta}")
    assert _to(GUEST)[-1]["subject"] == "Platta has been ordered"                           # they know about the kettle


def test_what_came_together_is_marked_together(paid):
    admin, (kettle, platta, towels) = paid
    _ordered(admin, kettle, **{"with": [platta]})
    page = _page(admin, kettle).split('class="adm-now adm-now-first"')[1].split("</section>")[0]
    assert _with(page) == {platta: False}                                                   # stores split deliveries: nothing is ticked
    r = _post(admin, f"/admin/concierge/{kettle}/status", f"/admin/concierge/{kettle}", status="delivered", **{"with": [platta, towels]})
    assert f"Also #{platta}." in unescape(r)
    assert [x["status"] for x in _reqs()] == ["delivered", "delivered", "paid"]
    _post(admin, f"/admin/concierge/{platta}/send/delivered", f"/admin/concierge/{platta}")
    mail = _to(GUEST)[-1]
    assert mail["subject"] == "Delivered: Kettle and 1 more" and "The gifts you sent have been delivered:\n• Kettle\n• Platta" in mail["body"]
    assert "packet-sent" in _page(admin, kettle).split('id="update-delivered"')[1][:300]


def test_a_corrected_number_or_day_is_for_the_whole_order(paid):
    """Changed on one gift only, the others kept the wrong number: they were no longer one order, and the guest got two emails."""
    admin, (kettle, platta, towels) = paid
    _ordered(admin, kettle, store_paid_nis="1200", **{"with": [platta]})
    share = [r["store_paid_nis"] for r in _reqs()]
    packet = _page(admin, kettle).split('class="packet-done"')[1].split("</form>")[0]
    assert _with(packet) == {platta: True} and "What the store charged for this one" in packet
    said = _ordered(admin, kettle, store_order_ref="K2", eta_date=ETA, store_paid_nis=str(share[0]), **{"with": [platta, towels]})
    assert "Saved for 2 gifts (store order K2)." in said
    rows = _reqs()
    assert [(r["status"], r["store_order_ref"], r["eta_date"]) for r in rows] == [("ordered", "K2", ETA)] * 2 + [("paid", "", "")]
    assert [r["store_paid_nis"] for r in rows] == share                                     # it's one gift's share, not the order's total
    assert "one email for 2 gifts" in _page(admin, platta)
    _ordered(admin, platta, store_order_ref="K3")                                           # its box was unticked: sent again by itself
    assert [r["store_order_ref"] for r in _reqs()] == ["K2", "K3", ""]


def test_the_note_to_self_leaves_the_order_number_alone(paid):
    admin, (kettle, _platta, towels) = paid
    _ordered(admin, kettle, eta_date=ETA)
    form = _page(admin, kettle).split(f'action="/admin/concierge/{kettle}/save"')[1].split("</form>")[0]
    assert "store_order_ref" not in form and "store_order_ref" in _page(admin, towels).split(f"/{towels}/save")[1].split("</form>")[0]
    _post(admin, f"/admin/concierge/{kettle}/save", f"/admin/concierge/{kettle}", admin_note="Called KSP")
    row = _reqs()[0]
    assert (row["store_order_ref"], row["eta_date"], row["admin_note"]) == ("K1", ETA, "Called KSP")
    # moved along by hand, before there's a number: the day can be written down
    _status(admin, towels, "ordered")
    assert 'name="eta_date"' in _page(admin, towels).split(f"/{towels}/save")[1].split("</form>")[0]
    _post(admin, f"/admin/concierge/{towels}/save", f"/admin/concierge/{towels}", eta_date=LATER, store_order_ref="")
    assert _reqs()[2]["eta_date"] == LATER


def test_in_hebrew(shop, client, app_module):  # noqa: F811
    guest, slug, ids = shop
    client.get("/dashboard?lang=he")
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"])
    _run("UPDATE concierge_requests SET lang='he'")
    admin = _admin(app_module)
    a, b = [r["id"] for r in _reqs()]
    _status(admin, a, "paid")
    _ordered(admin, a, eta_date=ETA, **{"with": [b]})
    mail = _to(COUPLE)[-1]
    assert mail["subject"] == "המתנות מאת Aunt Rivka בדרך אליכם"
    assert f"הזמנו אותן מהחנות KSP. הן אמורות להגיע עד {format_date(ETA, 'he')}." in mail["body"]
    _post(admin, f"/admin/concierge/{a}/send/ordered", f"/admin/concierge/{a}")
    mail = _to(GUEST)[-1]
    assert mail["subject"] == "הזמנו את Kettle ועוד מתנה אחת" and f"הזמנו מהחנות KSP (מספר הזמנה בחנות: K1), והמשלוח צפוי להגיע עד {format_date(ETA, 'he')}:\n• Kettle\n• Platta" in mail["body"]


def test_a_gift_from_friends_is_on_its_way_from_all_of_them(shop, app_module):  # noqa: F811
    _guest, slug, ids = shop
    org = app_module.app.test_client()
    mine, friends = _links(org, _start(org, f"/together/new?gift=t-kettle&reg={slug}&ri={ids['Kettle']}", mine="5"))
    _in(app_module, friends, "Sara", "5")
    _order(org, mine)
    admin, req = _admin(app_module), _reqs()[0]["id"]
    _status(admin, req, "paid")
    _ordered(admin, req)
    assert _to(COUPLE)[-1]["subject"] == "Dovid and Sara's gift is on its way: Kettle"


def test_the_couples_own_order(paid):
    """Things they ordered for themselves aren't "gifts you sent"."""
    admin, (kettle, platta, _towels) = paid
    _run("INSERT INTO home_records (registry_id, name) SELECT id, 'Kettle' FROM registries")
    _run("UPDATE concierge_requests SET record_id=1, status='delivered', store_order_ref='K1' WHERE id IN (?, ?)", kettle, platta)
    page = _page(admin, kettle).split('id="update-delivered"')[1]
    assert "Your order has been delivered:\n• Kettle\n• Platta" in page and "you sent" not in page.split("</textarea>")[0]
