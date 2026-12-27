# -*- coding: utf-8 -*-
"""How emails leave the site (2026-12-27): after the page that queued them, by the process that answered it. The host the site
is made for runs no threads in a web app, so an email handed to one stayed in the outbox."""
import os
import smtplib
import sqlite3
import sys

import pytest

from conftest import get_csrf


def _db():
    con = sqlite3.connect(os.environ["OB_DB_PATH"], isolation_level=None)
    con.row_factory = sqlite3.Row
    return con


@pytest.fixture
def post(app_module, monkeypatch):
    """A mail server that takes everything, and a host without threads. `.sent` is who got an email, `.fail` what it answers."""
    for k, v in (("HOST", "smtp.example.com"), ("USER", "site@example.com"), ("PASS", "x")):
        monkeypatch.setenv("OB_SMTP_" + k, v)
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", "owner@example.com")

    def no_thread(self):
        raise RuntimeError("can't start new thread")
    monkeypatch.setattr("threading.Thread.start", no_thread)

    class Post:
        sent, fail, tried = [], {}, []
    Post.sent, Post.fail, Post.tried = [], {}, []

    def send_now(to, subject, body, **kw):
        Post.tried.append(to)
        if Post.fail.get(to) or Post.fail.get("*"):
            raise Post.fail.get(to) or Post.fail["*"]
        Post.sent.append(to)
    monkeypatch.setattr(app_module.ob_mail, "send_now", send_now)
    return Post


def _contact(client, name="Rivka"):
    tok = get_csrf(client.get("/contact").get_data(as_text=True))
    return client.post("/contact", data=dict(csrf_token=tok, name=name, email="rivka@example.com", body="A question"))


def _wait_over():
    _db().execute("UPDATE mail_outbox SET next_attempt_at=datetime('now', '-1 minute')")


def test_an_email_goes_out_after_the_page_and_without_a_thread(client, post):
    resp = _contact(client)
    assert resp.status_code == 302 and post.sent == []          # the visitor has the answer before the mail server is asked
    resp.close()
    assert post.sent == ["owner@example.com"]
    assert _db().execute("SELECT status FROM mail_outbox").fetchone()[0] == "sent"
    client.get("/contact").close()
    assert post.sent == ["owner@example.com"]                    # once


def test_what_failed_goes_with_a_later_page_when_its_time_comes(client, app_module, post, monkeypatch):
    post.fail["*"] = smtplib.SMTPServerDisconnected("bye")
    _contact(client).close()
    post.fail.clear()
    monkeypatch.setattr(app_module.ob_mail, "_rest_until", 0.0)
    client.get("/contact").close()
    assert post.sent == []                                       # a minute's wait after the first try
    _wait_over()
    client.get("/static/app.js").close()
    assert post.sent == []                                       # a page's file isn't held up for it
    client.get("/contact").close()
    assert post.sent == ["owner@example.com"]


def test_a_mail_server_that_is_down_is_asked_once_and_left_alone_for_a_minute(client, app_module, post, monkeypatch):
    with app_module.app.app_context():
        for i in range(4):
            app_module.ob_mail.enqueue(app_module.get_db(), "g%d@example.com" % i, "s", "b")
    post.fail["*"] = TimeoutError()
    client.get("/contact").close()
    client.get("/contact").close()
    assert len(post.tried) == 1
    monkeypatch.setattr(app_module.ob_mail, "_rest_until", 0.0)
    post.fail.clear()
    client.get("/contact").close()
    assert sorted(post.sent) == ["g0@example.com", "g1@example.com", "g2@example.com"]   # g3 was tried, and waits its minute


def test_one_refused_address_does_not_hold_up_the_others(client, app_module, post):
    with app_module.app.app_context():
        for who in ("a@example.com", "nobody@example.com", "z@example.com"):
            app_module.ob_mail.enqueue(app_module.get_db(), who, "s", "b")
    post.fail["nobody@example.com"] = smtplib.SMTPRecipientsRefused({"nobody@example.com": (550, b"no such user")})
    client.get("/contact").close()
    assert post.sent == ["z@example.com", "a@example.com"]       # the newest first: someone may be waiting for it


