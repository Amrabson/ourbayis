# -*- coding: utf-8 -*-
"""Seasonal collections (2026-12-08): /collections, /collections/<slug>, the homepage "Coming up" band."""
import json
import os
import re
import sqlite3
from datetime import date
from pathlib import Path

import pytest

SEED = Path(__file__).resolve().parent.parent / "seed_catalog.json"
BANNED = re.compile(r"shabbat|\bsafe|\bsecur|\bbest\b|\btop\b|#1|\bleading|\bperfect", re.I)


def _slugs(mod):
    return [c["slug"] for c in mod.COLLECTIONS]


def _fix_today(app_module, monkeypatch, d):
    monkeypatch.setattr(app_module.ob_collections, "today", lambda: d)


def _db():
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


def test_every_collection_resolves_to_enough_active_items(app_module):
    oc = app_module.ob_collections
    seed_keys = {i["seed_key"] for i in json.load(open(SEED, encoding="utf-8"))["items"]}
    db = _db()
    rows = oc.active_rows(db)
    for c in oc.COLLECTIONS:
        for k in c["rules"]["keys"]:
            assert k in seed_keys, (c["slug"], k)
        items = oc.resolve(c, rows)
        assert 3 <= len(items) <= oc.MAX_ITEMS, c["slug"]
        assert len({r["id"] for r in items}) == len(items)
        assert all(r["seed_key"] in c["rules"]["keys"] or oc.belongs(r, c) for r in items)


def test_buyable_items_come_before_the_rest_and_keys_keep_their_order(app_module):
    oc = app_module.ob_collections
    db = _db()
    rows = oc.active_rows(db)
    c = oc.BY_SLUG["pesach-kitchen"]
    items = oc.resolve(c, rows)
    flags = [oc._buyable(r) for r in items]
    assert flags == sorted(flags, reverse=True)
    keys = [r["seed_key"] for r in items if r["seed_key"] in c["rules"]["keys"]]
    assert keys == [k for k in c["rules"]["keys"] if k in keys]
    # starter_group collections pick their group up from the catalog
    first = oc.resolve(oc.BY_SLUG["first-week"], rows)
    assert first and all(r["starter_group"] == "first_week" for r in first)


def test_every_collection_has_both_languages_and_no_banned_words(app_module):
    oc = app_module.ob_collections
    assert len(set(_slugs(oc))) == len(oc.COLLECTIONS)
    sprite = Path(app_module.app.root_path, "templates", "base.html").read_text(encoding="utf-8")
    for c in oc.COLLECTIONS:
        assert f'id="{c["icon"]}"' in sprite, c["slug"]
        for f in ("title", "intro", "meta"):
            assert c.get(f) and c.get(f + "_he"), (c["slug"], f)
            for text in (c[f], c[f + "_he"]):
                assert not BANNED.search(text), (c["slug"], f, text)
        assert '"' not in c["intro_he"] and '"' not in c["title_he"]
        assert len(c["meta"]) <= 160 and len(c["meta_he"]) <= 160
        assert "ask your rav" in c["intro"].lower() or c["slug"] in ("first-week", "little-things")


def test_new_ui_strings_exist_in_both_languages_without_banned_words(app_module):
    i18n = app_module.i18n_mod
    keys = [k for k in i18n.T_EN if k.startswith("coll_") or k in ("nav_collections", "collections_title",
                                                                   "collections_sub", "collections_meta")]
    assert len(keys) >= 15
    for k in keys:
        assert k in i18n.T_HE, k
        assert not BANNED.search(i18n.T_EN[k]), k
        assert not BANNED.search(i18n.T_HE[k]), k


@pytest.mark.parametrize("lang", ["en", "he"])
def test_pages_render_in_both_languages(client, app_module, lang):
    r = client.get(f"/gift-ideas?lang={lang}")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "noindex" not in html
    for c in app_module.ob_collections.COLLECTIONS:
        assert f'/collections/{c["slug"]}' in html
        title = c["title_he"] if lang == "he" else c["title"]
        assert title in html
        page = client.get(f"/collections/{c['slug']}?lang={lang}")
        assert page.status_code == 200
        body = page.get_data(as_text=True)
        assert f"<title>{title} — " in body
        assert "| OurBayis" in body
        meta = c["meta_he"] if lang == "he" else c["meta"]
        assert f'<meta name="description" content="{meta}"' in body
        assert 'href="/send"' in body
        assert "BreadcrumbList" in body
        assert body.count('class="gift-card') >= 3


def test_titles_and_meta_are_per_collection(client, app_module):
    titles, metas = set(), set()
    for c in app_module.ob_collections.COLLECTIONS:
        body = client.get(f"/collections/{c['slug']}").get_data(as_text=True)
        titles.add(re.search(r"<title>(.*?)</title>", body).group(1))
        metas.add(re.search(r'<meta name="description" content="(.*?)">', body).group(1))
    assert len(titles) == len(metas) == len(app_module.ob_collections.COLLECTIONS)


def test_unknown_slug_is_404(client):
    assert client.get("/collections/not-a-collection").status_code == 404


