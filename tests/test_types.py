# -*- coding: utf-8 -*-
"""The shop by type (ob_types.py, 2026-12-25): /gifts/<category> as shelves, /gifts/<category>/<type> with all of it."""
import re

import pytest

import i18n
import ob_types
from conftest import create_registry, get_csrf, signup
from test_p2 import _db


def _rows(cat):
    return _db().execute("SELECT * FROM catalog_items WHERE active=1 AND category=? ORDER BY price_nis, sort, id", (cat,)).fetchall()


@pytest.mark.parametrize("cat", list(i18n.CATEGORIES))
def test_nearly_everything_has_a_type_and_nothing_is_lost(client, cat):
    client.get("/")
    rows = _rows(cat)
    found = ob_types.by_type(rows, cat)
    assert sum(len(its) for _s, its in found) == len(rows)
    assert len(dict(found).get(ob_types.MORE, [])) <= 4, [r["seed_key"] for r in dict(found)[ob_types.MORE]]
    assert [s for s, _i in found if s != ob_types.MORE] == [t[0] for t in ob_types.TYPES[cat]]   # no empty type either
    for slug, en, he, _w in ob_types.TYPES[cat]:
        assert re.fullmatch("[a-z-]+", slug) and en and re.search("[א-ת]", he)


def test_a_category_shows_a_shelf_of_each_type(client, app_module):
    html = client.get("/gifts/kitchen").get_data(as_text=True)
    found = ob_types.by_type(_rows("kitchen"), "kitchen")
    assert html.count('class="gift-card') == sum(min(app_module.SHELF, len(its)) for _s, its in found)
    for slug, its in found:
        assert f'href="/gifts/kitchen/{slug}"' in html and f"See all {len(its)}" in html
    # from the cheapest to the dearest of its type
    shelf = html.split('id="type-pots-and-pans"')[1].split("</section>")[0]
    prices = [int(p.replace(",", "")) for p in re.findall(r"<strong[^>]*>₪([\d,]+)", shelf)]
    assert len(prices) == 4 and prices == sorted(prices)


def test_a_type_page_has_all_of_it_cheapest_first(client):
    its = dict(ob_types.by_type(_rows("judaica"), "judaica"))["seforim"]
    for lang, name in (("en", "Seforim"), ("he", "ספרי קודש")):
        html = client.get(f"/gifts/judaica/seforim?lang={lang}").get_data(as_text=True)
        assert re.search(r"<h1[^>]*>%s</h1>" % name, html) and "noindex" not in html
        assert re.findall(r'id="c-(\d+)"', html) == [str(r["id"]) for r in its]
        assert 'aria-current="page">%s</a>' % name in html and "/compare/mishnayos" in html
    for bad in ("/gifts/judaica/more", "/gifts/judaica/baking", "/gifts/nope/baking"):
        assert client.get(bad).status_code == 404
    sm = client.get("/sitemap.xml").get_data(as_text=True)
    assert "/gifts/judaica/seforim</loc>" in sm and "/gifts/appliances/more" not in sm


def test_the_product_page_leads_back_to_its_type(client):
    html = client.get("/catalog/baking-pans-cookie-sheets").get_data(as_text=True)
    assert '<a href="/gifts/kitchen/baking">Baking</a>' in html


def test_adding_from_a_type_page_returns_to_it(client):
    signup(client)
    create_registry(client)
    html = client.get("/gifts/kitchen/baking").get_data(as_text=True)
    m = re.search(r'action="(/registry/items/add\?[^"]*)".*?name="catalog_id" value="(\d+)"', html, re.S)
    data = dict(csrf_token=get_csrf(html), catalog_id=m.group(2))
    r = client.post(m.group(1).replace("&amp;", "&"), data=data)
    assert r.headers["Location"].endswith(f"/gifts/kitchen/baking#c-{m.group(2)}")
    r = client.post(m.group(1).replace("&amp;", "&").replace("type_slug=baking", "type_slug=//evil.example"), data=data)
    assert "/gifts/kitchen#" in r.headers["Location"]
