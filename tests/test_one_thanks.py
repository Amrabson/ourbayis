# -*- coding: utf-8 -*-
"""One thank-you note for gifts that came together: a basket, a set, an order of several (2026-12-28)."""
from html import unescape

import pytest

from conftest import get_csrf
from test_basket_order import _claims, _mails, _post, _send, shop  # noqa: F401  (a fixture)
from test_p2 import _db
from test_together import _run


def _page(client, lang="en"):
    return unescape(client.get(f"/dashboard/thanks?lang={lang}").get_data(as_text=True))


def _thank(client, claim, url="/claim/%s/thanked", **data):
    return client.post(url % claim, data=dict(data, csrf_token=get_csrf(client.get("/dashboard/thanks").get_data(as_text=True)), back="thanks"))


def _basket(shop, names=("Kettle", "Platta", "Towels"), ways=("buy", "buy", "cash"), **kw):  # noqa: F811
    guest, slug, ids = shop
    r = _post(guest, slug, [ids[n] for n in names], ways, **kw)
    _run("UPDATE claims SET status='received'")
    return r.headers["Location"].split("?")[0]


def test_a_basket_gets_one_note(shop, client, app_module, monkeypatch):  # noqa: F811
    monkeypatch.setattr(app_module.ob_mail, "configured", lambda: True)
    guest = shop[0]
    link = _basket(shop)
    page = _page(client)
    assert page.count('<article class="thanks-item">') == 1 and "1 to thank · 0 thanked" in page
    assert "Thank you so much for the kettle, the platta and your generous gift — " in page and "One note for the 3 gifts they gave together." in page
    assert page.count("“Mazel tov!”") == 1
    assert all(f'name="with" value="{i}"' in page for i in (2, 3)) and 'name="with" value="1"' not in page
    assert '<span class="nav-n">1</span>' in page or ">1<" in page                 # the menu counts notes too
    before = len(_mails())
    _thank(client, 1, send="1", note="Thank you for everything!", **{"with": ["2", "3"]})
    assert [(c["thanked"], c["thanks_note"]) for c in _claims()] == [(1, "Thank you for everything!")] * 3
    sent = _mails()[before:]
    assert len(sent) == 1 and "Kettle and 2 more" in sent[0]["body"] and "/b/" in sent[0]["body"]
    theirs = unescape(guest.get(link + "?lang=en").get_data(as_text=True))
    assert theirs.count("Thank you for everything!") == 1 and theirs.count("A thank-you from") == 1
    # one line under "Already thanked"; the note is changed and taken back for all of them
    page = _page(client)
    assert page.count('<li id="thanks-') == 1 and "0 to thank · 1 thanked" in page
    _thank(client, 1, "/claim/%s/note", note="Thank you, Rivka!")
    assert {c["thanks_note"] for c in _claims()} == {"Thank you, Rivka!"}
    _thank(client, 1, do="undo")
    assert [(c["thanked"], c["thanks_note"]) for c in _claims()] == [(0, "Thank you, Rivka!")] * 3
    page = _page(client)
    assert page.count('<article class="thanks-item">') == 1 and ">Thank you, Rivka!</textarea>" in page
    assert "Thank you, Rivka!" not in guest.get(link).get_data(as_text=True) and len(_mails()) == before + 1


def test_in_hebrew_and_when_there_are_many(shop, client, app_module):  # noqa: F811
    _basket(shop, ("Kettle", "Platta"), ("buy", "buy"))
    page = _page(client, "he")
    assert "תודה רבה על Kettle, Platta — " in page and "מכתב אחד לשתי המתנות שנתנו ביחד." in page
    with app_module.app.test_request_context("/"):
        reg = _db().execute("SELECT * FROM registries").fetchone()
        many = [dict(kind="item", item_name="Gift %d" % n, item_name_he="", guest_name="Dov") for n in range(6)]
        assert "for all the gifts — " in app_module._thanks_note(reg, dict(many[0], all=many), "en")["body"]
        assert "על כל המתנות — " in app_module._thanks_note(reg, dict(many[0], all=many), "he")["body"]


