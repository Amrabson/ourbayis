# -*- coding: utf-8 -*-
"""A guest who lost their private link (2026-12-23): /my-gifts emails it again, the "gentle reminder" carries it, and a
gift we order for the guest gets neither. Also: taking back a late report never leaves two guests holding one gift."""
import argparse
import re

import pytest

import i18n
from conftest import add_item, get_csrf
from test_transfers import _db as _open, _setup

SMTP = {"OB_SMTP_HOST": "smtp.example.com", "OB_SMTP_USER": "site@example.com", "OB_SMTP_PASS": "x"}


def esc(text):
    return text.replace("'", "&#39;")


def _db():
    db = _open()
    db.isolation_level = None
    return db


@pytest.fixture
def shop(client, app_module, monkeypatch):
    slug = _setup(client)
    add_item(client, name="Bowl", price_nis="120", url="https://example.com/bowl")
    add_item(client, name="Kettle", price_nis="200", url="https://example.com/kettle")
    for k, v in SMTP.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(app_module.ob_mail, "send_now", lambda *a, **k: None)
    return slug, {r["name"]: r["id"] for r in _db().execute("SELECT id, name FROM registry_items")}


def _give(app_module, slug, item_id, email="rivka@example.com", name="Rivka", **data):
    guest = app_module.app.test_client()
    tok = get_csrf(guest.get(f"/r/{slug}").get_data(as_text=True))
    r = guest.post(f"/r/{slug}/claim/{item_id}", data=dict(csrf_token=tok, guest_name=name, guest_email=email,
                                                         give="buy", form_key=f"{name}{item_id}", **data))
    return guest, r.location


def _basket(app_module, slug, ids, email="rivka@example.com"):
    guest = app_module.app.test_client()
    page = guest.get(f"/r/{slug}/basket?items=" + ",".join(map(str, ids))).get_data(as_text=True)
    guest.post(f"/r/{slug}/basket", data=dict(csrf_token=get_csrf(page), form_key="b1", guest_name="Rivka",
                                              guest_email=email, item=ids))


def _ask(app_module, email, lang="en", **data):
    c = app_module.app.test_client()
    page = c.get(f"/my-gifts?lang={lang}").get_data(as_text=True)
    return c.post("/my-gifts", data=dict(csrf_token=get_csrf(page), email=email, **data),
                  follow_redirects=True).get_data(as_text=True)


def _mails(subject):
    return [m for m in _db().execute("SELECT * FROM mail_outbox ORDER BY id") if m["subject"] == subject]


def _paths(body):
    return re.findall(r"https?://[^/\s]+(/[gb]/[^\s?]+)", body)


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_link_comes_by_email_and_works(app_module, shop, lang):
    slug, ids = shop
    T = {"en": i18n.T_EN, "he": i18n.T_HE}[lang]
    _give(app_module, slug, ids["Bowl"])
    page = _ask(app_module, "Rivka@Example.com", lang)
    assert esc(T["gfind_done"]) in page
    mail, = _mails(T["gfind_mail_subj"])
    assert mail["to_addr"].lower() == "rivka@example.com" and "Bowl" in mail["body"] and "{" not in mail["body"]
    path, = _paths(mail["body"])
    guest = app_module.app.test_client()          # another device: nothing in its session
    r = guest.get(path)
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    tok = get_csrf(r.get_data(as_text=True))
    guest.post(path + "/report", data=dict(csrf_token=tok))
    assert _db().execute("SELECT status FROM claims").fetchone()[0] == "reported"
    guest.post(path + "/not-yet", data=dict(csrf_token=tok))
    guest.post(path + "/cancel", data=dict(csrf_token=tok))
    assert _db().execute("SELECT status FROM claims").fetchone()[0] == "cancelled"


def test_gifts_given_together_share_one_working_link(app_module, shop):
    slug, ids = shop
    _basket(app_module, slug, [ids["Bowl"], ids["Kettle"]])
    _ask(app_module, "rivka@example.com")
    mail, = _mails(i18n.T_EN["gfind_mail_subj"])
    path, = _paths(mail["body"])
    assert path.startswith("/b/") and "Bowl and 1 more" in mail["body"]
    page = app_module.app.test_client().get(path).get_data(as_text=True)
    assert "Bowl" in page and "Kettle" in page


