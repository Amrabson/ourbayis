# -*- coding: utf-8 -*-
"""Somebody with several registries (parents, a chessed organisation) has one of them active, and a page of another one stays open in
a second tab. What is done on a page goes to the registry it was opened for, and an email opens the one it's about (user_registry,
couple_url)."""
import re
from datetime import datetime, timedelta, timezone

import pytest

from conftest import add_item, create_registry, get_csrf, get_form_key, signup
from test_multi_registry import _another, _csrf, _db, _rid, _switch, _two
from test_two_phones import fields


def text(r):
    return r.get_data(as_text=True)


def rows(sql, *a):
    return [dict(r) for r in _db().execute(sql, a)]


def slug(rid):
    return rows("SELECT slug FROM registries WHERE id=?", rid)[0]["slug"]


@pytest.fixture
def two(client):
    """(first, baby), the first one active."""
    a, b = _two(client)
    _switch(client, a)
    return a, b


def reserve(app, rid, name="Shira"):
    guest = app.test_client()
    page = text(guest.get("/r/" + slug(rid)))
    item = rows("SELECT id FROM registry_items WHERE registry_id=? ORDER BY id DESC", rid)[0]["id"]
    guest.post("/r/%s/claim/%d" % (slug(rid), item), data=dict(
        csrf_token=get_csrf(page), form_key=get_form_key(page), guest_name=name, guest_email="shira@example.com", qty="1"))


def mails():
    return rows("SELECT * FROM mail_outbox ORDER BY id")


# ---- a page left open in another tab

def test_settings_are_saved_on_the_registry_the_page_was_for(client, two):
    a, b = two
    page = fields(text(client.get("/registry/edit")))
    _switch(client, b)
    r = client.post("/registry/edit", data=dict(page, delivery_note="Rashi 5, Bnei Brak"), follow_redirects=True)
    assert {r["id"]: r["delivery_note"] for r in rows("SELECT * FROM registries")} == {a: "Rashi 5, Bnei Brak", b: ""}
    assert "changed on another phone" not in text(r) and "First Home" in text(r)   # and that one is shown after it


def test_every_button_goes_to_its_own_registry(client, two):
    a, b = two
    add_item(client, name="Kettle")
    old = _csrf(client)
    _switch(client, b)
    client.post("/registry/items/add", data=dict(csrf_token=old, name="Lamp", price_nis="90", url="https://example.com/x"))
    assert {r["registry_id"] for r in rows("SELECT * FROM registry_items")} == {a}
    _switch(client, b)
    client.post("/registry/close", data=dict(csrf_token=old))
    assert [r["id"] for r in rows("SELECT * FROM registries WHERE closed_at IS NOT NULL")] == [a]


def test_a_registry_started_in_another_tab(client):
    """With one registry the page already says which: "Start another registry" in a second tab makes the new one active."""
    signup(client)
    create_registry(client, title="First Home")
    page = fields(text(client.get("/registry/edit")))
    _another(client, "Baby Registry")
    client.post("/registry/edit", data=dict(page, message="Thank you"))
    assert {r["title"]: r["message"] for r in rows("SELECT * FROM registries")} == {"First Home": "Thank you", "Baby Registry": ""}


def test_a_gifts_own_page_opens_from_the_other_tab(client, two):
    a, b = two
    add_item(client, name="Kettle")
    url = "/registry/items/%d/edit" % rows("SELECT id FROM registry_items")[0]["id"]
    _switch(client, b)
    r = client.get(url)
    assert r.status_code == 200 and "Kettle" in text(r)
    client.post(url, data=dict(fields(text(r)), note="white"))
    assert rows("SELECT note FROM registry_items")[0]["note"] == "white"
    # switching while on it doesn't lead back to it
    r = _switch(client, b, next=url)
    assert r.headers["Location"].endswith("/dashboard") and "Baby Registry" in text(client.get("/dashboard"))


def test_a_page_of_a_registry_that_is_not_theirs_any_more(app):
    """A helper who was taken off, with a page of it still open: nothing may land on their own registry instead."""
    owner, helper = app.test_client(), app.test_client()
    signup(owner, "owner@x.com")
    create_registry(owner, title="Helped")
    signup(helper, "helper@x.com")
    create_registry(helper, title="Own")
    r = owner.post("/registry/people/invite", data=dict(csrf_token=_csrf(owner)), follow_redirects=True)
    link = re.search(r"/join/[\w-]+", text(r)).group(0)
    helper.post(link, data=dict(csrf_token=get_csrf(text(helper.get(link)))))
    page = fields(text(helper.get("/registry/edit")))
    assert page["title"] == "Helped"
    them = rows("SELECT id FROM users WHERE email='helper@x.com'")[0]["id"]
    owner.post("/registry/people/%d/remove" % them, data=dict(csrf_token=_csrf(owner)))
    r = helper.post("/registry/edit", data=dict(page, message="Thank you"))
    assert r.status_code == 400 and "Nothing was saved" in text(r)
    assert {r["message"] for r in rows("SELECT * FROM registries")} == {""}
    assert helper.post("/logout", data=dict(csrf_token=page["csrf_token"])).status_code == 302


