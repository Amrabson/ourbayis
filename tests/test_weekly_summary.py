# -*- coding: utf-8 -*-
"""The weekly summary email (2026-11-03): once a week, only when there's something new or waiting,
to the owner and to helpers who turned on the gift emails; off from the account page or the email."""
import os
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone

from conftest import add_item, create_registry, get_csrf, signup


def _db():
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


def _run(app_module, when=None):
    with app_module.app.test_request_context("/"):
        return app_module.send_digests(app_module.get_db(), now=when)


def _mails():
    return _db().execute("SELECT * FROM mail_outbox WHERE subject LIKE '%week%' OR subject LIKE '%השבוע%'"
                         " ORDER BY id").fetchall()


def _gift(status="reported", thanked=0, name="Aunt Miriam"):
    db = _db()
    rid = db.execute("SELECT id FROM registries").fetchone()["id"]
    db.execute("INSERT INTO claims (registry_id, guest_name, kind, status, thanked) VALUES (?,?,?,?,?)",
               (rid, name, "cash", status, thanked))
    db.commit()


def test_summary_says_what_is_new_and_waiting_once_a_week(client, app_module):
    signup(client)
    create_registry(client)
    assert _run(app_module) == 0          # nothing to say: no email
    _gift("reported")
    db = _db()
    db.execute("INSERT INTO brachos (registry_id, guest_name, message) SELECT id, 'Dov', 'Mazel tov' FROM registries")
    db.commit()

    assert _run(app_module) == 1
    m = _mails()[-1]
    assert m["to_addr"] == "a@b.com" and m["subject"] == "Your week — Our Home"
    for line in ("1 new gift was reserved or sent.", "A guest left you a bracha.",
                 "1 gift is on its way: confirm it when it arrives.", "1 thank-you note is waiting to be written."):
        assert "• " + line in m["body"]
    assert "/dashboard/thanks" in m["body"] and "/digest/off/" in m["body"]

    assert _run(app_module) == 0          # not twice in a week
    later = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=7)
    assert _run(app_module, later) == 1   # a week on, the gift is still waiting
    body = _mails()[-1]["body"]
    assert "new gift" not in body and "bracha" not in body and "1 thank-you note is waiting to be written." in body


def test_close_to_the_day_it_points_at_budget_gaps(client, app_module):
    signup(client)
    create_registry(client)
    add_item(client, name="Towels", price_nis="80")
    db = _db()
    db.execute("UPDATE registries SET event_date=?", ((date.today() + timedelta(days=20)).isoformat(),))
    db.commit()
    assert _run(app_module) == 1
    body = _mails()[-1]["body"]
    assert "20 days to go!" in body and "₪200–500" in body and "nothing left to choose" in body


def test_turning_it_off_from_the_account_and_from_the_email(client, app, app_module):
    signup(client)
    create_registry(client)
    _gift("received")
    page = client.get("/account").get_data(as_text=True)
    assert "Weekly summary email" in page and "Turn off" in page
    client.post("/account/digest", data=dict(csrf_token=get_csrf(page), digest="0"))
    assert _run(app_module) == 0
    page = client.get("/account").get_data(as_text=True)
    client.post("/account/digest", data=dict(csrf_token=get_csrf(page), digest="1"))
    assert _run(app_module) == 1

    link = re.search(r"/digest/off/\S+", _mails()[-1]["body"]).group(0)
    anon = app.test_client()
    page = anon.get(link).get_data(as_text=True)    # opening the link changes nothing
    assert "Stop the weekly summary?" in page
    assert _db().execute("SELECT digest FROM users").fetchone()["digest"] == 1
    anon.post(link, data=dict(csrf_token=get_csrf(page)))
    assert _db().execute("SELECT digest FROM users").fetchone()["digest"] == 0
    assert "The weekly summary is off" in anon.get(link).get_data(as_text=True)
    assert anon.get("/digest/off/not-a-real-token").status_code == 404


