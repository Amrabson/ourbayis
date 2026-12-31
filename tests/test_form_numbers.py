# -*- coding: utf-8 -*-
"""Number boxes on the couple's and the admin's forms: a number too big for SQLite, "inf" or junk is
held to the box's range or refused, never a server error (scheduled run 2026-12-20, second run)."""
import os
import sqlite3

from conftest import get_csrf, signup, create_registry, add_item
from test_p1 import admin_login

HUGE = "99999999999999999999999"


def _db(app_module):
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


def test_form_price_holds_the_range(app_module):
    fp = app_module.form_price
    assert [fp("250"), fp(" 40 "), fp(""), fp(None), fp("abc"), fp("12.5"), fp("-5"), fp(HUGE)] == \
        [250, 40, 0, 0, 0, 13, 0, app_module.PRICE_MAX_NIS]
    assert fp(HUGE, 999999) == 999999


def test_custom_gift_with_a_huge_price_is_saved_at_the_cap(client, app_module):
    signup(client)
    create_registry(client)
    r = add_item(client, name="Big Price Pot", price_nis=HUGE, url="")
    assert r.status_code == 200
    row = _db(app_module).execute("SELECT price_nis FROM registry_items WHERE name='Big Price Pot'").fetchone()
    assert row["price_nis"] == app_module.PRICE_MAX_NIS


def test_item_edit_with_a_huge_price_is_no_server_error(client, app_module):
    signup(client)
    create_registry(client)
    add_item(client, name="Edit Me", price_nis="300", url="")
    item_id = _db(app_module).execute("SELECT id FROM registry_items WHERE name='Edit Me'").fetchone()[0]
    page = client.get(f"/registry/items/{item_id}/edit").get_data(as_text=True)
    r = client.post(f"/registry/items/{item_id}/edit", data=dict(
        csrf_token=get_csrf(page), name="Edit Me", qty_wanted="1", price_nis=HUGE), follow_redirects=True)
    assert r.status_code == 200
    price = _db(app_module).execute("SELECT price_nis FROM registry_items WHERE id=?", (item_id,)).fetchone()[0]
    assert price == app_module.PRICE_MAX_NIS


def test_admin_catalog_form_refuses_junk_numbers(client, app_module):
    admin_login(client)
    page = client.get("/admin/catalog/new").get_data(as_text=True)
    base = dict(csrf_token=get_csrf(page), name="Zz Numbers", category="home", active="on", kind="idea")
    for price, sort in (("inf", "0"), ("150", "inf"), ("150", HUGE), (HUGE, "1e400")):
        r = client.post("/admin/catalog/new", data=dict(base, price_nis=price, sort=sort))
        assert r.status_code in (200, 302), (price, sort)
    r = client.post("/admin/catalog/new", data=dict(base, price_nis="abc", sort="0"))
    assert r.status_code == 200 and "Enter the price in shekels" in r.get_data(as_text=True)
    rows = _db(app_module).execute("SELECT price_nis, sort FROM catalog_items WHERE name='Zz Numbers'").fetchall()
    assert rows and all(0 <= p <= 999999 and -99999 <= s <= 99999 for p, s in rows)
    r = client.post("/admin/catalog/new", data=dict(base, name="Zz Negative Sort", price_nis="10", sort="-3"))
    assert r.status_code == 302
    assert _db(app_module).execute("SELECT sort FROM catalog_items WHERE name='Zz Negative Sort'").fetchone()[0] == -3


def test_an_id_too_big_for_sqlite_in_a_url_is_a_404(client, app_module):
    """<int:...> in a path is a row id; "/go/c/9999...9" used to reach SQLite and answer with a server error."""
    assert client.get(f"/go/c/{HUGE}").status_code == 404
    assert client.get(f"/go/i/{HUGE}").status_code == 404
    signup(client)
    create_registry(client)
    assert client.get(f"/registry/items/{HUGE}/edit").status_code == 404
    admin = app_module.app.test_client()
    admin_login(admin)
    assert admin.get(f"/admin/catalog/{HUGE}/edit").status_code == 404
    assert admin.get(f"/admin/concierge/{HUGE}").status_code == 404
    assert client.get("/go/c/1").status_code != 500  # ordinary ids still route
