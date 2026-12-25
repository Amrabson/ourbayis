# -*- coding: utf-8 -*-
"""Gift sets we order together (ob_sets.py, /sets, 2026-12-25)."""
import re

import pytest

import i18n
import ob_delivery
import ob_sets
from conftest import get_csrf, get_form_key
from test_basket_order import _admin, _mails, _reqs, shop  # noqa: F401  (shop is a fixture)
from test_p2 import _db

WHO = dict(guest_name="Aunt Rivka", guest_email="aunt@example.com", currency="USD", consent="1", note="Mazel tov!")
WHERE = dict(recipient_name="The Levis", street="12 Yafo", city="Jerusalem")


def _cat(key):
    return _db().execute("SELECT * FROM catalog_items WHERE seed_key=?", (key,)).fetchone()


def _order(guest, slug, query="", drop=(), **extra):
    page = guest.get(f"/sets/{slug}/order?{query}&lang=en").get_data(as_text=True)
    items = [i for i in re.findall(r'name="item" value="(\d+)"', page) if int(i) not in drop]
    data = dict(WHO, csrf_token=get_csrf(page), form_key=get_form_key(page), step="order", item=items)
    if "to=" in query:
        data["to"] = query.split("to=")[1]
    data.update(extra)
    return guest.post(f"/sets/{slug}/order", data=data)


def test_every_set_is_from_one_store_we_know_the_delivery_of(client):
    client.get("/")
    for s in ob_sets.SETS:
        rows = [_cat(k) for k in s["keys"]]
        assert all(rows) and len({r["store"] for r in rows}) == 1, s["slug"]
        figures = ob_delivery.quotes_together([(r["store"], r["price_nis"], r, 1) for r in rows])
        assert sum(n for n, _x in figures) <= 40 and all(x for _n, x in figures), s["slug"]
        assert re.search("[א-ת]", s["name_he"]) and re.search("[א-ת]", s["line_he"])


def test_the_pages(client, app_module, monkeypatch):
    for lang in ("en", "he"):
        html = client.get(f"/sets?lang={lang}").get_data(as_text=True)
        assert html.count('class="set-tile"') == len(ob_sets.SETS) and "noindex" not in html
    html = client.get("/sets/shabbos-table?lang=en").get_data(as_text=True)
    total = sum(_cat(k)["price_nis"] for k in ob_sets.BY_SLUG["shabbos-table"]["keys"])
    assert f"₪{total:,}" in html and html.count(" checked>") == 5
    assert 'href="/sets/shabbos-table"' in client.get("/send").get_data(as_text=True)
    assert 'href="/sets/new-baby"' in client.get("/send/for/bris").get_data(as_text=True)
    assert "/sets/baking</loc>" in client.get("/sitemap.xml").get_data(as_text=True)
    assert client.get("/sets/nope").status_code == 404
    monkeypatch.setattr(app_module, "CONCIERGE_ON", False)
    for path in ("/sets", "/sets/baking", "/sets/baking/order"):
        assert client.get(path).status_code == 404
    assert "/sets" not in client.get("/send").get_data(as_text=True)


def test_a_set_loses_what_cannot_be_ordered_and_then_goes(client):
    client.get("/")
    keys = ob_sets.BY_SLUG["new-home"]["keys"]
    db = _db()
    db.execute("UPDATE catalog_items SET availability='unavailable' WHERE seed_key=?", (keys[0],))
    db.commit()
    html = client.get("/sets/new-home").get_data(as_text=True)
    assert html.count('data-price="') == 3 and "Mezuzah" not in html.split("<main")[1].split("set-tiles")[0]
    db.execute("UPDATE catalog_items SET active=0 WHERE seed_key=?", (keys[1],))
    db.commit()
    assert client.get("/sets/new-home").status_code == 404 and "/sets/new-home" not in client.get("/sets").get_data(as_text=True)