def test_helpers_get_it_only_with_gift_emails_on_and_in_their_language(client, app, app_module):
    signup(client)
    create_registry(client)
    _gift("received")
    helper = app.test_client()
    signup(helper, email="h@b.com", name="Yosef")
    db = _db()
    hid = db.execute("SELECT id FROM users WHERE email='h@b.com'").fetchone()["id"]
    db.execute("INSERT INTO registry_members (registry_id, user_id) SELECT id, ? FROM registries", (hid,))
    db.execute("UPDATE users SET lang='he' WHERE id=?", (hid,))
    db.commit()
    assert _run(app_module) == 1                      # the owner only
    db.execute("UPDATE registry_members SET notify=1")
    db.execute("UPDATE users SET digest_at=NULL")
    db.commit()
    assert _run(app_module) == 2
    he = [m for m in _mails() if m["to_addr"] == "h@b.com"][0]
    assert he["subject"].startswith("השבוע שלכם") and "נשאר לכתוב מכתב תודה אחד." in he["body"]


def test_manage_command_queues_with_full_links(client, app_module, monkeypatch):
    signup(client)
    create_registry(client)
    _gift("received")
    monkeypatch.setenv("OB_BASE_URL", "https://ourbayis.example")
    sys.modules.pop("manage", None)
    import manage
    assert manage.cmd_weekly_summary(None) == 0
    body = _mails()[-1]["body"]
    assert "https://ourbayis.example/dashboard" in body and "https://ourbayis.example/digest/off/" in body


# ------------------------------------------------------------------ "Unsubscribe" beside our name in Gmail (2026-12-29)
def _headers(app_module, monkeypatch, row):
    """The headers of an email from the outbox, as the mail server gets them."""
    import email
    monkeypatch.setenv("OB_SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("OB_SMTP_USER", "site@example.com")
    monkeypatch.setenv("OB_SMTP_PASS", "x")
    raw = []

    class FakeSMTP:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self): pass
        def login(self, *a): pass
        def send_message(self, msg): raw.append(msg.as_bytes())

    monkeypatch.setattr(app_module.ob_mail.smtplib, "SMTP", FakeSMTP)
    db = _db()
    db.execute("UPDATE mail_outbox SET next_attempt_at='2000-01-01 00:00:00'")
    db.commit()
    app_module.ob_mail.attempt(db, row["id"])
    return email.message_from_bytes(raw[-1])


