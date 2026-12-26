# -*- coding: utf-8 -*-
"""/checklist: the public printable new-home checklist and its "turn this into my registry" POST (2026-12-11)."""
import re
from html.parser import HTMLParser

import conftest
import i18n
import ob_checklist

from conftest import get_csrf, signup, create_registry


def _page(client, lang="en"):
    return client.get(f"/checklist?lang={lang}").get_data(as_text=True)


def _lines(html):
    """[(checkbox id, data-ck, name attr or None)] for every tick box on the page."""
    out = []
    for m in re.finditer(r"<input type=\"checkbox\"([^>]*)>", html):
        a = m.group(1)
        out.append((re.search(r'id="([^"]+)"', a).group(1), re.search(r'data-ck="([^"]+)"', a).group(1),
                    (re.search(r'name="([^"]+)"', a) or [None, None])[1]))
    return out


def _post(client, ids, **extra):
    tok = get_csrf(client.get("/checklist").get_data(as_text=True))
    data = {f"add_{i}": "1" for i in ids}
    data.update(csrf_token=tok, **extra)
    return client.post("/checklist/start", data=data)


def _catalog_ids(app_module, n=None):
    with app_module.app.app_context():
        rows = app_module.get_db().execute("SELECT id FROM catalog_items WHERE active=1 ORDER BY id").fetchall()
    ids = [r[0] for r in rows]
    return ids[:n] if n else ids


def test_renders_both_languages_with_sections_and_enough_lines(client):
    for lang, table in (("en", i18n.T_EN), ("he", i18n.T_HE)):
        html = _page(client, lang)
        for sec in ob_checklist.SECTION_ORDER:
            assert table["ck_sec_" + sec].replace("&", "&amp;") in html, (lang, sec)
        lines = _lines(html)
        assert 60 <= len(lines) <= 90, len(lines)
        assert len({i for i, _, _ in lines}) == len(lines)
        assert table["ck_h1"] in html and table["ck_title"] in html
    assert "New home checklist for Israel: what to buy and what it costs" in _page(client, "en")
    assert "רשימת ציוד לבית חדש: מה צריך וכמה זה עולה" in _page(client, "he")


def test_section_order_and_baby_collapsed(client):
    html = _page(client)
    pos = [html.index(f'id="ck-sec-{s}"') for s in ob_checklist.SECTION_ORDER]
    assert pos == sorted(pos)
    assert re.search(r'<details class="ck-sec ck-sec-collapsed" id="ck-sec-baby">', html)
    assert "<details" in html and "open" not in re.search(r"<details[^>]*>", html).group(0)


def test_ids_unique_and_every_group_exists(app_module):
    ids = [ob_checklist.line_id(sp) for s in ob_checklist.SECTION_ORDER for sp in ob_checklist.LINES[s]]
    assert len(ids) == len(set(ids))
    with app_module.app.test_request_context("/checklist"):
        sections = app_module.checklist_sections(app_module.get_db(), "en")
    assert sum(len(s["lines"]) for s in sections) == len(ids), "a line lost all its catalog items"


def test_price_ranges_come_from_the_database(client, app_module):
    html = _page(client)
    with app_module.app.app_context():
        db = app_module.get_db()
        prices = [r[0] for r in db.execute(
            "SELECT price_nis FROM catalog_items WHERE active=1 AND option_group='kettle' AND price_nis>0")]
    assert "₪{:,}–₪{:,}".format(min(prices), max(prices)) in html
    # a hand-written type with one catalog item shows that single price
    with app_module.app.app_context():
        one = app_module.get_db().execute(
            "SELECT price_nis FROM catalog_items WHERE seed_key='shabbos-lamp'").fetchone()[0]
    assert "₪{:,}".format(one) in html


def test_links_are_valid(client):
    html = _page(client)
    hrefs = set(re.findall(r'<a class="ck-price[^"]*" href="([^"]+)"', html))
    assert len(hrefs) > 50
    assert any(h.startswith("/compare/") for h in hrefs) and any(h.startswith("/catalog") for h in hrefs)
    for h in sorted(hrefs):
        assert client.get(h).status_code == 200, h


def test_starter_tag_follows_starter_groups(client, app_module):
    html = _page(client)
    first = i18n.T_EN["ck_tag_start"]
    tagged = [i for part in html.split(f'<p class="ck-sub">{first}</p>')[1:]
              for i in re.findall(r'<label for="ck-([^"]+)">', part.split("</ul>", 1)[0])]
    assert "platta" in tagged and "kettle" in tagged and "candlesticks" in tagged
    assert "stroller" not in tagged and "baby-crib" not in tagged
    assert "dryer" not in tagged  # no starter item in the dryer group
    assert i18n.T_EN["ck_tag_start"] == "Most homes start with these"


def test_accessibility_basics(client):
    for lang in ("en", "he"):
        html = _page(client, lang)
        assert len(re.findall(r"<h1[ >]", html)) == 1
        ids = set(re.findall(r'<input type="checkbox" id="([^"]+)"', html))
        labels = set(re.findall(r'<label for="([^"]+)"', html))
        assert ids and ids <= labels
        assert 'id="ck-count" aria-live="polite"' in html
        # headings in order: h1 then h2s only
        levels = [int(x) for x in re.findall(r"<h([1-6])[ >]", html.split("<main", 1)[1].split("</main>", 1)[0])]
        assert levels[0] == 1 and set(levels[1:]) == {2}


