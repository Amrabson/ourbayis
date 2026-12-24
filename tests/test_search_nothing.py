# -*- coding: utf-8 -*-
"""A search that finds nothing (2026-12-24): the header's search box leads to /search, which had no way on from there.
It now says why a couple may not show up, and has the "Can't find it?" form with the searched words filled in."""
import os
import re
import sqlite3

import pytest

from conftest import get_csrf


def _main(html):
    return html.split("<main")[1].split("</main>")[0]


@pytest.mark.parametrize("lang,ask,couple", [("en", "Can&#39;t find it?", "open only with the couple&#39;s own link"),
                                             ("he", "לא מצאתם?", "נפתחות רק עם הקישור")])
def test_nothing_found_offers_a_way_on(client, lang, ask, couple):
    page = _main(client.get(f"/search?q=zzqxv&lang={lang}").get_data(as_text=True))
    assert ask in page and couple in page
    assert re.search(r'<textarea name="text"[^>]*>zzqxv</textarea>', page)
    assert 'name="next" value="/search?q=zzqxv#ask"' in page
    assert 'href="/find?q=zzqxv"' not in page       # the same search again: it can only find nothing again


def test_asking_from_the_search_page_comes_back_to_it(client):
    page = client.get("/search?q=" + "%D7%A2%D7%92%D7%9C%D7%94%20%D7%9B%D7%97%D7%95%D7%9C%D7%94&lang=he").get_data(as_text=True)
    back = re.search(r'name="next" value="([^"]+)"', page).group(1)
    r = client.post("/request-product", data=dict(csrf_token=get_csrf(page), text="עגלה כחולה", next=back))
    assert r.headers["Location"].startswith("/search?q=") and r.headers["Location"].endswith("#ask")
    assert client.get(r.headers["Location"].split("#")[0]).status_code == 200
    with sqlite3.connect(os.environ["OB_DB_PATH"]) as db:
        assert db.execute("SELECT text, lang FROM product_requests").fetchone() == ("עגלה כחולה", "he")


def test_the_form_stays_empty_when_gifts_were_found(client):
    page = _main(client.get("/search?q=kettle&lang=en").get_data(as_text=True))
    assert 'id="s-gifts"' in page and re.search(r'<textarea name="text"[^>]*></textarea>', page)
    assert "request-product" not in _main(client.get("/search").get_data(as_text=True))    # nothing searched yet


def test_the_catalog_fills_in_what_was_not_found_too(client):
    page = _main(client.get("/catalog?q=zzqxv&lang=en").get_data(as_text=True))
    assert re.search(r'<textarea name="text"[^>]*>zzqxv</textarea>', page)
    assert re.search(r'<textarea name="text"[^>]*></textarea>', _main(client.get("/catalog?q=kettle").get_data(as_text=True)))


def test_what_was_searched_is_escaped(client):
    for path in ("/search", "/catalog"):
        assert "</textarea><script" not in client.get(path, query_string={"q": "</textarea><script>zz"}).get_data(as_text=True)


@pytest.mark.parametrize("q", [", ,", "//", "!!", "%%", "__"])
def test_only_punctuation_finds_nothing(client, q):
    """Two commas used to bring up the whole catalog."""
    page = _main(client.get("/search", query_string={"q": q}).get_data(as_text=True))
    assert 'id="s-gifts"' not in page
    assert client.get("/search/suggest", query_string={"q": q}).get_json()["rows"] == []


def test_one_letter_asks_for_more(client):
    page = _main(client.get("/search?q=k&lang=en").get_data(as_text=True))
    assert "at least two letters" in page and "request-product" not in page
    assert "לפחות שתי אותיות" in _main(client.get("/search?q=k&lang=he").get_data(as_text=True))
