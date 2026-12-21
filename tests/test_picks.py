# -*- coding: utf-8 -*-
"""Gifts picked with "+" before there is a registry: kept, taken off, and saved at sign-up or log-in."""
import re

from conftest import create_registry, get_csrf, signup

AJAX = {"X-Requested-With": "fetch"}


def _ids(app_module, n):
    """The first n products on the catalog's first page."""
    html = app_module.app.test_client().get("/catalog").get_data(as_text=True)
    return sorted(int(i) for i in re.findall(r'name="catalog_id" value="(\d+)"', html)[:n])


def _pick(client, cid, off=False):
    data = dict(csrf_token=get_csrf(client.get("/catalog?lang=en").get_data(as_text=True)), catalog_id=str(cid))
    if off:
        data["off"] = "1"
    return client.post("/registry/items/add", data=data, headers=AJAX)


def _on_registry(app_module):
    with app_module.app.app_context():
        return [r["catalog_id"] for r in app_module.get_db().execute(
            "SELECT catalog_id FROM registry_items WHERE archived=0 AND catalog_id IS NOT NULL ORDER BY id")]


def test_pick_take_off_and_the_bar(client, app_module):
    a, b = _ids(app_module, 2)
    assert 'id="pick-bar" hidden' in client.get("/catalog").get_data(as_text=True)
    assert _pick(client, a).get_json()["bar"] == "1 gift picked"
    d = _pick(client, b).get_json()
    assert d["ok"] and d["on"] and d["n"] == 2 and d["bar"] == "2 gifts picked"
    assert _pick(client, b).get_json()["n"] == 2                       # the same one twice is still one
    html = client.get("/catalog").get_data(as_text=True)
    assert 'id="pick-bar" hidden' not in html and 'aria-pressed="true"' in html
    d = _pick(client, a, off=True).get_json()
    assert d["ok"] and not d["on"] and d["n"] == 1
    d = _pick(client, b, off=True).get_json()
    assert d["n"] == 0 and d["bar"] == ""


def test_unknown_product_and_the_limit(client, app_module, monkeypatch):
    assert _pick(client, 999999).status_code == 404
    assert _pick(client, "abc").status_code == 404
    monkeypatch.setattr(app_module, "PICK_MAX", 2)
    a, b, c = _ids(app_module, 3)
    _pick(client, a), _pick(client, b)
    r = _pick(client, c)
    assert r.status_code == 409 and not r.get_json()["ok"]
    with client.session_transaction() as s:
        assert s["pending_add"] == [a, b]                              # nothing dropped to make room


def test_picks_are_shown_at_signup_and_land_on_the_registry(client, app_module):
    ids = _ids(app_module, 2)
    for i in ids:
        _pick(client, i)
    html = client.get("/signup?lang=en").get_data(as_text=True)
    assert "Your 2 gifts are saved" in html and html.split('class="picked"', 1)[1].count("<li>") == 2
    signup(client)
    create_registry(client)
    assert sorted(_on_registry(app_module)) == ids
    page = client.get("/catalog").get_data(as_text=True)
    assert "pick-bar" not in page and 'data-plus="add"' in page and 'data-plus="pick"' not in page


def test_picks_made_before_logging_in_are_saved(client, app_module):
    a, b = _ids(app_module, 2)
    signup(client, email="back@example.com")
    create_registry(client)
    client.post("/registry/items/add", headers=AJAX, data=dict(
        csrf_token=get_csrf(client.get("/catalog").get_data(as_text=True)), catalog_id=str(a)))
    client.post("/logout", data=dict(csrf_token=get_csrf(client.get("/dashboard").get_data(as_text=True))))
    _pick(client, a), _pick(client, b)
    html = client.get("/login?lang=en").get_data(as_text=True)
    assert "Your 2 gifts are saved" in html
    r = client.post("/login", data=dict(csrf_token=get_csrf(html), email="back@example.com", password="password1"),
                    follow_redirects=True)
    assert "The gift you picked is on your registry." in r.get_data(as_text=True)   # one of the two was already there
    assert sorted(_on_registry(app_module)) == [a, b]
    with client.session_transaction() as s:
        assert "pending_add" not in s


def test_account_without_a_registry_can_pick(client, app_module):
    a, b = _ids(app_module, 2)
    signup(client)
    assert _pick(client, a).get_json()["n"] == 1
    r = client.post("/registry/items/add", data=dict(          # the same button without JavaScript
        csrf_token=get_csrf(client.get("/catalog").get_data(as_text=True)), catalog_id=str(b)))
    assert r.status_code == 302 and r.headers["Location"].endswith("/registry/new")
    create_registry(client)
    assert sorted(_on_registry(app_module)) == [a, b]


def test_picking_needs_the_form_token(client, app_module):
    a, = _ids(app_module, 1)
    client.get("/catalog")
    assert client.post("/registry/items/add", data=dict(catalog_id=str(a)), headers=AJAX).status_code == 400
