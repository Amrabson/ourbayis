# -*- coding: utf-8 -*-
"""A gift sent on a bad line (2026-12-29): the site writes it down, the answer never arrives, and the guest sends the form again. They were
told "Gifted" or "Someone got there first" about their own gift, and an order was made twice. Now the second answer is the gift's own page."""
import re
from contextlib import contextmanager
from pathlib import Path

import pytest
from flask.testing import FlaskClient

import test_family_offline as told
import test_homes as homes
import test_order_instead as held
import test_own_order as own
import test_sets as sets
import test_together as together
from conftest import get_csrf, get_form_key
from test_back_and_another import HOME, ORDER
from test_basket_order import _claims, _mails, _reqs, _send, shop  # noqa: F401  (shop is a fixture)
from test_p2 import _db


@contextmanager
def bad_line():
    """Every form goes out twice, and the browser never sees the first answer, nor its cookies."""
    post = FlaskClient.post

    def twice(self, *a, **kw):
        before = dict(self._cookies)
        post(self, *a, **dict(kw, data=dict(kw["data"])))
        self._cookies = before
        return post(self, *a, **kw)
    FlaskClient.post = twice
    try:
        yield
    finally:
        FlaskClient.post = post


def _count(table):
    return _db().execute("SELECT COUNT(*) FROM " + table).fetchone()[0]


def _page(c, r):
    assert r.status_code == 302, r.status_code
    html = c.get(r.headers["Location"], follow_redirects=True).get_data(as_text=True)
    assert "flash err" not in html and "flash-err" not in html
    return html


@pytest.mark.parametrize("what, path, fields", [("Kettle", "claim/{Kettle}", dict(give="buy")), ("Towels", "claim/{Towels}", dict(give="buy", qty="2")),
                                                ("", "cash", dict(amount="180", currency="ILS"))])
def test_a_gift(shop, app_module, what, path, fields):  # noqa: F811
    guest, slug, ids = shop
    page = guest.get(f"/r/{slug}").get_data(as_text=True)
    with bad_line():
        r = guest.post(f"/r/{slug}/{path.format(**ids)}", data=dict(fields, csrf_token=get_csrf(page), form_key=get_form_key(page),
                                                                      guest_name="Rivka", guest_email="r@example.com"))
    html = _page(guest, r)
    assert "/g/" in r.headers["Location"] and "done=" not in r.headers["Location"] and what in html and len(_claims()) == 1
    assert [m["to_addr"] for m in _mails()] == ["a@b.com", "r@example.com"]        # the couple and the guest hear of it once
    # their link does what the first one does: the gift can be cancelled there, and given again from the same page
    if what == "Kettle":
        path = r.headers["Location"]
        guest.post(path + "/cancel", data=dict(csrf_token=get_csrf(html)))
        assert [c["status"] for c in _claims()] == ["cancelled"]
        again = guest.post(f"/r/{slug}/claim/{ids['Kettle']}", data=dict(csrf_token=get_csrf(page), form_key=get_form_key(page), give="buy",
                                                                        guest_name="Rivka", guest_email="r@example.com"))
        assert again.headers["Location"] != path and [c["status"] for c in _claims()] == ["cancelled", "reserved"]


@pytest.mark.parametrize("names, ways, lands, claims, orders", [
    (("Kettle",), ("buy",), "/g/", 1, 0), (("Kettle", "Platta"), ("buy", "cash"), "/b/", 2, 0),
    (("Kettle", "Platta"), ("order", "order"), "/concierge/thanks", 2, 2), (("Kettle", "Lamp"), ("order", "buy"), "/concierge/thanks", 2, 1),
    (("Kettle", "Platta", "Lamp"), ("order", "buy", "buy"), "/concierge/thanks", 3, 1)])
def test_a_basket(shop, names, ways, lands, claims, orders):  # noqa: F811
    guest, slug, ids = shop
    with bad_line():
        r = _send(guest, slug, [ids[n] for n in names], list(ways))
    html = _page(guest, r)
    assert lands in r.headers["Location"] and "done=1" in r.headers["Location"] and (len(_claims()), len(_reqs())) == (claims, orders)
    if 0 < orders < claims:   # and the way to the gifts they give themselves
        to = re.search(r'href="(/[gb]/[\w.-]+)"', html).group(1)
        assert "Lamp" in guest.get(to).get_data(as_text=True)


@pytest.mark.parametrize("path, more", [("/concierge/t-kettle", HOME), ("/concierge/t-kettle?reg={slug}&ri={ri}", {}),
                                        ("/concierge/link", dict(HOME, link_url="https://www.example.co.il/p/1", link_name="Lamp", link_price="90"))])
