# -*- coding: utf-8 -*-
"""Nothing the site sends by itself goes out on Shabbos or Yom Tov (2026-12-29): the weekly summary and three emails to guests
did. The daily task leaves its emails for another day, and what falls due meanwhile goes out before."""
import os
import sys
from datetime import datetime, timedelta

import pytest

from test_find_gift import _db, _give, _paths, shop  # noqa: F401 (shop is a fixture)
from test_hold_ending import _ends_in, _run as _run_endings

FRIDAY, SHABBOS, SUNDAY = (datetime(2027, 1, d, 4) for d in (1, 2, 3))   # four in the morning, when the task runs


@pytest.fixture
def at(app_module, monkeypatch):
    """Set the time in Israel."""
    return lambda when: monkeypatch.setattr(app_module, "il_now", lambda: when)


@pytest.mark.parametrize("when, rests, ahead", [
    (FRIDAY, False, 1), (SHABBOS, True, 0), (SUNDAY, False, 0),
    (datetime(2027, 1, 1, 14, 59), False, 1), (datetime(2027, 1, 1, 15), True, 1),    # candles are at four in winter
    (datetime(2027, 1, 2, 23), True, 0),
    (datetime(2027, 4, 21, 4), False, 1), (datetime(2027, 4, 22, 4), True, 0),        # Pesach, and Chol Hamoed after it
    (datetime(2027, 4, 23, 4), False, 1),                                            # Shabbos Chol Hamoed is Shabbos
    (datetime(2028, 9, 20, 4), False, 3),                                            # Rosh Hashana on Thursday, then Shabbos
    (datetime(2027, 1, 6, 4), False, 0),
])
def test_when_it_rests_and_for_how_long(app_module, at, when, rests, ahead):
    at(when)
    assert app_module.il_rest_now() is rests and app_module.il_rest_ahead() == ahead


@pytest.fixture
def daily(app_module, tmp_path, monkeypatch):
    """Run the daily task; returns the names of the jobs that ran."""
    import manage
    monkeypatch.setenv("OB_BASE_URL", "https://ourbayis.example")
    monkeypatch.setattr(manage, "_open", lambda migrate=True: _db())
    ran = []

    def run():
        ran.clear()
        assert manage.cmd_daily(None) == 0
        return ran
    for name in [n for n in dir(manage) if n.startswith("cmd_") and n != "cmd_daily"]:
        monkeypatch.setattr(manage, name, lambda args, name=name: ran.append(name[4:].replace("_", "-")))
    return run


def test_the_daily_task_sends_nothing_on_shabbos_and_still_does_the_rest(app_module, daily, at, capsys):
    mails = {"cancel-unpaid", "remind-unpaid", "remind-claims", "remind-ending", "remind-guests", "remind-dates",
             "weekly-summary", "nudge-couples", "pool-mails", "concierge-digest"}
    at(FRIDAY)
    everything = list(daily())
    assert mails < set(everything)
    at(SHABBOS)
    assert daily() == [n for n in everything if n not in mails]
    assert "weekly-summary: not on Shabbos or Yom Tov" in capsys.readouterr().out
    assert _db().execute("SELECT ok FROM job_runs WHERE name='daily'").fetchone()[0] == 1   # Setup doesn't say it stopped


def test_every_job_that_writes_to_people_is_on_the_list(app_module):
    """A new job that sends an email has to be left out on Shabbos too."""
    import inspect
    import re
    import manage
    jobs = dict(re.findall(r'\("([a-z-]+)", (cmd_\w+)', inspect.getsource(manage.cmd_daily)))
    assert len(jobs) > 12
    for name, fn in jobs.items():
        src = inspect.getsource(getattr(manage, fn))
        sends = "enqueue" in src or "OB_BASE_URL" in src or "_mail_job" in src   # (an email has links, so it needs the address)
        assert sends == (name in manage.REST_JOBS), name


def test_a_hold_that_ends_while_we_rest_is_written_about_before(app_module, shop, monkeypatch, at):  # noqa: F811
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    _ends_in(60)                                   # Friday: two days and a half to go, so Shabbos would have been its day
    at(datetime(2027, 1, 5, 4))
    assert _run_endings(monkeypatch) == []         # on a Tuesday there's time tomorrow
    at(FRIDAY)
    assert len(_run_endings(monkeypatch)) == 1


