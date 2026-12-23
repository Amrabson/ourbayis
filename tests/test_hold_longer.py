# -*- coding: utf-8 -*-
"""A guest can extend a reservation in its last days (2026-12-23), from when the reminder email goes out."""
import re
from datetime import datetime, timedelta, timezone

import pytest

import i18n
from conftest import get_csrf
from test_find_gift import _basket, _db, _give, _remind, esc, shop  # noqa: F401 (shop is a fixture)


def _day(n):
    return (datetime.now(timezone.utc) + timedelta(days=n)).strftime("%Y-%m-%d")


def _ends_in(days):
    _db().execute("UPDATE claims SET expires_at=?", (_day(days) + " 00:00:00",))


def _ends():
    return [r[0][:10] for r in _db().execute("SELECT expires_at FROM claims ORDER BY id")]


def _press(guest, url, **data):
    tok = get_csrf(guest.get(url).get_data(as_text=True))
    return guest.post(url + "/again", data=dict(csrf_token=tok, **data), follow_redirects=True).get_data(as_text=True)


@pytest.mark.parametrize("lang", ["en", "he"])
def test_extended_in_the_last_days_only(app_module, shop, lang):
    slug, ids = shop
    T = {"en": i18n.T_EN, "he": i18n.T_HE}[lang]
    guest, url = _give(app_module, slug, ids["Bowl"])
    guest.get(f"/?lang={lang}")
    assert T["guest_longer_btn"] not in guest.get(url).get_data(as_text=True)      # 14 days left
    assert esc(T["guest_action_invalid"]) in _press(guest, url) and _ends() == [_day(14)]
    _ends_in(5)
    _db().execute("UPDATE registry_items SET price_nis=999")
    assert T["guest_longer_btn"] in guest.get(url).get_data(as_text=True)
    page = _press(guest, url)
    assert _ends() == [_day(14)] and T["guest_longer_btn"] not in page
    row = _db().execute("SELECT * FROM claims").fetchone()
    assert (row["status"], row["price_snapshot_minor"]) == ("reserved", 12000) and row["reminded_at"]


@pytest.mark.parametrize("sql", ["UPDATE registries SET closed_at='2026-01-01 00:00:00'",
                                 "UPDATE registry_items SET archived=1",
                                 "UPDATE claims SET status='reported'",
                                 "INSERT INTO concierge_requests (status, claim_id, item_price_nis, fee_nis, guest_name,"
                                 " guest_email, recipient_name) SELECT 'quoted', id, 1, 1, 'R', 'r@example.com', 'x'"
                                 " FROM claims"])
def test_not_when_there_is_nothing_to_hold(app_module, shop, sql):
    slug, ids = shop
    guest, url = _give(app_module, slug, ids["Bowl"])
    _ends_in(3)
    _db().execute(sql)
    assert i18n.T_EN["guest_longer_btn"] not in _press(guest, url)
    assert _ends() == [_day(3)]


def test_several_gifts_together(app_module, shop):
    slug, ids = shop
    _basket(app_module, slug, [ids["Bowl"], ids["Kettle"]])
    with app_module.app.test_request_context("/"):
        url = "/b/" + app_module.gift_page_token(0, _db().execute("SELECT id FROM claim_groups").fetchone()[0])
    guest = app_module.app.test_client()
    assert i18n.T_EN["bpage_longer_btn"] not in guest.get(url).get_data(as_text=True)
    _ends_in(4)
    assert i18n.T_EN["bpage_longer_btn"] in guest.get(url).get_data(as_text=True)
    _press(guest, url)                       # "Reserve again" is for holds that ran out
    assert _ends() == [_day(4)] * 2
    page = _press(guest, url, do="longer")
    assert _ends() == [_day(14)] * 2 and i18n.T_EN["bpage_longer_btn"] not in page


def test_the_reminder_says_so_when_the_button_is_there(app_module, shop, monkeypatch):
    import manage
    assert app_module.HOLD_LONGER_WITHIN == app_module.HOLD_DAYS - manage.REMIND_AFTER_DAYS
    slug, ids = shop
    guest, url = _give(app_module, slug, ids["Bowl"])
    mail, = _remind(monkeypatch)
    assert "you can extend it on that page" in mail["body"]


def test_strings_and_terms_in_both_languages():
    for k in ("guest_longer_q", "guest_longer_btn", "bpage_longer_btn"):
        assert re.search("[א-ת]", i18n.T_HE[k]), k
    assert "extend" in i18n.T_EN["terms_reserve_b"] and "להאריך" in i18n.T_HE["terms_reserve_b"]