def test_one_press_in_the_mail_program_stops_the_summary(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "BASE_URL", "https://ourbayis.example")
    signup(client)
    create_registry(client)
    _gift("reported")
    assert _run(app_module) == 1
    row = _mails()[-1]
    head = _headers(app_module, monkeypatch, row)
    link = re.fullmatch(r"<(https://ourbayis\.example/digest/off/[^\s>]+)>", head["List-Unsubscribe"]).group(1)   # whole, not folded
    assert link in row["body"] and head["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    # Gmail's own server presses it: no cookies, no page opened before, no form token
    path, gmail = link.split("ourbayis.example")[1], app_module.app.test_client()
    assert gmail.post(path, data={"nothing": "1"}).status_code == 400 and _db().execute("SELECT digest FROM users").fetchone()[0] == 1
    assert gmail.post(path, data={"List-Unsubscribe": "One-Click"}).status_code == 200
    assert _db().execute("SELECT digest FROM users").fetchone()[0] == 0
    # it's for that address only: anywhere else a form needs its token as before
    assert gmail.post("/contact", data={"List-Unsubscribe": "One-Click", "body": "x"}).status_code == 400
    assert gmail.post(path + "x", data={"List-Unsubscribe": "One-Click"}).status_code == 404


def test_an_email_someone_waits_for_has_no_unsubscribe(client, app_module, monkeypatch):
    page = client.get("/contact").get_data(as_text=True)
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", "owner@example.com")
    client.post("/contact", data=dict(csrf_token=get_csrf(page), name="Rivka", email="rivka@example.com", body="Hello there"))
    row = _db().execute("SELECT * FROM mail_outbox ORDER BY id DESC").fetchone()
    assert _headers(app_module, monkeypatch, row)["List-Unsubscribe"] is None


# ------------------------------------------------------------------ the same email every Sunday (2026-12-31)
def _weeks(app_module, n, start=1):
    """The summary of each week from now: which of them came."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    return [_run(app_module, now + timedelta(days=7 * w)) for w in range(start, start + n)]


def test_what_only_waits_is_not_said_every_week_for_ever(client, app_module):
    """A couple who ticked nothing after the simcha got "Here's what's new" every Sunday, word for word, for as long as we looked."""
    signup(client)
    create_registry(client)
    _gift("reported")
    assert _weeks(app_module, 1, 0) == [1]                 # new
    came = _weeks(app_module, 30)
    assert came[:9] == [1, 0, 0, 0, 1, 0, 0, 0, 1]         # a week later it's still waiting, then once in four weeks
    assert not any(came[9:])                               # and three months after the last thing came in, no more
    first, later = _mails()[0]["body"], _mails()[1]["body"]
    assert "Here's what's new on your registry this week." in first
    assert "Nothing new on your registry this week, but this is still waiting:" in later and "what's new" not in later


def test_something_new_comes_the_same_week(client, app_module):
    signup(client)
    create_registry(client)
    _gift("reported")
    assert _weeks(app_module, 3, 0) == [1, 1, 0]
    _gift("reported", name="Uncle Dov")
    db = _db()
    db.execute("UPDATE claims SET created_at=datetime('now', '+20 days') WHERE guest_name='Uncle Dov'")
    db.commit()
    assert _weeks(app_module, 1, 3) == [1] and "1 new gift was reserved or sent." in _mails()[-1]["body"]
    db.execute("UPDATE claims SET status='received', thanked=1 WHERE guest_name='Uncle Dov'")
    db.commit()
    assert _weeks(app_module, 1, 4) == [1]                 # one thing less is waiting: it says something else than the last one
    assert _weeks(app_module, 1, 5) == [0]


def test_budgets_are_for_a_registry_guests_can_open(client, app_module):
    signup(client)
    create_registry(client)
    add_item(client, name="Towels", price_nis="80")
    db = _db()
    for change in ("visibility='draft'", "visibility='public', closed_at='2026-12-01 10:00:00'"):
        db.execute("UPDATE registries SET event_date=?, " + change, ((date.today() + timedelta(days=20)).isoformat(),))
        db.commit()
        assert _run(app_module) == 0
    db.execute("UPDATE registries SET closed_at=NULL")
    db.commit()
    assert _run(app_module) == 1 and "20 days to go! Nothing new" in _mails()[-1]["body"]


def test_it_says_how_often_it_comes_in_both_languages(client, app_module):
    import i18n
    signup(client)
    create_registry(client)
    for lang, month in (("en", "once a month"), ("he", "פעם בחודש")):
        assert month in client.get("/account?lang=" + lang).get_data(as_text=True)
        assert month in {"en": i18n.T_EN, "he": i18n.T_HE}[lang]["digest_off"]


def test_two_registries_with_nothing_new(client, app_module):
    from test_multi_registry import _another
    signup(client)
    create_registry(client)
    _gift("reported")
    _another(client, "Baby Registry")
    db = _db()
    db.execute("INSERT INTO claims (registry_id, guest_name, kind, status, thanked, created_at) SELECT MAX(id), 'Dov', 'cash', 'reported', 0,"
               " datetime('now', '-8 days') FROM registries")
    db.commit()
    assert _weeks(app_module, 2, 0) == [1, 1]
    first, later = _mails()
    assert first["subject"] == "Your week — news on 2 registries" and later["subject"] == "Your week — 2 registries"
    assert "Nothing new on your registries this week, but this is still waiting:" in later["body"]
    assert _weeks(app_module, 1, 2) == [0]
