# -*- coding: utf-8 -*-
"""The site's day is Israel's (2026-12-31). The server's clock is UTC, so until two or three in the morning the couple's and the
guests' pages were a day behind: a guest's page said "until 25 January" and the calendar entry on it 26 January."""
import re
from datetime import date, datetime
from pathlib import Path

import pytest

import i18n
from conftest import get_csrf
from test_find_gift import _db, _give, shop  # noqa: F401 (shop is a fixture)

NIGHT = datetime(2027, 1, 12, 0, 30)     # half past midnight in Israel; on the server it's 22:30 on the 11th


@pytest.fixture
def night(app_module, monkeypatch):
    monkeypatch.setattr(app_module, "il_now", lambda: NIGHT)
    return app_module


def _sql(sql, *args):
    return _db().execute(sql, args)


def _html(c, url, lang="en"):
    return c.get(url + ("&" if "?" in url else "?") + "lang=" + lang).get_data(as_text=True)


@pytest.mark.parametrize("stamp, day", [
    ("2027-01-11 21:59:59", "2027-01-11"), ("2027-01-11 22:00:00", "2027-01-12"),      # winter: two hours
    ("2027-06-30 20:59:59", "2027-06-30"), ("2027-06-30 21:00:00", "2027-07-01"),      # summer: three
    ("2027-01-11", "2027-01-11"), ("", ""), (None, ""), ("soon", "soon"),              # a date, and what isn't one, stay
])
def test_the_day_in_israel_of_a_stamp(app_module, stamp, day):
    assert app_module.il_date(stamp) == day


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_guests_page_and_the_calendar_say_the_same_day(app_module, shop, lang):
    slug, ids = shop
    guest, page = _give(app_module, slug, ids["Bowl"])
    _sql("UPDATE claims SET expires_at='2099-01-25 22:30:00'")
    html = _html(guest, page, lang)
    assert i18n.format_date("2099-01-26", lang) in html and i18n.format_date("2099-01-25", lang) not in html.replace(
        {"en": i18n.T_EN, "he": i18n.T_HE}[lang]["cal_buy_hint"].format(date=i18n.format_date("2099-01-25", lang)), "")


def test_the_email_with_the_guests_link_says_that_day_too(app_module, shop, monkeypatch):
    slug, ids = shop
    monkeypatch.setattr(app_module, "_utc_stamp", lambda delta=None: "2099-01-25 22:30:00")
    guest, page = _give(app_module, slug, ids["Bowl"])
    _sql("UPDATE claims SET expires_at='2027-01-14 10:00:00', status='expired'")
    guest.post(page + "/again", data=dict(csrf_token=get_csrf(_html(guest, page))))
    assert "26 January 2099" in _html(guest, page)


def test_the_gentle_reminder_says_it_too(app_module, shop, monkeypatch):
    from test_find_gift import _remind
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    _sql("UPDATE claims SET created_at=datetime('now', '-9 days'), expires_at='2099-01-25 22:30:00'")
    _remind(monkeypatch)
    body = _sql("SELECT body FROM mail_outbox ORDER BY id DESC").fetchone()[0]
    assert "26 January 2099" in body and "25 January" not in body


def test_on_the_day_itself_nothing_is_still_to_come(night, shop):
    """At half past midnight on the day of the wedding the registry still counted a day to it."""
    slug, _ids = shop
    _sql("UPDATE registries SET event_date='2027-01-12'")
    assert "reg-countdown" not in _html(night.app.test_client(), f"/r/{slug}")
    assert night.days_until("2027-01-12") == 0 and night._today() == date(2027, 1, 12)
    _sql("UPDATE registries SET event_date='2027-01-11'")          # the night after it
    assert i18n.T_EN["reg_after"] in _html(night.app.test_client(), f"/r/{slug}")


def test_a_gift_that_arrived_at_night_is_written_down_on_its_day(app_module, shop, client):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    _sql("UPDATE claims SET status='received', confirmed_at='2027-01-11 22:30:00', created_at='2027-01-10 22:30:00'")
    assert 'value="2027-01-12"' in _html(client, "/registry/receipts")
    assert "11 January 2027" in _html(client, "/dashboard/thanks")
    assert "2027-01-11," in client.get("/dashboard/claims.csv").get_data(as_text=True)


def test_an_order_at_night_is_in_israels_month_and_hour(app_module, client):
    """The operator compares the times on an order's page with PayPal's, and the months go into the books."""
    from test_basket_order import _admin, _send, shop as orders
    guest, slug, ids = orders.__wrapped__(client, app_module)
    _send(guest, slug, [ids["Kettle"]], ["order"])
    _sql("UPDATE concierge_requests SET status='ordered', created_at='2027-01-31 22:30:00', updated_at='2027-01-31 22:30:00'")
    _sql("DELETE FROM concierge_log")
    admin = _admin(app_module)
    assert "created 2027-02-01 00:30" in admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "1,2027-02-01 00:30," in admin.get("/admin/concierge.csv").get_data(as_text=True)
    with app_module.app.test_request_context("/"):
        assert [m["month"] for m in app_module.money_months(app_module.get_db())] == ["2027-02"]


def test_the_season_changes_at_midnight_in_israel(app_module, monkeypatch):
    monkeypatch.setattr(app_module.ob_hebcal, "il_now", lambda: NIGHT)
    assert app_module.ob_collections.today() == date(2027, 1, 12)


def test_nothing_asks_the_server_what_day_it_is():
    """date.today() is the server's day. `_today()` in app.py, `il_date(stamp)` for a time out of the database."""
    base = Path(__file__).resolve().parent.parent
    for name in ("app.py", "manage.py", "ob_collections.py", "ob_hebcal.py"):
        src = (base / name).read_text(encoding="utf-8")
        assert "date.today()" not in src, name
        assert not re.findall(r"format_date\((?:[^(),]*_at\"\]|until\b)[^,]*,", src), name    # fmt_date, or il_date first
    for page in sorted((base / "templates").rglob("*.html")):
        cut = re.findall(r"fmt_date\([^()]*\[:10\]\)", page.read_text(encoding="utf-8"))
        assert not cut, (page.name, cut)       # the hour is what says which day it is in Israel