def test_same_answer_and_no_email_for_a_stranger_or_a_cancelled_gift(app_module, shop):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    _db().execute("UPDATE claims SET status='cancelled'")
    for who in ("nobody@example.com", "rivka@example.com"):
        assert esc(i18n.T_EN["gfind_done"]) in _ask(app_module, who)
    assert not _mails(i18n.T_EN["gfind_mail_subj"])
    assert "look like an email address" in _ask(app_module, "rivka@")


def test_one_address_is_not_flooded(app_module, shop):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    for _ in range(8):
        _db().execute("DELETE FROM rate_events WHERE bucket='guest_find'")   # as if from eight places
        assert esc(i18n.T_EN["gfind_done"]) in _ask(app_module, "rivka@example.com")
    assert len(_mails(i18n.T_EN["gfind_mail_subj"])) == 5


def test_a_signed_link_opens_only_its_own_kind_and_cannot_be_changed(app_module, shop):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    cid = _db().execute("SELECT id FROM claims").fetchone()[0]
    with app_module.app.app_context():
        tok, basket = app_module.gift_page_token(cid), app_module.gift_page_token(cid, cid)
        concierge = app_module.concierge_track_token(cid)
    c = app_module.app.test_client()
    assert c.get(f"/g/{tok}").status_code == 200
    for bad in (basket, concierge, str(cid) + tok[tok.index("."):] + "x", "2" + tok[1:], tok[:-1]):
        assert c.get(f"/g/{bad}").status_code == 404
    page = c.get(f"/g/{tok[:-1]}").get_data(as_text=True)
    assert 'href="/my-gifts"' in page                      # a link cut short: offer to send it again
    assert 'href="/my-gifts"' not in c.get("/nothing-here").get_data(as_text=True)


def test_where_the_page_is_offered_and_not_without_email(app_module, client, shop, monkeypatch):
    slug, _ = shop
    guest = app_module.app.test_client()
    for path in (f"/r/{slug}", "/find", "/concierge/find"):
        assert 'href="/my-gifts"' in guest.get(path).get_data(as_text=True), path
    assert 'href="/my-gifts"' not in client.get(f"/r/{slug}").get_data(as_text=True)   # the couple's own view
    _db().execute("UPDATE registries SET closed_at='2026-12-01 00:00:00'")
    assert 'href="/my-gifts"' in guest.get(f"/r/{slug}").get_data(as_text=True)
    monkeypatch.delenv("OB_SMTP_HOST")
    assert guest.get("/my-gifts").status_code == 404
    for path in (f"/r/{slug}", "/find", "/concierge/find", "/g/nope"):
        assert 'href="/my-gifts"' not in guest.get(path).get_data(as_text=True), path


def _remind(monkeypatch):
    import manage
    monkeypatch.setenv("OB_BASE_URL", "https://ourbayis.example")
    monkeypatch.setattr(manage, "_open", lambda migrate=True: _db())
    _db().execute("UPDATE claims SET created_at='2020-01-01 00:00:00'")
    assert manage.cmd_remind_claims(argparse.Namespace(dry_run=False)) == 0
    return [m for m in _db().execute("SELECT * FROM mail_outbox") if m["subject"].startswith("A gentle reminder")]


def test_the_reminder_opens_the_gift_itself(app_module, shop, monkeypatch):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    mail, = _remind(monkeypatch)
    path, = _paths(mail["body"])
    assert mail["body"].count("https://ourbayis.example") == 2 and "{" not in mail["body"]
    assert i18n.T_EN["mail_btn_gift_page"] in mail["body_html"]
    assert "Bowl" in app_module.app.test_client().get(path).get_data(as_text=True)