def test_an_order_and_after_it_was_cancelled(shop, path, more):  # noqa: F811
    guest, slug, ids = shop
    page = guest.get(path.format(slug=slug, ri=ids["Kettle"])).get_data(as_text=True)
    data = dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', page), **ORDER, **more)
    with bad_line():
        r = guest.post(path.split("?")[0], data=data)
    html = _page(guest, r)
    assert r.headers["Location"] == "/concierge/thanks" and len(_reqs()) == 1 and "Request received" in html
    # "Request received" was also the answer after they had cancelled it, when nothing was asked for at all
    track = guest.get(re.search(r'/o/[\w.-]+', html).group(0)).get_data(as_text=True)
    guest.post(re.search(r'action="(/o/[^"]+/cancel)"', track).group(1), data=dict(csrf_token=get_csrf(track)))
    guest.post(path.split("?")[0], data=data)
    assert [q["status"] for q in _reqs()] == ["cancelled", "new"]


def test_the_other_orders(shop, client, app_module):  # noqa: F811
    guest, slug, ids = shop
    with bad_line():
        _page(guest, sets._order(guest, "baking", **sets.WHERE))
        n = len(_reqs())
        assert n == len(sets.ob_sets.BY_SLUG["baking"]["keys"])
        c, r, _step = homes._order(app_module)
        assert "Katz" in _page(c, r) and len(_reqs()) == n + 3
        _page(client, own._order(client, [ids["Kettle"], ids["Towels"]]))
        assert len(_reqs()) == n + 5
        assert _page(client, told._tell(client, ids["Lamp"])) and len(_claims()) == 1
        _page(guest, together._start(guest))
        assert _count("pools") == 1


def test_two_at_the_same_moment(shop, app_module, monkeypatch):  # noqa: F811
    """A button pressed twice before the script is there to stop it: both requests ask whether the gift was sent before, and both hear
    no. So it's asked again once nobody else can write."""
    guest, slug, ids = shop
    asked, slow = app_module._sent_before, []

    def too_early(db, form_key):
        if db.in_transaction:
            return asked(db, form_key)
        slow.append(form_key)
        return ""
    monkeypatch.setattr(app_module, "_sent_before", too_early)
    monkeypatch.setattr(app_module, "rate_limited", lambda *a, **kw: False)
    page = guest.get(f"/concierge/t-kettle?reg={slug}&ri={ids['Kettle']}").get_data(as_text=True)
    with bad_line():
        _page(guest, guest.post("/concierge/t-kettle", data=dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', page), **ORDER)))
        assert len(_reqs()) == 1 and len(_claims()) == 1
        link = guest.get("/concierge/link").get_data(as_text=True)
        _page(guest, guest.post("/concierge/link", data=dict(
            re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', link), **ORDER, **HOME,
            link_url="https://www.example.co.il/p/1", link_name="Lamp", link_price="90")))
        assert len(_reqs()) == 2
        _page(guest, sets._order(guest, "baking", **sets.WHERE))
        n = len(_reqs())
        assert n == 2 + len(sets.ob_sets.BY_SLUG["baking"]["keys"])
        c, r, _step = homes._order(app_module)
        assert "Katz" in _page(c, r) and len(_reqs()) == n + 3
        _page(guest, together._start(guest))
        assert _count("pools") == 1 and len(set(slow)) >= 4


def test_a_reserved_gift_we_order_after_all(shop):  # noqa: F811
    guest, slug, ids = shop
    path = held._reserve(guest, slug, [ids["Kettle"]])
    form = guest.get(path + "/order").get_data(as_text=True)
    with bad_line():
        r = held._send(guest, path + "/order", form_key=get_form_key(form))
    assert r.headers["Location"] == "/concierge/thanks" and len(_reqs()) == 1
    _page(guest, r)


def test_back_instead_of_again(shop, app_module):  # noqa: F811
    """With the script: Back to the registry, where the gift is now taken, asks whether it was theirs."""
    guest, slug, ids = shop
    page = guest.get(f"/r/{slug}").get_data(as_text=True)
    key = get_form_key(page)
    assert guest.get("/sent/" + key).get_json() == {"url": ""}
    guest.post(f"/r/{slug}/claim/{ids['Kettle']}", data=dict(csrf_token=get_csrf(page), form_key=key, guest_name="Rivka", give="buy"))
    other = app_module.app.test_client()     # (the same phone, without what the lost answer had)
    r = other.get("/sent/" + key)
    assert r.headers["Cache-Control"] == "no-store" and "Kettle" in other.get(r.get_json()["url"]).get_data(as_text=True)
    assert guest.get("/sent/" + key[:-1]).get_json() == {"url": ""} and guest.get("/sent/a").status_code == 404
    _send(guest, slug, [ids["Platta"], ids["Towels"]], ["buy", "order"], page=page)
    assert "done=1" in other.get("/sent/" + key + "?done=1").get_json()["url"]
    js = (Path(__file__).resolve().parent.parent / "static" / "app.js").read_text(encoding="utf-8")
    assert js.count('"ob_sent"') >= 3 and 'fetch("/sent/" + sent' in js