@pytest.mark.parametrize("error, given_up", [
    (smtplib.SMTPAuthenticationError(535, b"no"), False),                       # every email's trouble: kept for three days
    (smtplib.SMTPDataError(550, b"5.4.5 Daily user sending limit exceeded"), False),
    (smtplib.SMTPDataError(554, b"looks like spam"), True)])                    # this one's
def test_a_day_without_a_mail_server_loses_nothing(app_module, post, error, given_up):
    mail = app_module.ob_mail
    with app_module.app.app_context():
        db = app_module.get_db()
        rid = mail.enqueue(db, "guest@example.com", "s", "b")
        post.fail["*"] = error
        for _ in range(mail.MAX_ATTEMPTS + 2):
            _wait_over()
            mail.attempt(db, rid)
        assert db.execute("SELECT status FROM mail_outbox").fetchone()[0] == ("failed" if given_up else "queued")
        if not given_up:
            hours = db.execute("SELECT (julianday(next_attempt_at) - julianday('now')) * 24 FROM mail_outbox").fetchone()[0]
            assert 1.5 < hours <= 2.1
            db.execute("UPDATE mail_outbox SET created_at=datetime('now', '-4 days')")
            _wait_over()
            mail.attempt(db, rid)
            assert db.execute("SELECT status FROM mail_outbox").fetchone()[0] == "failed"


def test_a_command_sends_what_it_queued(app_module, post, monkeypatch, capsys):
    sys.modules.pop("manage", None)      # one from an earlier test holds that test's ob_mail
    import manage

    def remind(args):
        app_module.ob_mail.enqueue(manage._open(), "guest@example.com", "s", "b")
    monkeypatch.setattr(manage, "cmd_remind_ending", remind)
    monkeypatch.setattr(sys, "argv", ["manage.py", "remind-ending"])
    with pytest.raises(SystemExit) as end:
        manage.main()
    assert end.value.code == 0 and post.sent == ["guest@example.com"]
    monkeypatch.setattr(app_module.ob_mail, "queued", 0)
    app_module.ob_mail.enqueue(manage._open(), "later@example.com", "s", "b")
    monkeypatch.setattr(app_module.ob_mail, "queued", 0)          # somebody else's: `stats` doesn't send it
    monkeypatch.setattr(sys, "argv", ["manage.py", "stats"])
    with pytest.raises(SystemExit):
        manage.main()
    assert post.sent == ["guest@example.com"]


def test_an_email_carries_a_date_and_an_id_and_asks_for_no_automatic_reply(app_module):
    msg = app_module.ob_mail.build_message("site@ourbayis.com", "guest@example.com", "שלום", "גוף")
    assert msg["Date"] and msg["Message-ID"].endswith("@ourbayis.com>") and msg["Auto-Submitted"] == "auto-generated"
    assert "localhost" in app_module.ob_mail.build_message("apikey", "g@example.com", "s", "b")["Message-ID"]


def test_the_owner_sees_that_emails_are_stuck(client, app_module, post, monkeypatch):
    with app_module.app.test_request_context():
        db = app_module.get_db()
        row = lambda: next(r for r in app_module.setup_rows(db) if r["t"] == "Sending emails")  # noqa: E731
        assert row()["ok"]
        rid = app_module.ob_mail.enqueue(db, "guest@example.com", "s", "b")
        db.execute("UPDATE mail_outbox SET created_at=datetime('now', '-3 hours')")
        assert row()["ok"]                                       # nobody opened a page since: not a fault
        post.fail["*"] = smtplib.SMTPAuthenticationError(535, b"no")
        app_module.ob_mail.attempt(db, rid)
        assert not row()["ok"] and "One email has waited" in row()["b"] and "password" in row()["b"]
        monkeypatch.delenv("OB_SMTP_HOST")
        assert "until this is set up" in row()["b"]
