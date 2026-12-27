# -*- coding: utf-8 -*-
"""A couple types their city once; a guest reads it in the language of the page (2026-12-27)."""
import re

import pytest

import ob_packet
from conftest import create_registry, signup
from test_hebrew_date import _db


@pytest.mark.parametrize("typed,he,en", [
    ("Yerushalayim", "ירושלים", "Yerushalayim"), ("Jerusalem", "ירושלים", "Jerusalem"), ("ירושלים", "ירושלים", "Yerushalayim"),
    ("beit shemesh", "בית שמש", "beit shemesh"), ("Ramat Beit Shemesh", "רמת בית שמש", "Ramat Beit Shemesh"), ("RBS", "רמת בית שמש", "RBS"),
    ("רמת בית שמש", "רמת בית שמש", "Ramat Beit Shemesh"), ("Tel Aviv", "תל אביב", "Tel Aviv"), ("תל אביב", "תל אביב", "Tel Aviv"),
    ("Modiin", "מודיעין", "Modiin"), ("Kiryat Sefer", "קרית ספר", "Kiryat Sefer"), ("קריית גת", "קריית גת", "Kiryat Gat"),
    ("בני ברק", "בני ברק", "Bnei Brak"), ("Lakewood, NJ", "Lakewood, NJ", "Lakewood, NJ"), ("יבנאל", "יבנאל", "יבנאל"), ("", "", ""), (None, "", "")])
def test_the_city_in_both_languages(typed, he, en):
    assert (ob_packet.city_shown(typed, "he"), ob_packet.city_shown(typed, "en")) == (he, en)


def test_every_city_we_know_has_an_english_name():
    for he in ob_packet._CITIES:
        assert re.fullmatch(r"[A-Z][A-Za-z' -]+", ob_packet.city_shown(he, "en")), he


def test_on_the_pages_that_name_it(client, app_module):
    signup(client)
    create_registry(client)
    db = _db()
    db.execute("UPDATE registries SET city='Beit Shemesh', visibility='public'")
    db.commit()
    reg = db.execute("SELECT * FROM registries").fetchone()
    guest = app_module.app.test_client()
    names = reg["couple_names"]
    for url, c in ((f"/r/{reg['slug']}", guest), (f"/find?q={names.split()[0]}", guest), (f"/search?q={names.split()[0]}", guest), ("/dashboard", client)):
        sep = "&" if "?" in url else "?"
        he, en = (c.get(f"{url}{sep}lang={x}").get_data(as_text=True) for x in ("he", "en"))
        assert "בית שמש" in he and "Beit Shemesh" not in he, url
        assert "Beit Shemesh" in en and "בית שמש" not in en, url
    page = guest.get(f"/r/{reg['slug']}?lang=he").get_data(as_text=True)
    assert "בית שמש" in re.search(r'property="og:description" content="([^"]*)"', page).group(1)       # the preview in WhatsApp
    assert 'value="Beit Shemesh"' in client.get("/registry/edit?lang=he").get_data(as_text=True)      # what they typed stays theirs
