# -*- coding: utf-8 -*-
"""2026-12-24 (v8): one search for the whole site, the card maker, and browsing pages without ornamental numbers."""
import re
from pathlib import Path

from conftest import create_registry, signup

BASE = Path(__file__).resolve().parent.parent


def _suggest(client, q, lang="en"):
    client.get("/?lang=" + lang)
    r = client.get("/search/suggest", query_string={"q": q})
    assert r.status_code == 200
    return r.get_json()


def test_search_finds_gifts_comparisons_and_guides(client):
    html = client.get("/search?q=kettle&lang=en").get_data(as_text=True)
    assert 'id="s-gifts"' in html and 'href="/catalog/' in html
    assert 'href="/compare/kettle"' in html and 'href="/guides/' in html
    assert 'name="robots" content="noindex' in html


def test_search_suggests_while_typing_in_both_languages(client):
    en = _suggest(client, "platta")
    assert [r for r in en["rows"] if r["kind"] == "gift" and r["url"].startswith("/catalog/")]
    assert en["url"] == "/search?q=platta" and len(en["rows"]) <= 11
    he = _suggest(client, "פלטה", "he")
    assert any(re.search("[א-ת]", r["label"]) for r in he["rows"])


def test_search_with_nothing_or_nonsense_is_a_calm_page(client):
    for q in ("", "a", "%", "zzqqxx", "<script>x", "'\"\\", "x" * 500):
        r = client.get("/search", query_string={"q": q})
        assert r.status_code == 200, q
        html = r.get_data(as_text=True)
        assert "<script>x" not in html, q
        assert 'class="chip" href="/search?q=' in html or 'id="s-gifts"' in html, q
        assert client.get("/search/suggest", query_string={"q": q}).status_code == 200


def test_every_popular_search_finds_something(client):
    import ob_search
    for lang, words in ob_search.POPULAR.items():
        for w in words:
            assert [r for r in _suggest(client, w, lang)["rows"] if r["kind"] == "gift"], w


def test_search_shows_only_public_registries(client):
    import os
    import sqlite3
    signup(client)
    create_registry(client)
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.execute("UPDATE registries SET couple_names='Zelda & Quentin'")
    for vis, seen in (("public", True), ("unlisted", False), ("draft", False)):
        db.execute("UPDATE registries SET visibility=?", (vis,))
        db.commit()
        rows = [r for r in _suggest(client, "zelda")["rows"] if r["kind"] == "couple"]
        assert bool(rows) is seen, vis
        assert ("Zelda" in client.get("/search?q=zelda").get_data(as_text=True).split('id="s-couples"')[-1]
                and 'id="s-couples"' in client.get("/search?q=zelda").get_data(as_text=True)) is seen, vis


def test_header_search_works_without_the_script(client):
    html = client.get("/catalog").get_data(as_text=True)
    assert re.search(r'<form class="hdr-find"[^>]*method="get" action="/search"', html)
    assert 'class="hdr-search" href="/search"' in html


def test_card_page_opens_empty_and_with_a_couples_name(client):
    import os
    import sqlite3
    html = client.get("/card?lang=en").get_data(as_text=True)
    assert 'id="card-canvas"' in html and html.count('name="design"') == 6
    assert 'href="/card"' in client.get("/about").get_data(as_text=True)
    signup(client)
    create_registry(client)
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.execute("UPDATE registries SET couple_names='Zelda & Quentin', visibility='unlisted'")
    db.commit()
    slug = db.execute("SELECT slug FROM registries").fetchone()[0]
    assert "Zelda &amp; Quentin" in client.get("/card?r=" + slug).get_data(as_text=True)
    db.execute("UPDATE registries SET visibility='draft'")
    db.commit()
    assert "Zelda" not in client.get("/card?r=" + slug).get_data(as_text=True).split("</header>")[1].split("<footer")[0]
    assert client.get("/card?r=no-such-registry").status_code == 200
    assert client.get("/g/not-a-token/card").status_code == 404
    assert client.get("/b/not-a-token/card").status_code == 404


def test_card_for_a_chessed_registry_does_not_say_mazal_tov(client):
    """A registry for a family that needs help opened the card as a simcha: "Mazal tov! ... wishing you many more"."""
    import os
    import sqlite3
    signup(client)
    create_registry(client)
    with sqlite3.connect(os.environ["OB_DB_PATH"]) as db:
        db.execute("UPDATE registries SET event_type='chessed', visibility='unlisted'")
        slug = db.execute("SELECT slug FROM registries").fetchone()[0]
    for lang, tov in (("en", "Mazal tov"), ("he", "מזל טוב")):
        page = client.get(f"/card?r={slug}&lang={lang}").get_data(as_text=True)
        assert re.search(r'<option value="chessed"[^>]* selected', page)
        head = re.search(r'id="card-head"[^>]* value="([^"]*)"', page).group(1)
        text = re.search(r'<textarea id="card-text"[^>]*>([^<]*)<', page).group(1)
        assert head and text and tov not in head + text


def test_every_kind_of_registry_has_its_own_card_words(app_module):
    import i18n
    assert set(i18n.EVENT_TYPES) <= set(app_module.CARD_KINDS)
    for kind in app_module.CARD_KINDS:
        assert all(f"card_{part}_{kind}" in t for part in ("head", "text") for t in (i18n.T_EN, i18n.T_HE)), kind


def test_what_a_guest_writes_on_a_card_never_leaves_the_browser(client):
    html = client.get("/card").get_data(as_text=True)
    part = html.split('id="card-maker"')[1].split("</main>")[0]
    assert "<form" not in part and "name=\"text\"" not in part
    js = (BASE / "static" / "app.js").read_text(encoding="utf-8").split("// The card maker (/card)")[1]
    assert "fetch(" not in js and "XMLHttpRequest" not in js and "sendBeacon" not in js


def test_no_ornamental_numbers_in_any_template():
    for p in (BASE / "templates").glob("*.html"):
        s = p.read_text(encoding="utf-8")
        assert "'%02d'" not in s and "rail-n" not in s and "faq-n" not in s, p.name


def test_every_guide_is_listed_once_under_a_topic(client):
    import guides
    listed = [g["slug"] for _t, rows in guides.by_topic() for g in rows]
    assert sorted(listed) == sorted(g["slug"] for g in guides.GUIDES)
    html = client.get("/guides").get_data(as_text=True).split("<main")[1].split("</main>")[0]
    for slug in listed:
        assert html.count('href="/guides/%s"' % slug) == 1, slug


def test_gift_ideas_shows_real_gifts_for_each_budget(client):
    html = client.get("/gift-ideas?lang=en").get_data(as_text=True)
    shelves = html.split('class="ideas-shelf"')[1:]
    assert len(shelves) == 4
    for s in shelves:
        assert s.count("gift-card-shop") >= 3
