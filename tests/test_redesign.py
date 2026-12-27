# -*- coding: utf-8 -*-
"""v5 redesign (2026-11-30): store-like homepage with sign-up and search right on it; quicker guest forms."""
import os
import re

from conftest import create_registry, get_csrf, signup

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _start(html):
    return html.split('id="hx-start"', 1)[1].split("</section>", 1)[0]


def test_homepage_signs_up_in_one_step_and_lands_on_setup(client):
    home = client.get("/?lang=en").get_data(as_text=True)
    start = _start(home)
    assert 'action="/signup"' in start and 'name="csrf_token"' in start
    for field in ('name="name"', 'name="email"', 'name="password"', 'name="website"'):
        assert field in start
    r = client.post("/signup", data=dict(csrf_token=get_csrf(start), name="Dina Levi", email="dina@example.com",
                                         password="password1", website=""), follow_redirects=True)
    assert r.status_code == 200 and "Set up your registry" in r.get_data(as_text=True)


def test_homepage_find_box_and_sample_link(client):
    for lang, flag in (("en", "Sample registry"), ("he", "רשימה לדוגמה")):
        start = _start(client.get(f"/?lang={lang}").get_data(as_text=True))
        assert 'action="/find"' in start and 'name="q"' in start
        assert 'href="/sample"' in start and flag in start


def test_signed_in_couple_sees_their_dashboard_instead_of_the_form(client):
    signup(client)
    create_registry(client)
    start = _start(client.get("/?lang=en").get_data(as_text=True))
    assert 'action="/signup"' not in start and 'href="/dashboard"' in start


def test_hero_shows_real_products_linked_to_their_pages(client):
    home = client.get("/?lang=en").get_data(as_text=True)
    hero = home.split('class="hx-table"', 1)[1].split("</figure>", 1)[0]
    tiles = re.findall(r'<a class="hx-tile hx-tile-\d" href="(/catalog/[^"]+)">\s*<img src="(https://[^"]+)"(?: data-full="[^"]+")? alt="([^"]+)"', hero)
    assert len(tiles) == 4
    assert "/catalog/shabbos-candlesticks" == tiles[0][0]
    assert "₪" in hero
    for href, _src, _alt in tiles:
        assert client.get(href).status_code == 200


def test_store_names_and_budget_bands_on_the_homepage(client):
    home = client.get("/?lang=en").get_data(as_text=True)
    stores = home.split('class="hx-store-line"', 1)[1].split("</p>", 1)[0]
    assert "KSP" in stores and "IKEA" in stores
    assert 'href="/gift-ideas/under-200"' in home and 'href="/gift-ideas"' in home


def test_no_old_paper_props_on_the_homepage(client):
    home = client.get("/?lang=en").get_data(as_text=True)
    for gone in ("board-table", "ribbon-list", "plan-pins", "closing-motif"):
        assert gone not in home


def test_one_sans_face_is_loaded(client):
    home = client.get("/").get_data(as_text=True)
    css = open(os.path.join(ROOT, "static", "style.css"), encoding="utf-8").read()
    assert "fonts/heebo-latin.woff2" in home and "Fraunces" not in home       # our own file since 2026-12-27 (test_own_font.py)
    assert set(re.findall(r'@font-face \{\s*font-family: "([^"]+)"', css)) == {"Heebo"}


def test_guest_forms_remember_name_and_email_in_this_browser_only():
    js = open(os.path.join(ROOT, "static", "app.js"), encoding="utf-8").read()
    block = js.split('var KEY = "ob_guest"', 1)[1].split("\n  });\n", 1)[0]
    assert "localStorage.setItem(KEY" in block and js.count('"ob_guest"') == 1   # the whole of it, and nobody else reads it
    assert "send(" not in block and "fetch(" not in block and "XMLHttpRequest" not in block


def test_chumash_comparison_has_both_editions(client):
    for lang in ("en", "he"):
        html = client.get(f"/compare/chumash?lang={lang}").get_data(as_text=True)
        assert "ArtScroll" in html or "ארטסקרול" in html
        assert "Oz Vehadar" in html or "עוז והדר" in html


# ------------------------------------------------------------------ v5.1 store rows (2026-11-30)
def test_store_rows_on_the_homepage(client):
    home = client.get("/?lang=en").get_data(as_text=True)
    mw = home.split('id="hx-mw-track"', 1)[1].split("</ul>", 1)[0]
    cards = re.findall(r'<a class="hx-pcard-name" href="(/catalog/[^"]+)"', mw)
    assert mw.count('class="plus-add"') == len(cards)
    assert 4 <= len(cards) <= 12 and all(client.get(h).status_code == 200 for h in cards[:3])
    assert 'data-scroll="hx-mw-track"' in home
    circles = home.split('class="hx-circle-list"', 1)[1].split("</ul>", 1)[0]
    assert 'href="/gifts/kitchen"' in circles and 'href="/gift-ideas/under-200"' in circles
    brands = home.split('class="hx-brand-list"', 1)[1].split("</ul>", 1)[0]
    assert "Universe" in brands and "/catalog?q=" in brands
    assert brands.index("Universe") < brands.index("IKEA")   # the owner's preferred brand leads
    for repeated in ("hx-mosaic", "rooms-sec", "tools-sec", "hx-strip", "hx-new-track"):   # each room shows once
        assert repeated not in home


def test_category_bar_and_header_search_on_every_page(client):
    for path in ("/?lang=en", "/catalog?lang=en", "/guides?lang=he"):
        html = client.get(path).get_data(as_text=True)
        bar = html.split('class="cat-bar"', 1)[1].split("</nav>", 1)[0]
        assert 'href="/gifts/kitchen"' in bar and 'href="/gift-ideas"' in bar and 'href="/guides"' in bar and 'href="/compare"' not in bar
        assert 'action="/search" role="search" data-suggest="/search/suggest"' in html


def test_couple_pages_show_product_pictures(client, app_module):
    signup(client)
    create_registry(client)
    starter = client.get("/registry/items/starter").get_data(as_text=True)
    assert 'class="starter-thumb"' in starter
    import sqlite3
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    cid = db.execute("SELECT id FROM catalog_items WHERE active=1 AND image != '' LIMIT 1").fetchone()[0]
    db.close()
    page = client.get("/registry/items").get_data(as_text=True)
    client.post("/registry/items/add", data={"csrf_token": get_csrf(page), "catalog_id": cid})
    assert 'class="mine-thumb"' in client.get("/registry/items").get_data(as_text=True)


# ------------------------------------------------------------------ v5.2 couple's page + product page (2026-11-30)
def test_couple_page_hero_is_store_style_with_quick_buttons(client):
    html = client.get("/sample?lang=en").get_data(as_text=True)
    hero = html.split('class="reg-hero ', 1)[1].split("</section>", 1)[0]
    assert "<h1" in hero and 'href="#gifts"' in hero and "invite-rule" not in hero


def test_product_page_has_phone_add_bar_and_no_old_motif(client):
    for path in ("/catalog/shabbos-urn-universe-nr713-13l?lang=en", "/compare/chumash?lang=he"):
        html = client.get(path).get_data(as_text=True)
        assert "closing-motif" not in html and 'class="hx-close"' in html
    html = client.get("/catalog/shabbos-urn-universe-nr713-13l?lang=en").get_data(as_text=True)
    bar = html.split('id="item-bar"', 1)[1].split('class="hx-close"', 1)[0]
    assert 'name="catalog_id"' in bar and "₪" in bar
    assert 'id="item-actions"' in html