def test_page_has_canonical_hreflang_and_breadcrumbs(client):
    html = client.get("/collections/shabbos-table").get_data(as_text=True)
    assert '<link rel="canonical" href="http://localhost/collections/shabbos-table"' in html
    assert 'hreflang="he"' in html
    lds = [json.loads(m) for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]
    crumbs = next(x for x in lds if x["@type"] == "BreadcrumbList")
    assert [e["name"] for e in crumbs["itemListElement"]] == ["Gift ideas", "The Shabbos table"]
    he = client.get("/collections/shabbos-table?lang=he").get_data(as_text=True)
    assert "?lang=he" in he and "<script" in he


def test_grid_cards_link_to_catalog_items(client, app_module):
    oc = app_module.ob_collections
    c = oc.BY_SLUG["shabbos-table"]
    html = client.get(f"/collections/{c['slug']}").get_data(as_text=True)
    items = oc.resolve(c, oc.active_rows(_db()))
    assert html.count('class="gift-card') == len(items)
    for r in items[:6]:
        assert f'href="/catalog/{r["seed_key"]}"' in html
    assert "coll_slug=shabbos-table" in html  # the add buttons come back to the collection


def test_compare_links_only_for_groups_with_two_items_present(client, app_module):
    oc = app_module.ob_collections
    db = _db()
    rows = oc.active_rows(db)
    for c in oc.COLLECTIONS:
        items = oc.resolve(c, rows)
        counts = {}
        for r in items:
            if r["option_group"]:
                counts[r["option_group"]] = counts.get(r["option_group"], 0) + 1
        want = {g for g, n in counts.items() if n >= 2}
        html = client.get(f"/collections/{c['slug']}").get_data(as_text=True)
        got = set(re.findall(r'href="/compare/([a-z0-9-]+)"', html))
        assert got == want, c["slug"]
        assert ("id=\"coll-cmp-h\"" in html) == bool(want)
    sh = client.get("/collections/shabbos-table").get_data(as_text=True)
    assert "/compare/candlesticks" in sh


def test_add_button_returns_to_the_collection(client):
    html = client.get("/collections/chanukah").get_data(as_text=True)
    m = re.search(r'action="(/registry/items/add[^"]*back=coll[^"]*)"', html)
    assert m, "add form with back=coll missing"
    from conftest import get_csrf
    tok = get_csrf(html)
    cid = re.search(r'name="catalog_id" value="(\d+)"', html).group(1)
    r = client.post(m.group(1).replace("&amp;", "&"), data={"csrf_token": tok, "catalog_id": cid})
    assert r.status_code == 302
    assert r.headers["Location"].endswith("/signup")


def test_season_dates_for_the_fixed_calendar(app_module):
    oc = app_module.ob_collections
    assert oc.occurrence(oc.BY_SLUG["pesach-kitchen"], date(2027, 3, 1))["date"] == date(2027, 4, 22)
    assert oc.occurrence(oc.BY_SLUG["pesach-kitchen"], date(2028, 3, 1))["date"] == date(2028, 4, 11)
    assert oc.occurrence(oc.BY_SLUG["sukkos"], date(2026, 9, 1))["date"] == date(2026, 9, 26)
    assert oc.occurrence(oc.BY_SLUG["sukkos"], date(2027, 9, 10))["date"] == date(2027, 10, 16)
    assert oc.occurrence(oc.BY_SLUG["chanukah"], date(2026, 12, 6))["date"] == date(2026, 12, 5)
    assert oc.occurrence(oc.BY_SLUG["chanukah"], date(2027, 12, 1))["date"] == date(2027, 12, 25)
    assert oc.occurrence(oc.BY_SLUG["shabbos-table"], date(2027, 3, 1)) is None


def _in(oc, d):
    return {c["slug"] for c, _ in oc.seasonal(d)}


def test_season_windows(app_module):
    oc = app_module.ob_collections
    assert _in(oc, date(2027, 3, 1)) == {"pesach-kitchen"}
    assert _in(oc, date(2027, 2, 10)) == set()          # one day before 10 weeks
    assert _in(oc, date(2027, 2, 11)) == {"pesach-kitchen"}
    assert _in(oc, date(2027, 4, 30)) == {"pesach-kitchen"}
    assert _in(oc, date(2027, 5, 1)) == set()
    assert _in(oc, date(2027, 6, 1)) == set()
    assert _in(oc, date(2027, 7, 1)) == set()
    assert _in(oc, date(2027, 9, 4)) == {"sukkos"}
    assert _in(oc, date(2027, 10, 24)) == {"sukkos"}
    assert _in(oc, date(2027, 10, 25)) == set()
    # Chanukah 5787 starts Saturday 5 Dec 2026; the window runs 5 weeks before to 7 days after
    assert _in(oc, date(2026, 10, 31)) == {"chanukah"}
    assert _in(oc, date(2026, 10, 30)) == set()
    assert _in(oc, date(2026, 12, 6)) == {"chanukah"}
    assert _in(oc, date(2026, 12, 12)) == {"chanukah"}
    assert _in(oc, date(2026, 12, 13)) == set()
    assert _in(oc, date(2027, 12, 20)) == {"chanukah"}
    # a Hebrew leap year (5784) does not shift Nisan or Tishrei onto the wrong day
    assert oc.occurrence(oc.BY_SLUG["pesach-kitchen"], date(2024, 3, 1))["date"] == date(2024, 4, 23)
    # overlapping windows list the sooner Yom Tov first
    assert [c["slug"] for c, _ in oc.seasonal(date(2026, 10, 31))] == ["chanukah"]


