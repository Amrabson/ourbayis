# -*- coding: utf-8 -*-
"""The email two days before a reservation runs out (2026-12-24), and what else the guest reads about extending it."""
import argparse

import pytest

import i18n
from conftest import get_csrf
from test_find_gift import _basket, _db, _give, _paths, _remind, esc, shop  # noqa: F401 (shop is a fixture)
from test_hold_longer import _day, _ends, _press


@pytest.fixture(autouse=True)
def _weekday(app_module, monkeypatch):
    monkeypatch.setattr(app_module, "il_rest_ahead", lambda: 0)   # before Shabbos it looks further: test_rest_days.py


def _ends_in(hours, reminded="-6 days"):
    _db().execute("UPDATE claims SET expires_at=datetime('now', ?), reminded_at=datetime('now', ?)",
                  (f"+{hours} hours", reminded))


def _run(monkeypatch):
    """The daily job; returns every email about a hold that is ending, oldest first."""
    import manage
    monkeypatch.setenv("OB_BASE_URL", "https://ourbayis.example")
    monkeypatch.setattr(manage, "_open", lambda migrate=True: _db())
    assert manage.cmd_remind_ending(argparse.Namespace()) == 0
    heads = tuple(T["mail_hold_ending_subj"].split("{")[0] for T in (i18n.T_EN, i18n.T_HE))
    return [m for m in _db().execute("SELECT * FROM mail_outbox ORDER BY id") if m["subject"].startswith(heads)]


@pytest.mark.parametrize("lang", ["en", "he"])
def test_one_email_and_the_link_extends_it(app_module, shop, monkeypatch, lang):
    slug, ids = shop
    T = {"en": i18n.T_EN, "he": i18n.T_HE}[lang]
    _give(app_module, slug, ids["Bowl"])
    _db().execute("UPDATE claims SET lang=?", (lang,))
    assert _run(monkeypatch) == []                             # 14 days left
    _ends_in(40)
    until = app_module.fmt_date(_db().execute("SELECT expires_at FROM claims").fetchone()[0], lang)
    mail, = _run(monkeypatch)
    assert mail["to_addr"] == "rivka@example.com" and mail["subject"] == T["mail_hold_ending_subj"].format(item="Bowl")
    assert until in mail["body"] and "{" not in mail["body"] and T["mail_btn_gift_page"] in mail["body_html"]
    assert len(_run(monkeypatch)) == 1                         # never twice for the same end
    path, = _paths(mail["body"])
    guest = app_module.app.test_client()
    assert esc(T["guest_longer_btn"]) in guest.get(f"{path}?lang={lang}").get_data(as_text=True)
    _press(guest, path)
    assert _ends() == [_day(14)] and len(_run(monkeypatch)) == 1
    _ends_in(40)                                               # the longer hold is ending too
    _db().execute("UPDATE claims SET expires_at=datetime(expires_at, '+1 minutes')")
    assert len(_run(monkeypatch)) == 2


@pytest.mark.parametrize("sql", ["UPDATE registries SET closed_at='2026-01-01 00:00:00'",
                                 "UPDATE registry_items SET archived=1",
                                 "UPDATE claims SET status='reported'",
                                 "UPDATE claims SET status='cancelled'",
                                 "UPDATE claims SET guest_email=''",
                                 "UPDATE claims SET expires_at=datetime('now', '-1 hours')",
                                 "UPDATE claims SET expires_at=NULL",
                                 "UPDATE claims SET reminded_at=datetime('now', '-1 days')",
                                 "INSERT INTO concierge_requests (status, claim_id, item_price_nis, fee_nis, guest_name,"
                                 " guest_email, recipient_name) SELECT 'quoted', id, 1, 1, 'R', 'r@example.com', 'x'"
                                 " FROM claims"])
def test_no_email_when_there_is_nothing_to_extend(app_module, shop, monkeypatch, sql):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    _ends_in(40)
    _db().execute(sql)
    assert _run(monkeypatch) == []


def test_gifts_reserved_together_share_one(app_module, shop, monkeypatch):
    slug, ids = shop
    _basket(app_module, slug, [ids["Bowl"], ids["Kettle"]])
    _ends_in(40)
    mail, = _run(monkeypatch)
    assert mail["subject"].endswith(i18n.t_count("mail_remind_more", 1, "en").format(item="Bowl", n=1))
    path, = _paths(mail["body"])
    assert path.startswith("/b/") and len(_run(monkeypatch)) == 1
    guest = app_module.app.test_client()
    page = guest.get(path).get_data(as_text=True)
    assert i18n.T_EN["bpage_longer_q"].split("{")[0] in page and i18n.T_EN["guest_longer_q"].split("{")[0] not in page
    _press(guest, path, do="longer")
    assert _ends() == [_day(14)] * 2
    assert esc(i18n.T_EN["guest_action_invalid"]) in _press(guest, path, do="longer")     # a second press says so


def test_it_needs_the_site_address_and_runs_daily(app_module, monkeypatch, capsys):
    import inspect
    import manage
    monkeypatch.delenv("OB_BASE_URL", raising=False)
    assert manage.cmd_remind_ending(argparse.Namespace()) == 1 and "OB_BASE_URL" in capsys.readouterr().out
    daily = inspect.getsource(manage.cmd_daily)
    assert daily.index("cmd_expire_claims") < daily.index("cmd_remind_claims") < daily.index("cmd_remind_ending") \
        < daily.index("cmd_send_mail")


@pytest.mark.parametrize("sql", ["UPDATE registries SET closed_at='2026-01-01 00:00:00'",
                                 # (removed, and the couple said they still want it: before that nobody is reminded)
                                 "UPDATE registry_items SET archived=1; UPDATE claims SET still_wanted=1"])
def test_the_reminder_offers_more_time_only_when_the_page_does(app_module, shop, monkeypatch, sql):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    _db().executescript(sql)
    mail, = _remind(monkeypatch)
    assert "extend it" not in mail["body"] and "  " not in mail["body"] and "{" not in mail["body"]


def test_the_guide_reads_as_sentences():
    import guides
    text = next(s for g in guides.GUIDES for b in g["sections"] for s in b["p"] if "held for 14 days" in s)
    assert "cancel there so someone else can give it. Save the link." in text