def test_a_reminder_for_shabbos_goes_on_friday(client, app_module, at):
    from test_guest_reminder import _make, _rows
    slug = _make(client, days=60)
    at(datetime(2027, 1, 5, 4))        # a Tuesday
    db = _db()
    db.execute("INSERT INTO guest_reminders (registry_id, email, lang, send_on, token_hash) SELECT id, 'dov@example.com', 'en', ?, 'x'"
               " FROM registries WHERE slug=?", ((app_module._today() + timedelta(days=1)).isoformat(), slug))
    db.execute("UPDATE registries SET event_date=?", ((app_module._today() + timedelta(days=60)).isoformat(),))
    db.commit()
    with app_module.app.test_request_context("/"):
        assert app_module.send_guest_reminders(app_module.get_db()) == (0, 0)
        at(FRIDAY)
        db.execute("UPDATE guest_reminders SET send_on=?", (SHABBOS.date().isoformat(),))
        db.commit()
        assert app_module.send_guest_reminders(app_module.get_db()) == (1, 0)
    assert _rows() == []


# ------------------------------------------------------------------ an email that had to wait (2026-12-31)
def _by_the_job(app_module, monkeypatch, job="remind-ending", to="rivka@example.com"):
    """An email one of the daily jobs writes."""
    sys.modules.pop("manage", None)      # (one kept from another test has that test's ob_mail)
    import manage
    monkeypatch.setattr(manage, "_open", lambda migrate=True: _db())
    monkeypatch.setenv("OB_BASE_URL", "https://ourbayis.example")
    for name in [n for n in dir(manage) if n.startswith("cmd_") and n not in ("cmd_daily", "cmd_send_mail")]:
        monkeypatch.setattr(manage, name, lambda args: 0)
    if job:
        monkeypatch.setattr(manage, "cmd_" + job.replace("-", "_"),
                            lambda args: app_module.ob_mail.enqueue(_db(), to, "A reminder", "About your gift.") and 0)
    return lambda: manage.cmd_daily(None)


@pytest.fixture
def post_office(app_module, shop, monkeypatch):  # noqa: F811
    """What the mail server took. It's down while `down` is in the list."""
    took, down = [], []

    def send_now(to, *a, **k):
        if down:
            raise OSError("no answer")
        took.append(to)
    monkeypatch.setattr(app_module.ob_mail, "send_now", send_now)
    monkeypatch.setattr(app_module.ob_mail, "_rest_until", 0)
    return took, down


def test_a_reminder_that_failed_on_friday_waits_until_after_shabbos(app_module, post_office, monkeypatch, at):
    """The mail server didn't answer on Friday. The daily task tries again whatever is waiting, on Shabbos too, and so does any page
    somebody opens."""
    took, down = post_office
    daily = _by_the_job(app_module, monkeypatch)
    again = lambda: _db().execute("UPDATE mail_outbox SET next_attempt_at='2000-01-01 00:00:00'")  # noqa: E731
    at(FRIDAY)
    down.append(1)
    daily()
    assert [(r["status"], r["attempts"]) for r in _db().execute("SELECT * FROM mail_outbox")] == [("queued", 1)]
    down.clear()
    app_module.ob_mail.enqueue(_db(), "dov@example.com", "Your gift", "You reserved a gift.")   # somebody did something: that one goes, any day
    monkeypatch.setattr(app_module.ob_mail, "_rest_until", 0)
    at(SHABBOS)
    again()
    _by_the_job(app_module, monkeypatch, None)()
    app_module.app.test_client().get("/").close()          # (the emails go once the page has)
    assert took == ["dov@example.com"]
    assert not app_module.ob_mail.due(_db(), resting=True) and app_module.ob_mail.due(_db())
    at(SUNDAY)
    again()
    app_module.app.test_client().get("/").close()          # (the emails go once the page has)
    assert took == ["dov@example.com", "rivka@example.com"]


def test_a_job_run_by_itself_marks_its_emails_too(app_module, post_office, monkeypatch, at):
    _by_the_job(app_module, monkeypatch, "weekly-summary")
    import manage
    at(FRIDAY)
    monkeypatch.setattr(manage, "cmd_send_mail", lambda args: 0)
    monkeypatch.setattr("sys.argv", ["manage.py", "weekly-summary"])
    with pytest.raises(SystemExit):
        manage.main()
    assert [r[0] for r in _db().execute("SELECT by_itself FROM mail_outbox")] == [1]
    app_module.ob_mail.enqueue(_db(), "dov@example.com", "Your gift", "You reserved a gift.")
    assert [r[0] for r in _db().execute("SELECT by_itself FROM mail_outbox")] == [1, 0]
