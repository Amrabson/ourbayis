"""The couple's own menu, the filters on their gifts, and changing the sign-in details (2026-12-24)."""
import re
from html import unescape

import pytest

import i18n
from conftest import create_registry, get_csrf, signup
from test_basket_order import _post, shop  # noqa: F401  (fixture)
from test_p2 import _db

PAGES = {"/dashboard": ("home", None), "/registry/questions": ("home", "asks"),
         "/registry/items": ("gifts", "mine"), "/registry/check": ("gifts", "mine"), "/registry/told": ("gifts", "mine"),
         "/registry/items/starter": ("gifts", "mine"), "/registry/left": ("gifts", "left"), "/registry/receipts": ("gifts", "papers"),
         "/registry/keilim": ("gifts", "keilim"),
         "/dashboard/thanks": ("thanks", None),
         "/registry/share": ("share", "send"), "/dashboard/list": ("share", "paper"), "/dashboard/print": ("share", "insert"),
         "/registry/edit": ("settings", "details"), "/registry/people": ("settings", "people"), "/account": ("settings", "account")}


def _menu(html):
    nav = re.search(r'<nav class="cat-bar couple-bar".*?</nav>', html, re.S)
    return nav and nav.group(0)


def _on(menu):
    """(the place, the page under it) that are marked as the one you're on."""
    place = re.search(r'aria-current="(?:page|true)"><svg.*?</svg><span>([^<]+)</span>', menu)
    page = re.search(r'aria-current="page">([^<]+)', menu)
    return unescape(place.group(1)), page and unescape(page.group(1)).strip()


def test_every_couple_page_has_the_menu_and_marks_itself(client):
    signup(client)
    create_registry(client)
    for lang in ("en", "he"):
        for path, (place, key) in PAGES.items():
            r = client.get(f"{path}?lang={lang}")
            assert r.status_code == 200, path
            menu = _menu(r.get_data(as_text=True))
            assert _on(menu) == (i18n.t("cmenu_" + place, lang), key and i18n.t("cmenu_" + key, lang)), path
            assert menu.split('class="wrap couple-pages"')[0].count("<a ") == 5 and "couple-n" not in menu


def test_questions_join_the_menu_once_there_is_one(client):
    signup(client)
    create_registry(client)
    assert "/registry/questions" not in _menu(client.get("/dashboard").get_data(as_text=True))
    db = _db()
    db.execute("INSERT INTO questions (registry_id, guest_name, body, token_hash) SELECT id, 'Shani', 'Which colour?', 'tok' FROM registries")
    db.commit()
    menu = _menu(client.get("/dashboard").get_data(as_text=True))
    assert _on(menu) == ("Overview", "Overview") and menu.count('<span class="couple-n">1') == 2   # on the place and on the page
    assert "/registry/questions" not in _menu(client.get("/registry/items").get_data(as_text=True))


def test_the_shop_keeps_its_own_menu(client):
    signup(client)
    assert _menu(client.get("/dashboard").get_data(as_text=True)) is None    # no registry yet
    create_registry(client)
    for path in ("/", "/catalog", "/send"):
        html = client.get(path).get_data(as_text=True)
        assert _menu(html) is None and 'class="cat-bar"' in html, path


def test_the_menu_counts_what_waits(client, shop):
    guest, slug, ids = shop
    page = _post(guest, slug, [ids["Kettle"]], ["buy"]).headers["Location"].split("?")[0]
    guest.post(page + "/report", data=dict(csrf_token=get_csrf(guest.get(page).get_data(as_text=True))))
    menu = _menu(client.get("/registry/items").get_data(as_text=True))
    counted = re.findall(r'<span>([^<]+)</span> <span class="couple-n">(\d+)<', menu)
    assert counted == [("Overview", "1"), ("Thank-yous", "1")]


def test_rows_say_what_the_filters_need(client, shop):
    guest, slug, ids = shop
    _post(guest, slug, [ids["Kettle"]], ["buy"])
    html = client.get("/registry/items").get_data(as_text=True)
    state = {n: re.search(r'id="item-%d" data-find="[^"]*" data-taken="(\d)" data-left="(\d+)"' % i, html).groups() for n, i in ids.items()}
    assert state["Kettle"] == ("1", "0") and state["Towels"] == ("0", "4")