def test_a_gift_we_order_gets_no_buy_it_reminder_and_its_own_link(app_module, shop, monkeypatch):
    """Wrong before: five days after asking us to order a gift, the guest was told to say they had bought it. And "Find
    your gift" said it had emailed the link when it had sent nothing."""
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    db = _db()
    db.execute("INSERT INTO concierge_requests (status, claim_id, item_price_nis, fee_nis, guest_name, guest_email,"
               " recipient_name) SELECT 'quoted', id, 120, 35, 'Rivka', guest_email, 'x' FROM claims")
    assert _remind(monkeypatch) == []
    _ask(app_module, "rivka@example.com")
    mail, = _mails(i18n.T_EN["gfind_mail_subj"])
    assert "/o/" + app_module.concierge_track_token(1) in mail["body"] and "/g/" not in mail["body"]


# ------------------------------------------------------------------ taking back a late report
def _late_report(app_module, slug, item_id, reported_before_the_job=False):
    """Rivka's hold runs out, Leah takes the gift, then Rivka says she bought it."""
    guest, url = _give(app_module, slug, item_id)
    _db().execute("UPDATE claims SET expires_at='2020-01-01 00:00:00'"
                  + ("" if reported_before_the_job else ", status='expired'"))
    _, theirs = _give(app_module, slug, item_id, email="", name="Leah")
    assert "/g/" in theirs
    tok = get_csrf(guest.get(url).get_data(as_text=True))
    guest.post(url + "/report", data=dict(csrf_token=tok))
    return guest, url, tok


@pytest.mark.parametrize("before_the_job", [True, False])
@pytest.mark.parametrize("lang", ["en", "he"])
def test_a_gift_someone_else_took_is_not_held_twice(app_module, shop, lang, before_the_job):
    slug, ids = shop
    T = {"en": i18n.T_EN, "he": i18n.T_HE}[lang]
    _db().execute("UPDATE users SET lang=?", (lang,))
    guest, url, tok = _late_report(app_module, slug, ids["Bowl"], before_the_job)
    guest.get(f"/?lang={lang}")
    page = guest.post(url + "/not-yet", data=dict(csrf_token=tok), follow_redirects=True).get_data(as_text=True)
    assert esc(T["guest_not_yet_gone"]) in page
    rows = {r["guest_name"]: r["status"] for r in _db().execute("SELECT * FROM claims")}
    assert rows == {"Rivka": "expired", "Leah": "reserved"}
    mail = _db().execute("SELECT * FROM mail_outbox WHERE to_addr='couple@example.com' ORDER BY id DESC").fetchone()
    assert T["mail_not_yet_gone"].strip() in mail["body"]


def test_still_held_when_there_is_room_for_both(app_module, shop):
    slug, ids = shop
    _db().execute("UPDATE registry_items SET qty_wanted=2")
    guest, url, tok = _late_report(app_module, slug, ids["Bowl"])
    guest.post(url + "/not-yet", data=dict(csrf_token=tok))
    assert {r["status"] for r in _db().execute("SELECT status FROM claims")} == {"reserved"}


def test_new_strings_are_translated():
    for k in [k for k in i18n.T_EN if k.startswith("gfind_")] + ["guest_not_yet_gone", "mail_not_yet_gone"]:
        assert i18n.T_HE[k] != i18n.T_EN[k] and re.search("[א-ת]", i18n.T_HE[k]), k


def test_the_couples_own_download_does_not_open_a_guests_page(client, app_module, shop):  # noqa: F811
    """The key of the form a gift was given with is enough to be led to the guest's private page (/sent/<key>), and since migration 79 it was in
    the file a couple downloads from their account, which is to have no links of guests in it."""
    import json
    slug, ids = shop
    guest = app_module.app.test_client()
    key = "0123456789abcdef0123456789abcdef"
    guest.post(f"/r/{slug}/claim/{ids['Bowl']}", data=dict(csrf_token=get_csrf(guest.get(f"/r/{slug}").get_data(as_text=True)), form_key=key, guest_name="Rivka", guest_email="rivka@example.com"))
    assert "/g/" in app_module.app.test_client().get("/sent/" + key).get_json()["url"]      # so whoever has the key has the page
    whole = client.get("/account/export.json").get_data(as_text=True)
    claim = json.loads(whole)["claims"][0]
    assert claim["guest_name"] == "Rivka" and key not in whole
    assert not [k for k in claim if "key" in k or "token" in k or "hash" in k]