def test_only_what_has_come_is_in_the_note(shop, client):  # noqa: F811
    _basket(shop)
    _run("UPDATE claims SET status='reserved' WHERE id=3")
    assert "for the kettle and the platta — " in _page(client)
    _thank(client, 1, **{"with": ["2", "3"]})                          # (3 isn't there to be thanked for yet)
    assert [c["thanked"] for c in _claims()] == [1, 1, 0]
    _run("UPDATE claims SET status='received' WHERE id=3")
    page = _page(client)
    assert "1 to thank · 1 thanked" in page and "for your generous gift — " in page


def test_an_order_of_several_gets_one_note(shop, client, app_module):  # noqa: F811
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"])
    _run("UPDATE claims SET status='received'")
    assert "for the kettle and the platta — " in _page(client)
    card = unescape(client.get("/dashboard/thanks/2/card").get_data(as_text=True))
    assert "for the kettle and the platta — " in card                 # the card too, whichever of them it's opened from


def test_other_gifts_stay_apart(shop, client):  # noqa: F811
    """The same guest on two days, and somebody else: a note each. Nobody's gift goes along with another's."""
    for name in ("Kettle", "Platta"):
        _basket(shop, (name,), ("buy",))
    page = _page(client)
    assert page.count('<article class="thanks-item">') == 2 and "2 to thank" in page and 'name="with"' not in page
    _thank(client, 1, send="1", note="For you alone", **{"with": ["2", "junk", "9" * 30]})
    assert [(c["thanked"], c["thanks_note"]) for c in _claims()] == [(1, "For you alone"), (0, "")]


@pytest.mark.parametrize("outside", [False, True])
def test_marking_twice_doesnt_take_it_back(shop, client, outside, app_module, monkeypatch):  # noqa: F811
    """The kallah marks it on her phone, the chassan on a page he opened before that."""
    monkeypatch.setattr(app_module.ob_mail, "configured", lambda: True)
    if outside:
        client.post("/dashboard/thanks/outside", data=dict(csrf_token=get_csrf(client.get("/dashboard/thanks").get_data(as_text=True)), giver_name="Cohen", gift="a bowl"))
        url, get, note = "/dashboard/thanks/outside/%s/thanked", lambda: _db().execute("SELECT thanked FROM outside_gifts").fetchone()[0], {}
    else:
        _basket(shop, ("Kettle",), ("buy",))
        url, get, note = "/claim/%s/thanked", lambda: _claims()[0]["thanked"], dict(send="1", note="Thank you!")
    before = len(_mails())
    for _ in range(2):
        _thank(client, 1, url, **note)
        assert get() == 1
    assert len(_mails()) == before + (0 if outside else 1)
    if not outside:
        _thank(client, 1, url, send="1", note="Other words")
        assert _claims()[0]["thanks_note"] == "Thank you!" and "Aunt Rivka is already marked as thanked, so this note wasn't sent." in _page(client)
    for _ in range(2):
        _thank(client, 1, url, do="undo")
        assert get() == 0


@pytest.mark.parametrize("bought", [("Towels",), ("Towels", "Lamp")])
def test_what_they_buy_and_what_we_order_get_one_note(shop, client, app_module, monkeypatch, bought):  # noqa: F811
    """One basket: some gifts the guest buys, the others we order. That was two notes, and two emails."""
    monkeypatch.setattr(app_module.ob_mail, "configured", lambda: True)
    guest, slug, ids = shop
    _send(guest, slug, [ids[n] for n in bought + ("Kettle", "Platta")], ["buy" if n != "Lamp" else "cash" for n in bought] + ["order"] * 2)
    _run("UPDATE claims SET status='received'")
    page, n = _page(client), len(bought) + 2
    assert page.count('<article class="thanks-item">') == 1 and f"One note for the {n} gifts they gave together." in page
    assert "for the towels, the kettle" in page and "1 to thank · 0 thanked" in page
    before = len(_mails())
    _thank(client, 1, send="1", note="Thank you for it all!", **{"with": [str(c["id"]) for c in _claims()[1:]]})
    assert {(c["thanked"], c["thanks_note"]) for c in _claims()} == {(1, "Thank you for it all!")}
    assert len(_mails()) == before + 1
    with app_module.app.test_request_context("/"):
        order = "/o/" + app_module.concierge_track_token(1)
    link = unescape(_mails()[-1]["body"]).split("http://localhost")[1].split()[0]
    assert link[:3] == ("/b/" if len(bought) > 1 else "/g/")                       # the note is on both of their pages
    assert all("Thank you for it all!" in unescape(guest.get(x).get_data(as_text=True)) for x in (link, order))
