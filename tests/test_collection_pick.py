# -*- coding: utf-8 -*-
"""/collections/<slug>/pick: add several gifts of a collection to the registry in one go."""
import os
import re
import sqlite3

from conftest import create_registry, get_csrf, signup

SLUG = "shabbos-table"


def _db():
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


def _items(app_module):
    oc = app_module.ob_collections
    return oc.collection_items(_db(), oc.BY_SLUG[SLUG])


def _boxes(html):
    """{catalog_id: (checked, disabled)} for every checkbox on the page."""
    out = {}
    for m in re.finditer(r'<input type="checkbox" name="add_(\d+)"[^>]*>', html):
        tag = m.group(0)
        out[int(m.group(1))] = (" checked" in tag, " disabled" in tag)
    return out


def _ready(client):
    signup(client)
    create_registry(client)


def _post(client, data):
    tok = get_csrf(client.get(f"/collections/{SLUG}/pick").get_data(as_text=True))
    return client.post(f"/collections/{SLUG}/pick", data=dict(csrf_token=tok, **data))


def _have(client):
    return {r["catalog_id"]: r["qty_wanted"] for r in _db().execute(
        "SELECT catalog_id, qty_wanted FROM registry_items WHERE catalog_id IS NOT NULL")}


def test_anonymous_goes_to_login_and_comes_back(client):
    r = client.get(f"/collections/{SLUG}/pick")
    assert r.status_code == 302 and "/login" in r.headers["Location"]
    assert f"next=%2Fcollections%2F{SLUG}%2Fpick" in r.headers["Location"] or f"next=/collections/{SLUG}/pick" in r.headers["Location"]


def test_collection_page_has_the_button(client):
    html = client.get(f"/collections/{SLUG}").get_data(as_text=True)
    assert f'href="/collections/{SLUG}/pick"' in html and "Add gifts from this collection to your registry" in html
    he = client.get(f"/collections/{SLUG}?lang=he").get_data(as_text=True)
    assert "להוסיף מתנות מהאוסף הזה לרשימה שלכם" in he


def test_signed_in_without_registry_goes_to_creation(client):
    signup(client)
    r = client.get(f"/collections/{SLUG}/pick")
    assert r.status_code == 302 and "/registry/new" in r.headers["Location"]


def test_unknown_slug_404(client):
    _ready(client)
    assert client.get("/collections/nope/pick").status_code == 404


def test_one_pre_ticked_per_option_group_and_never_unavailable(client, app_module):
    _ready(client)
    items = _items(app_module)
    boxes = _boxes(client.get(f"/collections/{SLUG}/pick").get_data(as_text=True))
    assert set(boxes) == {r["id"] for r in items}
    def buyable(r):
        return r["url"] and r["price_nis"] and (r["availability"] or "") != "unavailable"
    groups = {}
    for r in items:
        if r["option_group"]:
            groups.setdefault(r["option_group"], []).append(r)
    assert groups, "the Shabbos collection should contain comparison groups"
    for g, rows in groups.items():
        ticked = [r for r in rows if boxes[r["id"]][0]]
        want = 1 if any(buyable(r) for r in rows) else 0
        assert len(ticked) == want, g
        if ticked:
            cands = [r for r in rows if buyable(r)]
            std = [r for r in cands if r["tier"] == "standard"]
            assert ticked[0]["id"] == min(std or cands, key=lambda r: (r["price_nis"], r["id"]))["id"]
    for r in items:
        if not r["option_group"]:
            assert boxes[r["id"]][0] == bool(buyable(r)), r["seed_key"]
        if (r["availability"] or "") == "unavailable":
            assert not boxes[r["id"]][0]


def test_already_added_items_are_disabled(client, app_module):
    _ready(client)
    first = [r for r in _items(app_module) if not r["option_group"]][0]
    _post(client, {f"add_{first['id']}": "1"})
    html = client.get(f"/collections/{SLUG}/pick").get_data(as_text=True)
    assert _boxes(html)[first["id"]] == (False, True)
    assert "Already on your registry" in html and "Add selected" in html and "Back to the collection" in html


def test_post_adds_only_checked_skips_duplicates_respects_qty(client, app_module):
    _ready(client)
    a, b, c = [r for r in _items(app_module) if r["url"]][:3]
    r = _post(client, {f"add_{a['id']}": "1", f"qty_{a['id']}": "3", f"add_{b['id']}": "1", f"qty_{b['id']}": "500",
                       f"qty_{c['id']}": "2"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/registry/items#mine")
    assert _have(client) == {a["id"]: 3, b["id"]: 99}
    flash = client.get("/registry/items").get_data(as_text=True)
    assert "Added 2 gifts from The Shabbos table" in flash
    _post(client, {f"add_{a['id']}": "1", f"qty_{a['id']}": "7", f"add_{c['id']}": "1"})
    assert _have(client) == {a["id"]: 3, b["id"]: 99, c["id"]: 1}


def test_post_ignores_gifts_outside_the_collection(client, app_module):
    _ready(client)
    ids = {r["id"] for r in _items(app_module)}
    other = _db().execute("SELECT id FROM catalog_items WHERE active=1 AND id NOT IN (%s) LIMIT 1"
                          % ",".join(map(str, ids))).fetchone()["id"]
    _post(client, {f"add_{other}": "1"})
    assert _have(client) == {}


def test_post_requires_csrf(client, app_module):
    _ready(client)
    a = _items(app_module)[0]
    r = client.post(f"/collections/{SLUG}/pick", data={f"add_{a['id']}": "1"})
    assert r.status_code in (400, 403)
    assert _have(client) == {}


def test_hebrew_page_renders(client):
    _ready(client)
    html = client.get(f"/collections/{SLUG}/pick?lang=he").get_data(as_text=True)
    assert 'dir="rtl"' in html and "הוספת מתנות מהאוסף" in html and "חזרה לאוסף" in html
    assert "Add gifts from this collection" not in html
