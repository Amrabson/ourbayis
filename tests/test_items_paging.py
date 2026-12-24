"""The couple's add-gifts page shows the catalog a page at a time, as the public catalog does. With the whole
catalog on one page it was over 800KB of HTML with 600-odd forms, slow on a phone (2026-12-21)."""
import re

from conftest import signup, create_registry, get_csrf


def _ready(client):
    signup(client)
    create_registry(client)


def _card_ids(html):
    return re.findall(r'<div class="catalog-card" id="c-(\d+)">', html)


def test_add_gifts_page_shows_one_page_of_the_catalog(client, app_module):
    _ready(client)
    size = app_module.ITEMS_ADD_PAGE_SIZE
    with app_module.app.app_context():
        total = app_module.get_db().execute("SELECT COUNT(*) FROM catalog_items WHERE active=1").fetchone()[0]
    assert total > size
    assert not _card_ids(client.get("/registry/items").get_data(as_text=True))   # nothing asked for: just the add box
    html = client.get("/registry/items?page=1").get_data(as_text=True)
    first = _card_ids(html)
    assert len(first) == size
    assert 'class="pager"' in html and 'rel="next"' in html and 'rel="prev"' not in html
    assert len(html) < 300_000
    html2 = client.get("/registry/items?page=2").get_data(as_text=True)
    second = _card_ids(html2)
    assert second and not set(first) & set(second)
    assert 'rel="prev"' in html2
    # a page past the end shows the last page, junk shows the first
    last = (total + size - 1) // size
    assert _card_ids(client.get(f"/registry/items?page={last + 5}").get_data(as_text=True)) == \
        _card_ids(client.get(f"/registry/items?page={last}").get_data(as_text=True))
    assert _card_ids(client.get("/registry/items?page=x").get_data(as_text=True)) == first


def test_every_active_item_is_on_some_page(client, app_module):
    _ready(client)
    with app_module.app.app_context():
        ids = {str(r[0]) for r in app_module.get_db().execute("SELECT id FROM catalog_items WHERE active=1")}
    seen, page = set(), 1
    while True:
        html = client.get(f"/registry/items?page={page}").get_data(as_text=True)
        seen |= set(_card_ids(html))
        if 'rel="next"' not in html:
            break
        page += 1
    assert seen == ids


def test_category_and_search_keep_their_pages(client, app_module):
    _ready(client)
    html = client.get("/registry/items?cat=kitchen&page=2").get_data(as_text=True)
    assert "cat=kitchen" in html.split('class="pager"')[1].split("</nav>")[0]
    # a search with a few results has no pager
    html = client.get("/registry/items?q=platta").get_data(as_text=True)
    assert 'class="pager"' not in html and _card_ids(html)


def test_adding_from_page_two_comes_back_to_the_card(client, app_module):
    _ready(client)
    html = client.get("/registry/items?page=2").get_data(as_text=True)
    cid = _card_ids(html)[0]
    m = re.search(r'<form method="post" action="([^"]+)"[^>]*>\s*<input type="hidden" name="csrf_token" value="[^"]+">'
                  r'\s*<input type="hidden" name="catalog_id" value="%s">' % cid, html)
    assert m and "page=2" in m.group(1)
    r = client.post(m.group(1).replace("&amp;", "&"), data=dict(csrf_token=get_csrf(html), catalog_id=cid))
    assert r.status_code == 302
    assert r.headers["Location"].endswith(f"/registry/items?page=2#c-{cid}")
    after = client.get("/registry/items?page=2").get_data(as_text=True)
    card = after.split(f'id="c-{cid}">')[1].split('<div class="catalog-card"')[0]
    assert 'aria-disabled="true"' in card


def test_adding_from_the_first_page_has_no_page_number(client, app_module):
    _ready(client)
    html = client.get("/registry/items?page=1").get_data(as_text=True)
    cid = _card_ids(html)[0]
    r = client.post("/registry/items/add?cat=&q=", data=dict(csrf_token=get_csrf(html), catalog_id=cid))
    assert r.headers["Location"].endswith(f"/registry/items#c-{cid}")


def test_pager_in_hebrew(client, app_module):
    _ready(client)
    client.get("/?lang=he")
    html = client.get("/registry/items?page=1").get_data(as_text=True)
    nav = html.split('class="pager"')[1].split("</nav>")[0]
    assert "Next" not in nav and "Page" not in nav
    assert re.search(r"[\u0590-\u05ff]", nav)
