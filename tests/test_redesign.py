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
    tiles = re.findall(r'<a class="hx-tile hx-tile-\d" href="(/catalog/[^"]+)">\s*<img src="(https://[^"]+)" alt="([^"]+)"', hero)
    assert len(tiles) == 4
    assert "/catalog/shabbos-candlesticks" == tiles[0][0]
    assert "₪" in hero
    for href, _src, _alt in tiles:
        assert client.get(href).status_code == 200


def test_store_names_and_budget_bands_on_the_homepage(client):
    home = client.get("/?lang=en").get_data(as_text=True)
    stores = home.split('class="hx-store-list"', 1)[1].split("</ul>", 1)[0]
    assert "KSP" in stores and "IKEA" in stores
    for band in ("under-200", "200-500", "500-1500", "1500-plus"):
        assert f'href="/gift-ideas/{band}"' in home


def test_no_old_paper_props_on_the_homepage(client):
    home = client.get("/?lang=en").get_data(as_text=True)
    for gone in ("board-table", "ribbon-list", "plan-pins", "closing-motif"):
        assert gone not in home


def test_one_sans_face_is_loaded(client):
    home = client.get("/").get_data(as_text=True)
    assert "family=Heebo" in home and "Fraunces" not in home


def test_guest_forms_remember_name_and_email_in_this_browser_only():
    js = open(os.path.join(ROOT, "static", "app.js"), encoding="utf-8").read()
    block = js.split('var KEY = "ob_guest"', 1)[1]
    assert "localStorage" in block and "fetch(" not in block and "XMLHttpRequest" not in block


def test_chumash_comparison_has_both_editions(client):
    for lang in ("en", "he"):
        html = client.get(f"/compare/chumash?lang={lang}").get_data(as_text=True)
        assert "ArtScroll" in html or "ארטסקרול" in html
        assert "Oz Vehadar" in html or "עוז והדר" in html