def test_index_lists_in_season_collection_first_with_tag(client, app_module, monkeypatch):
    _fix_today(app_module, monkeypatch, date(2027, 3, 1))
    html = client.get("/gift-ideas").get_data(as_text=True)
    first = re.search(r'href="/collections/([a-z-]+)"', html.split('coll-grid"', 1)[1]).group(1)
    assert first == "pesach-kitchen"
    assert html.count('class="coll-tag"') == 1 and "Coming up" in html
    _fix_today(app_module, monkeypatch, date(2027, 6, 1))
    html = client.get("/gift-ideas").get_data(as_text=True)
    assert 'class="coll-tag"' not in html


def test_homepage_band_only_when_in_season(client, app_module, monkeypatch):
    _fix_today(app_module, monkeypatch, date(2026, 12, 6))
    html = client.get("/").get_data(as_text=True)
    assert 'class="hx-season"' in html
    assert "Chanukah is here" in html  # Chanukah 5787 began on 5 December 2026
    assert 'href="/collections/chanukah"' in html and "See the collection" in html
    assert html.count('class="hx-season-pics"') == 1
    assert 4 >= len(re.findall(r"<li><a href=\"/catalog/", html.split('class="hx-season-pics"', 1)[1].split("</ul>")[0])) >= 1
    assert "5 December 2026" in html and "Kislev 5787" in html
    assert html.index("hx-start") < html.index('class="hx-season"') < html.index("hx-mw-h")
    he = client.get("/?lang=he").get_data(as_text=True)
    assert "חנוכה כבר כאן" in he and "לאוסף" in he and "כסלו" in he
    _fix_today(app_module, monkeypatch, date(2026, 11, 20))
    assert "Coming up: Chanukah" in client.get("/?lang=en").get_data(as_text=True)
    _fix_today(app_module, monkeypatch, date(2027, 6, 1))
    assert 'class="hx-season"' not in client.get("/").get_data(as_text=True)
    assert "Coming up:" not in client.get("/").get_data(as_text=True)


def test_homepage_band_for_pesach(client, app_module, monkeypatch):
    _fix_today(app_module, monkeypatch, date(2027, 3, 1))
    html = client.get("/").get_data(as_text=True)
    assert "Coming up: A Pesach kitchen" in html and "22 April 2027" in html and "Nissan 5787" in html


def test_product_page_names_the_in_season_collection(client, app_module, monkeypatch):
    _fix_today(app_module, monkeypatch, date(2026, 12, 6))
    html = client.get("/catalog/menorah-chanukah").get_data(as_text=True)
    assert "Part of:" in html and 'href="/collections/chanukah"' in html
    other = client.get("/catalog/towel-set").get_data(as_text=True)
    assert "Part of:" not in other
    _fix_today(app_module, monkeypatch, date(2027, 6, 1))
    assert "Part of:" not in client.get("/catalog/menorah-chanukah").get_data(as_text=True)


def test_links_in_and_sitemap(client, app_module):
    r = client.get("/collections?lang=he")   # part of the gift ideas page since 2026-12-26
    assert r.status_code == 301 and r.headers["Location"].endswith("/gift-ideas?lang=he#collections")
    ideas = client.get("/gift-ideas").get_data(as_text=True)
    assert 'id="collections"' in ideas and 'href="/collections/shabbos-table"' in ideas
    assert 'href="/gift-ideas#collections"' in client.get("/guides").get_data(as_text=True)
    assert 'href="/collections/shabbos-table"' in client.get("/gift-ideas/under-200").get_data(as_text=True)
    xml = client.get("/sitemap.xml").get_data(as_text=True)
    assert "/collections</loc>" not in xml
    for s in _slugs(app_module.ob_collections):
        assert f"/collections/{s}</loc>" in xml and f"/collections/{s}?lang=he</loc>" in xml


def test_static_export_knows_the_collection_pages():
    src = (Path(__file__).resolve().parent.parent / "tools" / "export_static.py").read_text(encoding="utf-8")
    assert "collections/" in src


def test_collection_pages_pass_the_markup_audit(client, app_module, monkeypatch):
    from test_a11y import _check
    _fix_today(app_module, monkeypatch, date(2026, 12, 6))
    paths = ["/", "/?lang=he", "/gift-ideas", "/gift-ideas?lang=he", "/catalog/menorah-chanukah"]
    paths += [f"/collections/{s}" for s in _slugs(app_module.ob_collections)]
    paths += [f"/collections/{s}?lang=he" for s in _slugs(app_module.ob_collections)]
    for path in paths:
        _check(path, client.get(path))
