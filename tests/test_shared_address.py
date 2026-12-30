# -*- coding: utf-8 -*-
"""Many people behind one internet address (a yeshiva, everyone with the same internet filter): the limits are for a visitor, and the
address as a whole has a much higher one (app.rate_limited)."""
import re

import pytest

from conftest import add_item, create_registry, get_csrf, get_form_key, signup


def slug(app_module):
    with app_module.app.app_context():
        return app_module.get_db().execute("SELECT slug FROM registries").fetchone()[0]


def one(app_module, sql, *args):
    with app_module.app.app_context():
        return app_module.get_db().execute(sql, args).fetchone()[0]


@pytest.fixture
def registry(client, app_module):
    signup(client)
    create_registry(client)
    add_item(client, name="Towels")
    with app_module.app.app_context():
        app_module.get_db().execute("UPDATE registry_items SET qty_wanted=99")
    return slug(app_module)


def give(app_module, where, name, c=None):
    c = c or app_module.app.test_client()
    page = c.get("/r/" + where).get_data(as_text=True)
    return c.post("/r/%s/claim/1" % where, data=dict(csrf_token=get_csrf(page), form_key=get_form_key(page), guest_name=name, give="buy", qty=1))


def test_a_whole_yeshiva_gives_gifts(app_module, registry):
    codes = [give(app_module, registry, "Bochur %d" % i).status_code for i in range(25)]
    assert codes == [302] * 25
    assert one(app_module, "SELECT COUNT(*) FROM claims") == 25


def test_one_visitor_still_has_a_limit(app_module, registry):
    c = app_module.app.test_client()
    codes = [give(app_module, registry, "Again %d" % i, c).status_code for i in range(17)]
    assert codes[:15] == [302] * 15 and codes[15:] == [429] * 2
    assert give(app_module, registry, "Next door").status_code == 302


def test_and_so_does_an_address(app_module, registry, monkeypatch):
    """Someone who comes without cookies each time doesn't get past it."""
    monkeypatch.setattr(app_module, "ONE_ADDRESS", 2)
    codes = [give(app_module, registry, "Bot %d" % i).status_code for i in range(32)]
    assert codes[:30] == [302] * 30 and codes[30:] == [429] * 2


def test_couples_sign_up_and_log_in(app_module):
    def door(path, i, **more):
        c = app_module.app.test_client()
        tok = get_csrf(c.get(path).get_data(as_text=True))
        return c.post(path, data=dict(csrf_token=tok, email="c%d@example.com" % i, password="password1", **more)).status_code
    assert [door("/signup", i, name="Couple %d" % i) for i in range(12)] == [302] * 12
    assert [door("/login", i) for i in range(12)] == [302] * 12


def test_the_password_of_one_account_still_runs_out(app_module, client):
    signup(client)
    codes = []
    for _ in range(12):
        c = app_module.app.test_client()
        tok = get_csrf(c.get("/login").get_data(as_text=True))
        codes.append(c.post("/login", data=dict(csrf_token=tok, email="a@b.com", password="wrong-one")).status_code)
    assert codes[:10] == [200] * 10 and codes[10:] == [429] * 2


def test_the_password_box_in_settings_counts_the_account(app_module, client):
    """A new session of the same account doesn't get new tries."""
    signup(client)
    create_registry(client)
    codes = []
    for _ in range(10):
        c = app_module.app.test_client()
        with c.session_transaction() as s:
            s["uid"], s["sv"] = 1, 1
        page = c.get("/registry/edit").get_data(as_text=True)
        codes.append(c.post("/registry/edit", data=dict(csrf_token=get_csrf(page), title="Home", couple_names="A & B",
                                                        paypal_url="paypal.me/x", current_password="wrong-one")).status_code)
    assert codes[:8] == [200] * 8 and codes[8:] == [429] * 2


def test_a_lost_order_is_found_by_everyone(app_module, client, monkeypatch):
    """The sixth in an hour was told "check your email", and nothing was sent."""
    monkeypatch.setattr(app_module.ob_mail, "configured", lambda: True)
    monkeypatch.setattr(app_module, "_mail_host_trusted", lambda: True)
    with app_module.app.app_context():
        db = app_module.get_db()
        for i in range(8):
            db.execute("INSERT INTO concierge_requests (status, catalog_id, item_price_nis, fee_nis, guest_name, guest_email, lang)"
                       " VALUES ('new', 1, 100, 35, 'G', ?, 'en')", ("g%d@example.com" % i,))
    for i in range(8):
        c = app_module.app.test_client()
        tok = get_csrf(c.get("/concierge/find").get_data(as_text=True))
        c.post("/concierge/find", data=dict(csrf_token=tok, email="g%d@example.com" % i))
    assert one(app_module, "SELECT COUNT(*) FROM mail_outbox") == 8


def test_nobodys_inbox_is_filled_from_many_browsers(app_module, client, monkeypatch):
    monkeypatch.setattr(app_module.ob_mail, "configured", lambda: True)
    with app_module.app.app_context():
        app_module.get_db().execute("INSERT INTO concierge_requests (status, catalog_id, item_price_nis, fee_nis, guest_name, guest_email, lang)"
                                    " VALUES ('new', 1, 100, 35, 'G', 'g@example.com', 'en')")
    for _ in range(9):
        c = app_module.app.test_client()
        tok = get_csrf(c.get("/concierge/find").get_data(as_text=True))
        c.post("/concierge/find", data=dict(csrf_token=tok, email="G@example.com"))
    assert one(app_module, "SELECT COUNT(*) FROM mail_outbox") == 5


def test_the_link_email_too(app_module, registry, monkeypatch):
    monkeypatch.setattr(app_module.ob_mail, "configured", lambda: True)
    codes = []
    for i in range(8):
        c = app_module.app.test_client()
        page = give(app_module, registry, "Guest %d" % i, c).headers["Location"].split("?")[0]
        tok = get_csrf(c.get(page).get_data(as_text=True))
        codes.append(c.post(page + "/email", data=dict(csrf_token=tok, email="victim@example.com")).status_code)
    assert codes == [302] * 5 + [429] * 3


def test_no_session_key_is_kept(app_module, registry):
    c = app_module.app.test_client()
    give(app_module, registry, "Rivka", c)
    with c.session_transaction() as s:
        token = s["_csrf"]
    with app_module.app.app_context():
        keys = [r[0] for r in app_module.get_db().execute("SELECT key FROM rate_events")]
    assert keys and not any(token in k for k in keys)
