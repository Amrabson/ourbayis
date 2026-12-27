# -*- coding: utf-8 -*-
"""Staying logged in (2026-12-27). A couple comes back for months, mostly from an email on their phone, and typed the password again each
time the browser had been closed. On their own device they can tick a box; without it everything is as it was."""
from datetime import date, datetime, timedelta, timezone

import pytest

from conftest import create_registry, get_csrf, signup

DAYS = 60


def _login(client, password="password1", **kw):
    tok = get_csrf(client.get("/login").get_data(as_text=True))
    return client.post("/login", data=dict(csrf_token=tok, email="a@b.com", password=password, **kw))


def _logout(client):
    return client.post("/logout", data=dict(csrf_token=get_csrf(client.get("/account").get_data(as_text=True))))


def _days_left(client):
    cookie = client.get_cookie("session")       # none after logging out: nothing is left to remember
    ends = cookie and cookie.expires
    return ends and round((ends - datetime.now(timezone.utc)).total_seconds() / 86400)


@pytest.fixture
def couple(client):
    signup(client)
    create_registry(client)
    _logout(client)
    return client


def test_without_the_tick_the_browser_forgets(couple):
    assert _login(couple).status_code == 302 and couple.get("/dashboard").status_code == 200
    assert _days_left(couple) is None


def test_with_it_the_cookie_outlives_the_browser(couple):
    assert _login(couple, stay="1").status_code == 302 and couple.get("/dashboard").status_code == 200
    assert _days_left(couple) == DAYS


def test_each_day_of_use_starts_the_count_again(couple, app_module, monkeypatch):
    _login(couple, stay="1")
    couple.get("/dashboard")
    assert "Set-Cookie" not in couple.get("/dashboard").headers             # once a day is enough
    monkeypatch.setattr(app_module, "_today", lambda: date.today() + timedelta(days=1))
    assert "Set-Cookie" not in couple.get("/static/style.css").headers      # a file that others may keep a copy of
    assert "expires=" in couple.get("/dashboard").headers["Set-Cookie"].lower()


def test_logging_out_ends_it(couple):
    _login(couple, stay="1")
    _logout(couple)
    assert _days_left(couple) is None
    assert couple.get("/dashboard").status_code == 302


def test_a_new_password_ends_it_on_other_devices(couple, app_module):
    phone = app_module.app.test_client()
    _login(phone, stay="1")
    _login(couple, stay="1")
    tok = get_csrf(couple.get("/account").get_data(as_text=True))
    r = couple.post("/account/password", data=dict(csrf_token=tok, current="password1", password="password2", password2="password2",
                                                   current_password="password1", new_password="password2"))
    assert r.status_code in (200, 302) and _login(app_module.app.test_client(), password="password2").status_code == 302
    assert phone.get("/dashboard").status_code == 302 and couple.get("/dashboard").status_code == 200
    assert _days_left(couple) == DAYS


def test_a_new_account_can_ask_for_it_too(client):
    tok = get_csrf(client.get("/signup").get_data(as_text=True))
    client.post("/signup", data=dict(csrf_token=tok, name="Chana", email="c@b.com", password="password1", stay="1"))
    assert client.get("/registry/new").status_code == 200 and _days_left(client) == DAYS


def test_an_admin_never_stays(couple, app_module):
    from werkzeug.security import generate_password_hash
    with app_module.app.app_context():
        app_module.get_db().execute("INSERT INTO admins (username, pw_hash) VALUES ('boss', ?)", (generate_password_hash("a-long-password-1"),))
    _login(couple, stay="1")
    tok = get_csrf(couple.get("/admin/login").get_data(as_text=True))
    r = couple.post("/admin/login", data=dict(csrf_token=tok, username="boss", password="a-long-password-1", stay="1"))
    assert r.status_code == 302 and couple.get("/admin").status_code == 200
    assert _days_left(couple) is None


@pytest.mark.parametrize("lang,label", [("en", "Stay logged in"), ("he", "להישאר מחוברים")])
def test_both_pages_offer_it_unticked_and_say_for_how_long(client, lang, label):
    for url in ("/login", "/signup"):
        page = client.get(f"{url}?lang={lang}").get_data(as_text=True)
        box = page[page.index('name="stay"') - 40:page.index('name="stay"') + 600]
        assert label in box and str(DAYS) in box and "checked" not in box, url


def test_a_wrong_password_keeps_the_tick(couple):
    page = _login(couple, password="not-it-at-all", stay="1").get_data(as_text=True)
    assert 'name="stay" value="1" checked' in page