def test_a_strangers_registry_in_the_token(app):
    """The number in the token is only a hint: it opens nothing."""
    one, other = app.test_client(), app.test_client()
    signup(one, "one@x.com")
    create_registry(one, title="One")
    signup(other, "other@x.com")
    create_registry(other, title="Other")
    token = _csrf(other).split(".")[0]
    for rid in (_rid("One"), 999, "x", "9" * 30, "²"):
        other.post("/registry/close", data=dict(csrf_token="%s.%s" % (token, rid)))
        assert not rows("SELECT 1 FROM registries WHERE title='One' AND closed_at IS NOT NULL")
    assert other.post("/registry/close", data=dict(csrf_token="x" + _csrf(other))).status_code == 400


def test_a_guest_page_leaves_the_active_one_alone(app, client, two):
    """A gift given from an old tab, by somebody who has registries too, isn't about theirs."""
    a, b = two
    guest_of = app.test_client()
    signup(guest_of, "other@x.com")
    create_registry(guest_of, title="Cousins")
    add_item(guest_of, name="Lamp")
    page = text(client.get("/r/" + slug(_rid("Cousins"))))
    _switch(client, b)
    item = rows("SELECT id FROM registry_items")[0]["id"]
    client.post("/r/%s/claim/%d" % (slug(_rid("Cousins")), item), data=dict(
        csrf_token=get_csrf(page), form_key=get_form_key(page), guest_name="Shira", qty="1"))
    assert rows("SELECT guest_name FROM claims") == [{"guest_name": "Shira"}]
    assert re.search(r'aria-current="true">\s*<strong[^>]*>Baby Registry', text(client.get("/dashboard")))


# ---- which one is this?

def test_every_page_says_which_registry_it_is(client, two):
    """Two titles that are the same ("Our new home", the ready one) are told apart by the names."""
    a, b = two
    add_item(client, name="Kettle")
    for url in ("/dashboard", "/registry/items", "/registry/edit", "/registry/share", "/registry/items/1/edit"):
        page = text(client.get(url))
        bar = re.search(r'<div class="wrap couple-reg">.*?<summary>(.*?)</summary>', page, re.S).group(1)
        assert "First Home" in bar and "Sarah &amp; Dovid" in bar and "Your registries" in bar, url
    assert re.search(r"<bdi>First Home</bdi>: <span data-reg-n>1<", text(client.get("/catalog")))
    he = text(client.get("/registry/items?lang=he"))
    assert "הרשימות שלכם" in he and "Your registries" not in he


def test_with_one_registry_nothing_is_added(client):
    signup(client)
    create_registry(client)
    add_item(client)
    assert "couple-reg" not in text(client.get("/registry/items")) and "On your registry:" in text(client.get("/catalog"))


# ---- the next time they log in

def log_in(app, email="a@b.com"):
    new = app.test_client()
    new.post("/login", data=dict(csrf_token=get_csrf(text(new.get("/login"))), email=email, password="password1"))
    return new


def shown(client):
    return re.search(r'aria-current="true">\s*<strong[^>]*>([^<]*)', text(client.get("/dashboard"))).group(1)


def test_the_one_used_last_opens(app, client, two):
    a, b = two
    _switch(client, b)
    assert shown(log_in(app)) == "Baby Registry"
    _switch(client, a)
    assert shown(log_in(app)) == "First Home"


def test_an_open_one_before_a_closed_one(app, client, two):
    """From before it was remembered: the wedding is over, the baby registry is the one they come for."""
    client.post("/registry/close", data=dict(csrf_token=_csrf(client)))
    db = _db()
    db.execute("UPDATE users SET last_reg=0")
    db.commit()
    assert shown(log_in(app)) == "Baby Registry"


# ---- the emails

