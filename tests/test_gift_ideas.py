# -*- coding: utf-8 -*-
"""Gift ideas (2026-11-07): public, indexable pages built from the catalog."""
import os
import re
import sqlite3
from html import unescape


def _db():
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


def test_index_lists_the_four_budgets(client):
    page = client.get("/gift-ideas?lang=en").get_data(as_text=True)
    assert "<h1" in page and ">Gift ideas</h1>" in page and 'id="collections"' in page and 'href="/sets"' in page
    for slug in ("under-200", "200-500", "500-1500", "1500-plus"):
        assert f'href="/gift-ideas/{slug}"' in page
    assert "noindex" not in page
    he = client.get("/gift-ideas?lang=he").get_data(as_text=True)
    assert ">רעיונות למתנות</h1>" in he


def test_band_page_shows_only_that_price_range_grouped_by_category(client):
    db = _db()
    inside = db.execute("SELECT name FROM catalog_items WHERE active=1 AND price_nis >= 200 AND price_nis < 500"
                        " AND category='dining' ORDER BY price_nis LIMIT 1").fetchone()["name"]   # (8 at most: shown whole)
    outside = db.execute("SELECT name FROM catalog_items WHERE active=1 AND price_nis >= 1500"
                         " ORDER BY price_nis DESC LIMIT 1").fetchone()["name"]
    page = client.get("/gift-ideas/200-500?lang=en").get_data(as_text=True)
    assert "Gift ideas from ₪200 to ₪500" in page
    assert inside.replace("&", "&amp;") in page
    assert outside.replace("&", "&amp;") not in page
    assert 'aria-current="page"' in page
    assert client.get("/gift-ideas/cheap").status_code == 404


def _shelves(page):
    """{category: (names, prices, link to the rest)} of a budget's page."""
    out = {}
    for part in page.split('<section class="ideas-group')[1:]:
        part = part.split("</section>")[0]
        rest = re.search(r'class="link-arrow" href="([^"]+)"[^>]*>See all (\d+)', part)
        out[re.search(r'id="ideas-(\w+)"', part).group(1)] = (
            re.findall(r'class="gift-name-link" href="([^"]+)"', part),
            [int(p.replace(",", "")) for p in re.findall(r"<strong[^>]*>₪([\d,]+)", part)], rest and (unescape(rest.group(1)), int(rest.group(2))))
    return out


def test_a_budget_is_a_shelf_of_each_category_and_not_all_of_it(client, app_module):
    """Under ₪200 was 353 cards on one page, 74 screens on a phone, and began with the cheapest of them."""
    page = client.get("/gift-ideas/under-200?lang=en").get_data(as_text=True)
    db, shelves = _db(), _shelves(page)
    counts = dict(db.execute("SELECT category, COUNT(*) FROM catalog_items WHERE active=1 AND price_nis < 200 GROUP BY category").fetchall())
    assert set(shelves) == set(counts) and all(f'href="#ideas-{cat}"' in page for cat in counts)
    for cat, (names, prices, rest) in shelves.items():
        assert len(set(names)) == app_module.BAND_SHELF == len(prices) and prices == sorted(prices) and max(prices) > 100, cat
        assert rest == (f"/catalog?cat={cat}&price=under200", counts[cat])
    full = client.get(shelves["kitchen"][2][0] + "&lang=en").get_data(as_text=True)
    assert str(counts["kitchen"]) in full and full.count("gift-card-shop") == app_module.CATALOG_PAGE_SIZE


def test_a_shelf_has_some_of_each_type_and_what_can_be_bought(client, app_module):
    db, m = _db(), app_module
    rows = [r for r in db.execute("SELECT * FROM catalog_items WHERE active=1 AND price_nis < 200 AND category='kitchen' ORDER BY price_nis")]
    shelf = m._band_shelf(rows, "kitchen")
    assert {m.ob_types.type_of(r) for r in shelf} == {t[0] for t in m.ob_types.TYPES["kitchen"]}
    assert all(r["image"] and r["availability"] != "unavailable" for r in shelf)
    assert m._band_shelf(rows[:8], "kitchen") == rows[:8]
    gone = [dict(r, availability="unavailable") for r in rows[:30]]                # nothing in stock: still a full shelf
    assert len({r["id"] for r in m._band_shelf(gone, "kitchen")}) == 8
    one_kind = [r for r in rows if m.ob_types.type_of(r) == "tools"]
    assert len({r["id"] for r in m._band_shelf(one_kind, "kitchen")}) == 8


def test_a_budget_in_hebrew(client):
    page = client.get("/gift-ideas/under-200?lang=he").get_data(as_text=True)
    assert "לכל ה-" in page and "See all" not in page and 'aria-label="מטבח, ' in page


def test_gift_ideas_are_in_the_sitemap_and_footer(client):
    sm = client.get("/sitemap.xml").get_data(as_text=True)
    assert "/gift-ideas</loc>" in sm and "/gift-ideas/1500-plus</loc>" in sm
    assert 'href="/gift-ideas"' in client.get("/about").get_data(as_text=True)
