# -*- coding: utf-8 -*-
"""A guest's phone forgets the session when the browser is closed, and some never keep one: a gift sent from a page that was
still open goes through (2026-12-27). It used to say "That page was open too long" and offer a login."""
import os
import sqlite3

import pytest

from conftest import add_item, create_registry, get_csrf, get_form_key, signup

HERE = {"Origin": "http://localhost"}


def _claims():
    con = sqlite3.connect(os.environ["OB_DB_PATH"])
    return con.execute("SELECT COUNT(*) FROM claims").fetchone()[0]


@pytest.fixture
def gift(app):
    """(a guest whose session is gone, the address and fields of the gift form that is still open)."""
    couple = app.test_client()
    signup(couple)
    create_registry(couple)
    add_item(couple, name="Kettle")
    con = sqlite3.connect(os.environ["OB_DB_PATH"])
    slug, item = con.execute("SELECT g.slug, i.id FROM registries g JOIN registry_items i ON i.registry_id = g.id").fetchone()
    guest = app.test_client()
    html = guest.get("/r/%s?lang=en" % slug).get_data(as_text=True)
    with guest.session_transaction() as s:
        s.clear()
    return guest, "/r/%s/claim/%d" % (slug, item), dict(csrf_token=get_csrf(html), form_key=get_form_key(html), guest_name="Aunt Miriam", qty="1", give="buy")


def test_a_gift_from_a_page_left_open_goes_through(gift):
    guest, url, form = gift
    r = guest.post(url, data=form, headers=HERE)
    assert r.status_code == 302 and "/g/" in r.location and _claims() == 1
    guest.post(url, data=form, headers=HERE)
    assert _claims() == 1        # the second press is still the same gift


@pytest.mark.parametrize("origin", [None, "null", "https://evil.example", "http://localhost.evil.example", "http://["])
def test_a_form_from_anywhere_else_does_not(gift, origin):
    guest, url, form = gift
    r = guest.post(url, data=form, headers={"Origin": origin} if origin else {})
    html = r.get_data(as_text=True)
    assert r.status_code == 400 and _claims() == 0
    assert "Nothing was saved" in html and "Log in again" not in html      # a guest has no account


def test_on_the_live_site_only_a_secure_page_counts(app, gift):
    guest, url, form = gift
    app.config["SESSION_COOKIE_SECURE"] = True
    assert guest.post(url, data=form, headers=HERE).status_code == 400
    assert guest.post(url, data=form, headers={"Origin": "https://localhost"}).status_code == 302


def test_what_belongs_to_an_account_still_needs_the_right_page(app):
    """One computer, two couples: a page left open by the first must not write into the registry of the second."""
    client = app.test_client()
    signup(client, email="first@b.com")
    create_registry(client, title="First")
    old = get_csrf(client.get("/registry/edit").get_data(as_text=True))
    form = dict(csrf_token=old, title="Changed", couple_names="A & B", event_type="wedding")
    with client.session_transaction() as s:
        s.clear()
    assert client.post("/registry/edit", data=form, headers=HERE).status_code == 400          # nobody is logged in
    signup(client, email="second@b.com")
    create_registry(client, title="Second")
    assert client.post("/registry/edit", data=form, headers=HERE).status_code == 400
    assert client.post("/contact", data=form, headers=HERE).status_code == 400
    con = sqlite3.connect(os.environ["OB_DB_PATH"])
    assert [r[0] for r in con.execute("SELECT title FROM registries ORDER BY id")] == ["First", "Second"]


def test_an_order_from_a_browser_without_cookies_shows_that_it_was_taken(app):
    """The thanks page looks in the session for the order. Without one it sent the guest to the catalog, with nothing said."""
    guest = app.test_client(use_cookies=False)
    form = dict(guest_name="Aunt Miriam", guest_email="miriam@example.com", guest_country="USA", currency="USD", recipient_name="Rivka Levi",
                street="Sorotzkin 12", apt="5", city="Yerushalayim", recipient_phone="050-1234567", consent="1", occasion="any")
    con = sqlite3.connect(os.environ["OB_DB_PATH"])
    slug = con.execute("SELECT seed_key FROM catalog_items WHERE active=1 AND url != '' AND availability != 'unavailable' AND price_nis > 100"
                       " AND kind='product'").fetchone()[0]
    r = guest.post("/concierge/" + slug, data=form, headers=HERE)
    assert r.status_code == 302 and "/o/" in r.location
    assert "Your gift order" in guest.get(r.location).get_data(as_text=True)
    r = app.test_client().get("/concierge/thanks")
    assert r.location == "/catalog"


def test_a_gift_typed_after_the_login_ended_is_not_said_to_be_kept(app):
    client = app.test_client()
    signup(client)
    create_registry(client)
    form = dict(csrf_token=get_csrf(client.get("/registry/items").get_data(as_text=True)), name="Grandmother's candlesticks")
    with client.session_transaction() as s:
        s.clear()
    r = client.post("/registry/items/add", data=form, headers=HERE)
    assert r.status_code == 400 and "Log in again" in r.get_data(as_text=True)
    assert client.post("/registry/items/add", data=dict(form, catalog_id="5"), headers=HERE).location == "/signup"   # a catalog gift is


def test_every_page_behind_a_login_says_so(app_module):
    """csrf_protect goes by `login`, which the two decorators set: a page that asks for an account in another way must be known here."""
    app, own = app_module.app, set()
    for rule in app.url_map.iter_rules():
        if "POST" in rule.methods and not getattr(app.view_functions[rule.endpoint], "login", None):
            own.add(rule.endpoint)
    assert not [e for e in own if e.startswith(("admin_", "dashboard_", "account_", "registry_", "claim_"))
                and e not in {"admin_login", "admin_logout", "admin_join", "claim_item"}], sorted(own)
