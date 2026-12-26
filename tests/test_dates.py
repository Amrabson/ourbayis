# -*- coding: utf-8 -*-
"""Remember a simcha (2026-12-26): /remember, the page of someone's own dates, the emails; and the owner's Setup page."""
import re
from datetime import date, timedelta

import ob_hebcal
import pytest
from test_p1 import admin_login, get_csrf
from test_p2 import _db


def _run(sql, *args):
    db = _db()
    try:
        return db.execute(sql, args).fetchall()
    finally:
        db.commit()
        db.close()


def _html(c, url):
    return c.get(url).get_data(as_text=True)


def _ask(c, **kw):
    d = dict(csrf_token=get_csrf(_html(c, "/remember")), who="Chana and Moshe", kind="wedding", email="Dovid@example.com",
             on_date=(date.today() + timedelta(days=90)).isoformat())
    return c.post("/remember", data=dict(d, **kw))


def _mine(m, email="dovid@example.com"):
    with m.app.test_request_context("/"):
        return "/remember/" + m._dates_token(email)


def _send(m, day):
    with m.app.test_request_context("/", base_url="https://example.org"):
        db = m.get_db()
        return m.send_simcha_dates(db, day)


def _weekday(m, d):
    while m.il_rest_day(d):
        d += timedelta(days=1)
    return d


def test_nothing_is_sent_until_the_person_says_yes(client, app_module):
    m, c = app_module, client
    assert _ask(c).headers["Location"].endswith("?sent=1")
    mail = _run("SELECT * FROM mail_outbox")[0]
    assert mail["to_addr"] == "dovid@example.com" and "Chana" not in mail["body"] and "Chana" not in (mail["body_html"] or "")
    when = _weekday(m, date.today() + timedelta(days=75))
    assert _send(m, when) == 0
    url = _mine(m)
    assert url in mail["body"]
    page = _html(c, url)
    assert "Shall we remind you?" in page and "Chana and Moshe" in page
    c.post(url, data=dict(csrf_token=get_csrf(page), do="yes"))
    assert _send(m, date.today()) == 0 and _send(m, when) == 1 and _send(m, when) == 0
    mail = _run("SELECT * FROM mail_outbox ORDER BY id DESC LIMIT 1")[0]
    assert "Chana and Moshe" in mail["body"] and "/send/for/wedding" in mail["body"] and url in mail["body"]
    assert not _run("SELECT 1 FROM simcha_dates")                      # a single date isn't kept


def test_a_yearly_date_comes_back_on_its_hebrew_date(client, app_module):
    m = app_module
    _ask(client, kind="anniversary", on_date="2019-03-05")             # 28 Adar I 5779
    _run("UPDATE simcha_dates SET confirmed=1")
    row = _run("SELECT * FROM simcha_dates")[0]
    first = date.fromisoformat(row["next_on"])
    assert first >= date.today() and ob_hebcal.to_hebrew(first)[2] == 28
    assert _send(m, _weekday(m, date.fromisoformat(row["send_on"]))) == 1
    row = _run("SELECT * FROM simcha_dates")[0]
    again = date.fromisoformat(row["next_on"])
    assert 340 < (again - first).days < 400 and ob_hebcal.to_hebrew(again)[0] == ob_hebcal.to_hebrew(first)[0] + 1


def test_the_thirtieth_falls_back_when_the_month_is_short(app_module):
    first = ob_hebcal.from_hebrew(5785, 8, 30)                          # 30 Cheshvan, not there every year
    day = first
    for _ in range(6):
        day = app_module._date_next(first, 1, day + timedelta(days=30))
        assert ob_hebcal.to_hebrew(day)[1] == 8 and ob_hebcal.to_hebrew(day)[2] in (29, 30)


@pytest.mark.parametrize("kw,says", [(dict(on_date="2020-01-01"), "has passed"), (dict(who=" "), "a name and a date"), (dict(email="x"), "email"),
                                     (dict(on_date="soon"), "a name and a date"), (dict(on_date=(date.today() + timedelta(days=2)).isoformat()), "less than 5 days")])
def test_what_it_cannot_use(client, kw, says):
    r = _ask(client, **kw)
    assert r.status_code == 400 and says in r.get_data(as_text=True)
    assert not _run("SELECT 1 FROM simcha_dates")


def test_the_page_of_your_own_dates(client, app_module):
    m, url = app_module, _mine(app_module)
    _ask(client, email="other@example.com")
    tok = get_csrf(_html(client, url))
    d = dict(csrf_token=tok, who="Zaidy", kind="birthday", on_date="1950-05-05")
    client.post(url, data=d)
    client.post(url, data=d)                                            # the same one twice
    rows = _run("SELECT * FROM simcha_dates WHERE email='dovid@example.com'")
    assert len(rows) == 1 and rows[0]["confirmed"] == 1 and rows[0]["yearly"] == 1
    other = _run("SELECT id FROM simcha_dates WHERE email='other@example.com'")[0]["id"]
    client.post(url, data=dict(csrf_token=tok, do="off", id=other))     # not theirs to take off
    assert len(_run("SELECT 1 FROM simcha_dates")) == 2
    client.post(url, data=dict(csrf_token=tok, do="all"))
    assert [r["email"] for r in _run("SELECT email FROM simcha_dates")] == ["other@example.com"]
    assert client.get(url[:-3] + "abc").status_code == 404
    _run("UPDATE simcha_dates SET created_at=datetime('now', '-9 days')")
    _send(m, date.today())
    assert not _run("SELECT 1 FROM simcha_dates")                       # nobody said yes


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_pages_show(client, app_module, lang):
    for url in ("/remember", _mine(app_module)):
        assert client.get(url + "?lang=" + lang).status_code == 200
    assert "/remember" in _html(client, "/send")


# ---- the Setup page
def test_setup_says_what_is_missing_and_never_a_value(client, app_module, monkeypatch):
    admin_login(client)
    monkeypatch.setenv("OB_SECRET_KEY", "changeme-please-not-this")
    page = _html(client, "/admin/setup")
    assert "Before the site opens" in page and "It has never run" in page and "changeme-please" not in page
    assert ">Setup</a>" in _html(client, "/admin/insights")


def test_the_daily_task_is_noted_and_missed(client, app_module):
    import manage
    manage._job_ran("daily", True)
    admin_login(client)
    assert "Last ran less than an hour ago" in _html(client, "/admin/setup") and "daily task has stopped" not in _html(client, "/admin")
    _run("UPDATE job_runs SET at=datetime('now', '-4 days')")
    assert "It last ran 4 days ago" in _html(client, "/admin/setup") and "daily task has stopped" in _html(client, "/admin")
    manage._job_ran("daily", False)
    manage._job_ran("backup", False)
    assert re.search(r"part of it failed: backup", _html(client, "/admin/setup"))