def test_the_email_about_a_gift_opens_its_registry(app, client, two):
    a, b = two
    _switch(client, b)
    add_item(client, name="Crib")
    _switch(client, a)
    reserve(app, b)
    mail = [m for m in mails() if "Crib" in m["body"] and m["to_addr"] == "a@b.com"][0]
    link = re.search(r"/dashboard\?\S*rid=%d\S*" % b, mail["body"]).group(0)
    assert link in mail["body_html"].replace("&amp;", "&")
    r = client.get(link)
    assert r.headers["Location"].endswith("/dashboard")   # the address stays clean, so switching from there works
    assert "Crib" in text(client.get("/dashboard"))


def test_it_does_after_logging_in_too(app, client, two):
    a, b = two
    new = app.test_client()
    r = new.get("/registry/edit?rid=%d&lang=he" % b)
    page = text(new.get(r.headers["Location"]))
    r = new.post(r.headers["Location"], data=dict(csrf_token=get_csrf(page), email="a@b.com", password="password1"), follow_redirects=True)
    assert r.request.path == "/registry/edit" and 'value="Baby Registry"' in text(r) and 'dir="rtl"' in text(r)


def test_one_registry_has_plain_links(app, client):
    signup(client)
    create_registry(client)
    add_item(client, name="Crib")
    reserve(app, 1)
    assert mails() and not any("rid=" in m["body"] for m in mails())


def test_a_link_to_a_registry_of_another_account(app, client, two):
    """Husband and wife with an account each, on one computer: say so, don't show the wrong registry as if it were the one."""
    other = app.test_client()
    signup(other, "other@x.com")
    create_registry(other, title="Cousins")
    for lang, words in (("en", "this account doesn&#39;t manage"), ("he", "שהחשבון הזה לא מנהל")):
        page = text(other.get("/dashboard?rid=%d&lang=%s" % (two[0], lang), follow_redirects=True))
        assert words in page and "First Home" not in page
    assert other.get("/dashboard?rid=abc", follow_redirects=True).status_code == 200


def test_the_weekly_summary_has_a_way_to_each(app, app_module, client, two):
    a, b = two
    for rid, gift in ((a, "Kettle"), (b, "Crib")):
        _switch(client, rid)
        add_item(client, name=gift)
        reserve(app, rid)
    with app_module.app.test_request_context(base_url="https://x.test"):
        db = app_module.get_db()
        user = db.execute("SELECT * FROM users").fetchone()
        regs = db.execute("SELECT * FROM registries ORDER BY id").fetchall()
        now = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=1)
        for lang in ("en", "he"):
            _subj, body, html = app_module.digest_mail(db, dict(user, lang=lang), regs, now)
            for rid in (a, b):
                assert re.search(r"/dashboard\?\S*rid=%d\b" % rid, body), body
                assert re.search(r'href="[^"]*/dashboard\?[^"]*rid=%d\b' % rid, html)
            assert "First Home" in html and "Baby Registry" in html
        same = [dict(r, title="Our new home", title_he="") for r in regs]
        _subj, body, _html = app_module.digest_mail(db, user, same, now)
        assert "Open “Our new home (Sarah & Dovid)”" in body and "Open “Our new home (Dov & Chana)”" in body
        # one of them only: the usual two links, to that one
        _subj, body, html = app_module.digest_mail(db, user, regs[1:], now)
        assert re.search(r"/dashboard\?rid=%d\b" % b, body) and re.search(r"/dashboard/thanks\?rid=%d\b" % b, body)


def test_from_their_own_registry_page_back_to_its_overview(client, two):
    """"Back to your dashboard" on the guest page of the one that isn't active."""
    a, b = two
    assert "/dashboard?rid=%d" % b in text(client.get("/r/" + slug(b)))
    assert "rid=" not in text(client.get("/r/" + slug(a)))


def test_switching_on_one_phone_leaves_the_other_where_it_was(app, client, two):
    """The one used last opens after logging in, and that's all it does. (Run 4 of 2026-12-29 kept it for the account, and a browser that
    had never switched followed it: she opened the baby registry on her phone, and his next page was the baby registry too.)"""
    a, b = two

    def login():
        c = app.test_client()
        c.post("/login", data=dict(csrf_token=get_csrf(text(c.get("/login"))), email="a@b.com", password="password1"))
        return c

    title = lambda c: re.search(r'<h1 class="dash-title"[^>]*>([^<]+)', text(c.get("/dashboard"))).group(1)  # noqa: E731
    his, hers = login(), login()
    assert title(his) == title(hers) == "First Home"
    _switch(hers, b)
    assert title(hers) == "Baby Registry" and title(his) == "First Home"
    assert title(login()) == "Baby Registry"
    _switch(his, a)                        # already the one on his screen, and now the one used last
    assert title(login()) == "First Home" and title(hers) == "Baby Registry"