def test_jsonld_item_list(client):
    import json
    html = _page(client)
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    data = [json.loads(b) for b in blocks]
    il = [d for d in data if d.get("@type") == "ItemList"][0]
    assert [e["name"] for e in il["itemListElement"]][0] == "Kitchen"
    assert len(il["itemListElement"]) == len(ob_checklist.SECTION_ORDER)


def test_wording_rules():
    keys = [k for k in i18n.T_EN if k.startswith(("ck_", "ckl_")) or k == "guide_cta_checklist"]
    assert keys and all(k in i18n.T_HE for k in keys)
    en = " ".join(i18n.T_EN[k] for k in keys)
    he = " ".join(i18n.T_HE[k] for k in keys)
    assert not re.search(r"\b(safe|safely|secure|best|top|leading|must-have|Shabbat)\b|#1", en, re.I)
    for bad in ("בטוח", "בטיחות", "מאובטח", "מוביל", "הכי טוב", "חובה"):
        assert bad not in he, bad


def test_sitemap_and_links(client):
    xml = client.get("/sitemap.xml").get_data(as_text=True)
    assert "/checklist</loc>" in xml and "/checklist?lang=he</loc>" in xml
    for url in ("/", "/guides", "/guides/first-apartment-checklist"):
        assert 'href="/checklist"' in client.get(url).get_data(as_text=True), url
    assert re.search(r'rel="canonical" href="[^"]*/checklist"', _page(client))
    assert 'content="noindex' not in _page(client)


def test_start_requires_csrf(client, app_module):
    r = client.post("/checklist/start", data={f"add_{i}": "1" for i in _catalog_ids(app_module, 3)})
    assert r.status_code in (400, 403)
    with client.session_transaction() as s:
        assert not s.get("pending_add")


def test_start_nothing_ticked_goes_back(client):
    r = _post(client, [])
    assert r.status_code == 302 and r.headers["Location"].endswith("/checklist")


def test_start_signed_out_caps_validates_and_registry_creation_adds(client, app_module):
    ids = _catalog_ids(app_module)
    assert len(ids) > 70
    r = _post(client, ids[:70] + [999999, 888888])  # more than the cap, plus ids that don't exist
    assert r.status_code == 302 and "/signup" in r.headers["Location"]
    with client.session_transaction() as s:
        pend = s["pending_add"]
    assert len(pend) == 60 and 999999 not in pend and set(pend) <= set(ids)
    signup(client)
    create_registry(client)
    with app_module.app.app_context():
        got = {r[0] for r in app_module.get_db().execute("SELECT catalog_id FROM registry_items")}
    assert got == set(pend)
    with client.session_transaction() as s:
        assert "pending_add" not in s


def test_start_retired_ids_are_dropped(client, app_module):
    ids = _catalog_ids(app_module, 3)
    with app_module.app.app_context():
        db = app_module.get_db()
        db.execute("UPDATE catalog_items SET active=0 WHERE id=?", (ids[0],))
    _post(client, ids)
    with client.session_transaction() as s:
        assert s["pending_add"] == ids[1:]


def test_start_signed_in_adds_directly(client, app_module):
    signup(client)
    create_registry(client)
    ids = _catalog_ids(app_module, 4)
    r = _post(client, ids)
    assert r.status_code == 302 and "/registry/items" in r.headers["Location"]
    with app_module.app.app_context():
        got = {r[0] for r in app_module.get_db().execute("SELECT catalog_id FROM registry_items")}
    assert got == set(ids)
    with client.session_transaction() as s:
        assert not s.get("pending_add")
    # a second tick of the same lines adds nothing new (no duplicates)
    _post(client, ids)
    with app_module.app.app_context():
        assert app_module.get_db().execute("SELECT COUNT(*) FROM registry_items").fetchone()[0] == 4


def test_start_uses_each_lines_catalog_item(client, app_module):
    html = _page(client)
    named = [n for _, _, n in _lines(html) if n]
    assert len(named) >= 60
    r = _post(client, [int(n[4:]) for n in named[:5]])
    assert r.status_code == 302
    with client.session_transaction() as s:
        assert len(s["pending_add"]) == 5


def test_honeypot_is_ignored(client, app_module):
    r = _post(client, _catalog_ids(app_module, 2), website="spam")
    with client.session_transaction() as s:
        assert not s.get("pending_add")
    assert r.status_code == 302


def test_a_link_to_a_starting_point_keeps_their_own_ticks():
    """Every old /setup-cost link opens the page ticked. The ticks a visitor saved before stay saved until they change something."""
    js = (conftest.BASE / "static" / "app.js").read_text(encoding="utf-8")
    page = js[js.index('var KEY = "ob_checklist_v1"'):]
    page = page[:page.index("beforeprint")]
    assert page.index("if (keep === false) return;") < page.index("localStorage.setItem(KEY")
    assert 'render(!form.hasAttribute("data-start"));' in page
