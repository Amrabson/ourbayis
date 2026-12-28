# -*- coding: utf-8 -*-
""""It arrived" for all the gifts of one delivery (2026-12-28): one press and one email to the guest, where a set of five was five of each."""
import re
from html import unescape

from conftest import add_item, get_csrf
from test_basket_order import _admin, _claims, _post as _basket, _reqs, _send, shop  # noqa: F401  (a fixture)
from test_order_couple import _post, _row, _status, _to
from test_together import _run

GUEST = "aunt@example.com"


def _dash(client, lang="en"):
    return unescape(client.get("/dashboard?lang=" + lang).get_data(as_text=True))


def _all(page, claim):
    """What the "all of them" form beside a gift would send: the ids of the others."""
    forms = [f for f in _row(page, claim).split("<form")[1:] if f'action="/claim/{claim}/confirm"' in f and 'name="with"' in f]
    return [int(i) for f in forms for i in re.findall(r'name="with" value="(\d+)"', f)]


def test_what_a_guest_bought_in_one_store(shop, client):  # noqa: F811
    guest, slug, ids = shop
    _basket(guest, slug, [ids[n] for n in ("Kettle", "Platta", "Towels")], ["buy"] * 3)
    page = _dash(client)                                                       # (they haven't said yet that it's on its way)
    first, other = sorted((c["id"] for c in _claims()[:2]), key=lambda i: page.index(f'id="claim-{i}"'))
    names = {c["id"]: n for c, n in zip(_claims(), ("Kettle", "Platta"))}
    assert _all(page, first) == [other] and _all(page, other) == [] and _all(page, 3) == []     # the towels are from IKEA
    row = _row(page, first)
    assert f"With it, from KSP: <bdi>{names[other]}</bdi>" in row and ">Both arrived</button>" in row and ">It arrived</button>" in row
    before = len(_to(GUEST))
    said = _post(client, f"/claim/{first}/confirm", **{"with": [other]})
    assert "2 gifts marked as received. We emailed Aunt Rivka that they arrived." in unescape(said)
    assert [c["status"] for c in _claims()] == ["received", "received", "reserved"] and all(c["confirmed_at"] for c in _claims()[:2])
    mail, = _to(GUEST)[before:]
    assert mail["subject"].startswith("Your gifts arrived — ")
    assert "confirmed that your gifts arrived:\n• %s\n• %s\n\nThank you" % (names[first], names[other]) in mail["body"]


def test_one_gift_is_as_before(shop, client):  # noqa: F811
    guest, slug, ids = shop
    _basket(guest, slug, [ids["Kettle"], ids["Platta"]], ["buy"] * 2)
    before = len(_to(GUEST))
    assert "Marked as received — we emailed Aunt Rivka that it arrived." in unescape(_post(client, "/claim/1/confirm"))
    assert "confirmed that your gift (Kettle) arrived." in _to(GUEST)[before]["body"] and len(_to(GUEST)) == before + 1
    assert _all(_dash(client), 2) == []                                        # nothing left to come with it
    # the page was still open on the other phone: the kettle isn't told about again, the platta is
    _post(client, "/claim/1/confirm", **{"with": [2]})
    assert "your gift (Platta) arrived" in _to(GUEST)[before + 1]["body"] and len(_to(GUEST)) == before + 2
    _post(client, "/claim/1/confirm", **{"with": [2]})
    assert len(_to(GUEST)) == before + 2


def test_only_what_came_with_it(shop, client):  # noqa: F811
    """The ids in the form can't mark anything else: another store, money, another guest's gift, another couple's."""
    guest, slug, ids = shop
    _basket(guest, slug, [ids[n] for n in ("Kettle", "Platta", "Towels")], ["buy", "cash", "buy"])
    add_item(client, "Toaster", "120", "https://ksp.co.il/web/item/9")
    _run("UPDATE registry_items SET store='KSP' WHERE name='Toaster'")
    ids["Toaster"] = _run("SELECT id FROM registry_items WHERE name='Toaster'")[0]["id"]
    page = guest.get(f"/r/{slug}?lang=en").get_data(as_text=True)
    guest.post(f"/r/{slug}/claim/{ids['Toaster']}", data=dict(csrf_token=get_csrf(page), give="buy", guest_name="Zvi", guest_email=GUEST))
    assert len(_claims()) == 4
    page = _dash(client)
    assert not any(_all(page, c["id"]) for c in _claims())
    _post(client, "/claim/1/confirm", **{"with": ["2", "3", "4", "99", "²", ""]})
    assert [c["status"] == "received" for c in _claims()] == [True, False, False, False]


def test_what_we_ordered_goes_by_the_stores_order(shop, client, app_module):  # noqa: F811
    guest, slug, ids = shop
    _send(guest, slug, [ids[n] for n in ("Kettle", "Platta", "Towels")], ["order"] * 3)
    admin = _admin(app_module)
    kettle, platta, towels = [r["id"] for r in _reqs()]
    assert not any(_all(_dash(client), c["id"]) for c in _claims())             # nothing is ordered yet
    _status(admin, kettle, "paid")

    def ordered(req, ref, **data):
        _post(admin, f"/admin/concierge/{req}/ordered", f"/admin/concierge/{req}", store_order_ref=ref, **data)
    ordered(kettle, "K1")
    ordered(platta, "K2")
    assert not any(_all(_dash(client), c["id"]) for c in _claims())             # two orders at KSP are two deliveries
    ordered(platta, "K1")
    page = _dash(client)
    pair = {c["id"]: _all(page, c["id"]) for c in _claims()}
    assert sorted(map(len, pair.values())) == [0, 0, 1]
    first = next(i for i in pair if pair[i])
    before = len(_to(GUEST))
    _post(client, f"/claim/{first}/confirm", **{"with": pair[first]})
    assert [(r["status"], r["street"]) for r in _reqs()][:2] == [("delivered", "")] * 2 and _reqs()[2]["status"] == "paid"
    assert len(_to(GUEST)) == before + 1                                        # and none of ours on top


def test_in_hebrew(shop, client):  # noqa: F811
    guest, slug, ids = shop
    _run("UPDATE registry_items SET store='KSP' WHERE name='Towels'")
    _open_he = guest.get(f"/r/{slug}?lang=he")
    assert _open_he.status_code == 200
    page = guest.get(f"/r/{slug}/basket?items={','.join(str(ids[n]) for n in ('Kettle', 'Platta', 'Towels'))}&lang=he").get_data(as_text=True)
    _basket(guest, slug, [ids[n] for n in ("Kettle", "Platta", "Towels")], ["buy"] * 3, page=page)
    dash = _dash(client, "he")
    first = next(c["id"] for c in _claims() if _all(dash, c["id"]))
    assert "יחד איתה, מהחנות KSP: <bdi>" in _row(dash, first) and ">כל ה-3 הגיעו</button>" in _row(dash, first)
    said = unescape(_post(client, f"/claim/{first}/confirm", **{"with": _all(dash, first)}))
    assert "3 מתנות סומנו כהתקבלו. שלחנו ל-Aunt Rivka אימייל שהן הגיעו." in said
    mail = _to(GUEST)[-1]
    assert mail["subject"].startswith("המתנות שלכם הגיעו — ") and "אישרו שהמתנות שלכם הגיעו:\n• " in mail["body"] and mail["body"].count("• ") == 3