def test_one_fee_for_the_whole_set(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", "owner@example.com")
    r = _order(client, "baking", **WHERE)
    assert r.status_code == 302 and "/concierge/thanks" in r.headers["Location"]
    reqs = _reqs()
    price = sum(q["item_price_nis"] for q in reqs)
    assert len(reqs) == 5 and sum(q["fee_nis"] for q in reqs) == app_module.concierge_fee(price) == 35
    assert sum(q["delivery_nis"] for q in reqs) == 35 and {q["together"] for q in reqs} == {reqs[0]["id"]}
    assert [q["note"] for q in reqs] == ["Mazel tov!", "", "", "", ""] and {q["street"] for q in reqs} == {"12 Yafo"}
    assert sorted(m["to_addr"] for m in _mails()) == ["aunt@example.com", "owner@example.com"]
    thanks = client.get("/concierge/thanks").get_data(as_text=True)
    assert f"₪{price + 70:,}" in thanks


def test_a_new_store_price_moves_only_the_percentage(client, app_module):
    _order(client, "baking", **WHERE)
    q = _reqs()[1]
    with app_module.app.test_request_context():
        assert app_module._concierge_refee(q, q["item_price_nis"] + 100) == q["fee_nis"] + 8
        assert app_module._concierge_refee(dict(q, one_fee=0), 100) == 35


def test_some_can_be_left_out_and_one_form_makes_one_order(client):
    page = client.get("/sets/baking/order").get_data(as_text=True)
    ids = re.findall(r'name="item" value="(\d+)"', page)
    page = client.get(f"/sets/baking/order?pick=1&item={ids[0]}&item={ids[2]}").get_data(as_text=True)
    assert re.findall(r'name="item" value="(\d+)"', page) == [ids[0], ids[2]]
    assert f"/sets/baking?item={ids[0]}&amp;item={ids[2]}" in page   # and back, with the same ticks
    data = dict(WHO, **WHERE, csrf_token=get_csrf(page), form_key=get_form_key(page), step="order", item=[ids[0], ids[2]])
    for _ in range(2):
        assert client.post("/sets/baking/order", data=data).status_code == 302
    assert len(_reqs()) == 2
    r = client.get("/sets/baking/order?pick=1", follow_redirects=True).get_data(as_text=True)
    assert i18n.T_EN["left_order_pick"] in r
    for bad in ("999999", "abc"):
        assert client.get(f"/sets/baking/order?item={bad}").status_code == 302


@pytest.mark.parametrize("miss,said", [(dict(street=""), "form_error"), (dict(guest_email="x"), "conc_err_email"),
                                       (dict(consent=""), "conc_err_consent")])
def test_what_is_missing_is_said_and_nothing_is_sent(client, miss, said):
    r = _order(client, "baking", **dict(WHERE, **miss))
    html = r.get_data(as_text=True)
    assert r.status_code == 400 and 'value="Aunt Rivka"' in html and not _reqs()


def test_a_set_for_a_couple(shop, client):  # noqa: F811
    guest, slug, _ids = shop
    db = _db()
    board = _cat("challah-board-knife")
    db.execute("INSERT INTO registry_items (registry_id, catalog_id, name, category, price_nis) SELECT id, ?, 'Challah board',"
               " 'judaica', 179 FROM registries", (board["id"],))
    db.commit()
    assert f'href="/sets/shabbos-table?to={slug}"' in guest.get(f"/r/{slug}/something-else").get_data(as_text=True)
    page = guest.get(f"/sets/shabbos-table?to={slug}").get_data(as_text=True)
    goods = page.split('class="set-goods"')[1].split("</ul>")[0]
    assert goods.count('type="checkbox"') == 4 and "Challah board" not in goods and "noindex" in page   # on the registry already
    order = guest.get(f"/sets/shabbos-table/order?to={slug}").get_data(as_text=True)
    assert 'name="street"' not in order and "12 Rechov Yafo" not in order
    assert _order(guest, "shabbos-table", "to=" + slug).status_code == 302
    rows = db.execute("SELECT i.archived, c.guest_name, c.status FROM claims c JOIN registry_items i ON i.id=c.item_id").fetchall()
    assert [tuple(r) for r in rows] == [(3, "Aunt Rivka", "reserved")] * 4
    assert all(q["claim_id"] and q["registry_id"] and not q["street"] for q in _reqs())
    mail = next(m for m in _mails() if m["to_addr"] == "a@b.com")
    assert "Aunt Rivka is giving you 4 gifts" in mail["subject"] and "Shabbos candlesticks" in mail["body"]
    # nobody else is offered the same things
    assert "/sets/shabbos-table" not in guest.get(f"/r/{slug}/something-else").get_data(as_text=True)
    assert guest.get(f"/sets/shabbos-table?to={slug}").status_code == 302


def test_a_couple_who_wants_only_the_registry(shop, client, app_module):  # noqa: F811
    _guest, slug, _ids = shop
    assert "to=nobody" not in client.get("/sets/baking?to=nobody").get_data(as_text=True)
    db = _db()
    db.execute("UPDATE registries SET visibility='draft'")
    db.commit()
    page = _guest.get(f"/sets/baking/order?to={slug}").get_data(as_text=True)
    assert 'name="street"' in page and "Sarah" not in page