# ---------------------------------------------------------------- sign-in details
PW = "password1"   # conftest.signup


@pytest.fixture
def me(client, app_module, monkeypatch):
    signup(client)
    create_registry(client)
    sent = []
    monkeypatch.setattr(app_module.ob_mail, "configured", lambda: True)
    monkeypatch.setattr(app_module, "_mail_host_trusted", lambda: True)
    monkeypatch.setattr(app_module, "send_mail", lambda to, subj, body, **k: sent.append((to, subj, body)))
    row = _db().execute("SELECT * FROM users").fetchone()

    def post(path, **data):
        page = client.get("/account").get_data(as_text=True)
        return client.post(path, data=dict(csrf_token=get_csrf(page), **data), follow_redirects=True).get_data(as_text=True)
    return client, post, sent, row


def _user():
    return _db().execute("SELECT * FROM users ORDER BY id LIMIT 1").fetchone()


def test_name(me):
    _c, post, _sent, _row = me
    assert "Your name is saved" in post("/account/name", name="  Chana   Levy ")
    assert _user()["name"] == "Chana Levy"
    post("/account/name", name="  ")
    assert _user()["name"] == "Chana Levy"


def test_password(me, app_module):
    client, post, sent, row = me
    pw = PW
    other = app_module.app.test_client()
    page = other.get("/login").get_data(as_text=True)
    other.post("/login", data=dict(csrf_token=get_csrf(page), email=row["email"], password=PW))
    assert other.get("/dashboard").status_code == 200
    post("/account/password", current_password="wrong", password="brandnew99")
    post("/account/password", current_password=pw, password="short")
    assert _user()["pw_hash"] == row["pw_hash"] and not sent
    assert "Your password is changed" in post("/account/password", current_password=pw, password="brandnew99")
    assert client.get("/dashboard").status_code == 200 and other.get("/dashboard").status_code == 302
    assert sent[0][0] == row["email"]


def test_email_changes_only_through_the_link_and_signed_in(me, app_module):
    client, post, sent, row = me
    pw = PW
    post("/account/email", current_password="wrong", email="new@example.com")
    post("/account/email", current_password=pw, email="nope")
    post("/account/email", current_password=pw, email=row["email"])
    assert not sent
    page = post("/account/email", current_password=pw, email="New@Example.com")
    assert "We sent a link to new@example.com" in page and _user()["email"] == row["email"]
    to, _subj, body = sent[0]
    assert to == "new@example.com" and row["email"] not in body
    link = re.search(r"/account/email/\S+", body).group(0)
    stranger = app_module.app.test_client()     # the wrong person got the email: nothing they can do with it
    assert "/login" in stranger.get(link).headers["Location"] and _user()["email"] == row["email"]
    assert client.get("/account/email/nope").status_code == 302 and _user()["email"] == row["email"]
    client.get(link)
    assert _user()["email"] == "new@example.com" and _user()["new_email_hash"] == ""
    assert sent[1][0] == row["email"] and "new@example.com" not in sent[1][2]
    client.get(link)   # used up
    assert _user()["email"] == "new@example.com" and len(sent) == 2


def test_an_old_link_or_a_taken_address(me, app_module):
    client, post, sent, row = me
    pw = PW
    post("/account/email", current_password=pw, email="new@example.com")
    link = re.search(r"/account/email/\S+", sent[0][2]).group(0)
    db = _db()
    db.execute("UPDATE users SET new_email_until='2020-01-01 00:00:00'")
    db.commit()
    client.get(link)
    assert _user()["email"] == row["email"]
    db.execute("UPDATE users SET new_email_until='2099-01-01 00:00:00'")
    db.execute("INSERT INTO users (email, pw_hash, name) VALUES ('new@example.com', 'x', 'Someone')")
    db.commit()
    client.get(link)
    assert _user()["email"] == row["email"]


def test_without_outgoing_mail_it_changes_at_once(me, app_module, monkeypatch):
    _client, post, sent, row = me
    monkeypatch.setattr(app_module.ob_mail, "configured", lambda: False)
    pw = PW
    assert "From now on you sign in with new@example.com" in post("/account/email", current_password=pw, email="new@example.com")
    assert _user()["email"] == "new@example.com" and not sent
