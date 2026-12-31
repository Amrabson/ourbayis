# -*- coding: utf-8 -*-
"""In the guest's own calendar (2026-12-30): a .ics file and a Google Calendar link for the simcha's date on the registry page,
and on a guest's page of a reserved gift the day to buy it as well. Nothing is stored and no email is sent."""
import os
import re
import sqlite3
from datetime import date, datetime, timedelta

import pytest

from conftest import add_item, create_registry, get_csrf, get_form_key, signup


def _db():
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


def _make(client, days=30, visibility="public"):
    signup(client)
    create_registry(client, is_public="1")
    add_item(client)
    db = _db()
    ev = (date.today() + timedelta(days=days)).isoformat() if days is not None else ""
    db.execute("UPDATE registries SET event_date=?, visibility=?", (ev, visibility))
    db.commit()
    slug = db.execute("SELECT slug FROM registries").fetchone()["slug"]
    item_id = db.execute("SELECT id FROM registry_items").fetchone()["id"]
    db.close()
    return slug, item_id


def _reserve(app_module, slug, item_id):
    guest = app_module.app.test_client()
    html = guest.get(f"/r/{slug}").get_data(as_text=True)
    r = guest.post(f"/r/{slug}/claim/{item_id}", data=dict(csrf_token=get_csrf(html), form_key=get_form_key(html),
                                                           guest_name="Rivka", give="buy"))
    assert r.status_code == 302 and "/g/" in r.headers["Location"]
    return guest, r.headers["Location"].rsplit("/", 1)[-1]


def _lines(text):
    assert text.endswith("\r\n") and "\n" not in text.replace("\r\n", "")
    for line in text.split("\r\n"):
        assert len(line.encode("utf-8")) <= 75, line
    return text.replace("\r\n ", "")   # unfolded


# ------------------------------------------------------------------ the file itself
def test_ics_escapes_and_folds(app_module):
    import ob_ics
    ev = ob_ics.event("x@ourbayis", date(2027, 3, 4), "Sarah, Dovid; and a \\ line\nmore", "שרה ודוד " * 20,
                      alarm_hour=9, stamp=date(2027, 1, 1))
    text = ob_ics.calendar([ev])
    flat = _lines(text)
    assert "SUMMARY:Sarah\\, Dovid\\; and a \\\\ line\\nmore" in flat
    assert "DTSTART;VALUE=DATE:20270304" in flat and "DTEND;VALUE=DATE:20270305" in flat
    assert "TRIGGER:PT9H" in flat and flat.count("BEGIN:VEVENT") == 1
    assert ("DESCRIPTION:" + "שרה ודוד " * 20).rstrip() in flat   # folded inside, never through a letter
    link = ob_ics.google_link(date(2027, 3, 4), "A & B")
    assert link.startswith("https://calendar.google.com/calendar/render?") and "dates=20270304%2F20270305" in link
    assert "text=A+%26+B" in link


# ------------------------------------------------------------------ the registry page
def test_registry_offers_the_simcha_date(client, app_module):
    slug, _ = _make(client, days=30)
    guest = app_module.app.test_client()
    html = guest.get(f"/r/{slug}").get_data(as_text=True)
    assert "Or put the date in your own calendar" in html
    assert f'href="/r/{slug}/simcha.ics"' in html and "calendar.google.com/calendar/render" in html
    r = guest.get(f"/r/{slug}/simcha.ics")
    assert r.status_code == 200 and r.mimetype == "text/calendar"
    assert "attachment" in r.headers["Content-Disposition"] and r.headers["X-Robots-Tag"] == "noindex"
    flat = _lines(r.get_data(as_text=True))
    day = (date.today() + timedelta(days=30)).strftime("%Y%m%d")
    assert f"DTSTART;VALUE=DATE:{day}" in flat
    assert "SUMMARY:Sarah & Dovid: Wedding" in flat and f"/r/{slug}" in flat
    he = guest.get(f"/r/{slug}?lang=he").get_data(as_text=True)
    assert "או הוסיפו את התאריך ליומן שלכם" in he and f"/r/{slug}/simcha.ics?lang=he" in he
    flat_he = _lines(guest.get(f"/r/{slug}/simcha.ics?lang=he").get_data(as_text=True))
    assert "חתונה" in flat_he


@pytest.mark.parametrize("days,visibility", [(-1, "public"), (None, "public"), (30, "draft")])
def test_no_calendar_without_a_coming_date_or_for_a_draft(client, app_module, days, visibility):
    slug, _ = _make(client, days=days, visibility=visibility)
    guest = app_module.app.test_client()
    assert guest.get(f"/r/{slug}/simcha.ics").status_code == 404
    if visibility != "draft":
        assert "simcha.ics" not in guest.get(f"/r/{slug}").get_data(as_text=True)


# ------------------------------------------------------------------ a guest's reserved gift
def test_guest_page_offers_the_day_to_buy_it(client, app_module):
    slug, item_id = _make(client, days=40)
    guest, token = _reserve(app_module, slug, item_id)
    html = guest.get(f"/g/{token}").get_data(as_text=True)
    assert f'href="/g/{token}/calendar.ics"' in html and "It reminds you on" in html
    r = guest.get(f"/g/{token}/calendar.ics")
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    flat = _lines(r.get_data(as_text=True))
    assert flat.count("BEGIN:VEVENT") == 2 and "TRIGGER:PT9H" in flat
    assert "SUMMARY:Check your gift reservation for Sarah & Dovid" in flat and "You reserved Platta" in flat
    assert token not in flat and "/g/" not in flat and "one-time calendar entry" in flat   # the private page's key stays out
    assert token not in html.split("calendar.google.com", 1)[1].split('"', 1)[0]   # and out of the Google link
    db = _db()
    claim = db.execute("SELECT * FROM claims").fetchone()
    db.close()
    ends = app_module.utc_to_il(datetime.strptime(claim["expires_at"][:19], "%Y-%m-%d %H:%M:%S")).date()
    m = re.search(r"UID:gift-\d+@ourbayis\r?\nDTSTAMP:\S+\r?\nDTSTART;VALUE=DATE:(\d{8})", flat)
    buy = datetime.strptime(m.group(1), "%Y%m%d").date()
    assert buy == app_module.buy_by_day(claim) and date.today() <= buy < ends
    he = guest.get(f"/g/{token}?lang=he").get_data(as_text=True)
    assert "הוסיפו ליומן:" in he and "היומן יזכיר לכם" in he
    flat_he = _lines(guest.get(f"/g/{token}/calendar.ics?lang=he").get_data(as_text=True))
    assert "לבדוק את שריון המתנה" in flat_he and token not in flat_he


def test_no_calendar_for_a_cancelled_gift(client, app_module):
    slug, item_id = _make(client, days=40)
    guest, token = _reserve(app_module, slug, item_id)
    db = _db()
    db.execute("UPDATE claims SET status='cancelled'")
    db.commit()
    db.close()
    assert guest.get(f"/g/{token}/calendar.ics").status_code == 404
    assert "calendar.ics" not in guest.get(f"/g/{token}").get_data(as_text=True)


def test_reported_gift_keeps_only_the_simcha(client, app_module):
    slug, item_id = _make(client, days=40)
    guest, token = _reserve(app_module, slug, item_id)
    db = _db()
    db.execute("UPDATE claims SET status='reported'")
    db.commit()
    db.close()
    flat = _lines(guest.get(f"/g/{token}/calendar.ics").get_data(as_text=True))
    assert flat.count("BEGIN:VEVENT") == 1 and "UID:simcha-" in flat
    assert "It reminds you on" not in guest.get(f"/g/{token}").get_data(as_text=True)


@pytest.mark.parametrize("change", ["UPDATE registry_items SET archived=1", "UPDATE registries SET visibility='draft'",
                                    "UPDATE registries SET closed_at='2026-12-01 10:00:00'"])
def test_no_day_to_buy_what_the_couple_may_not_want(client, app_module, change):
    """Removed, hidden or closed: the couple is asked if they still want it, and until they answer we remind nobody to buy it."""
    slug, item_id = _make(client, days=40)
    guest, token = _reserve(app_module, slug, item_id)
    db = _db()
    db.execute(change)
    db.commit()
    page = guest.get(f"/g/{token}").get_data(as_text=True)
    assert "It reminds you on" not in page and "Check+your+gift" not in page
    r = guest.get(f"/g/{token}/calendar.ics")
    assert r.status_code == 404 or "UID:gift-" not in r.get_data(as_text=True)
    db.execute("UPDATE claims SET still_wanted=1")
    db.commit()
    db.close()
    flat = _lines(guest.get(f"/g/{token}/calendar.ics").get_data(as_text=True))
    assert "UID:gift-" in flat and ("/r/" in flat) == ("draft" not in change)   # a hidden registry doesn't open for a guest


def test_no_day_to_buy_what_we_order(client, app_module):
    """Reserved, its page open, then "have us order it": the link on the page that was open says to buy it."""
    slug, item_id = _make(client, days=40)
    guest, token = _reserve(app_module, slug, item_id)
    db = _db()
    claim = db.execute("SELECT * FROM claims").fetchone()
    db.execute("INSERT INTO concierge_requests (claim_id, guest_name, guest_email, status) VALUES (?, 'Rivka', 'r@example.com', 'new')", (claim["id"],))
    db.commit()
    db.close()
    flat = _lines(guest.get(f"/g/{token}/calendar.ics").get_data(as_text=True))
    assert "UID:gift-" not in flat and "UID:simcha-" in flat


def test_buying_day_moves_back_past_shabbos(app_module, monkeypatch):
    monkeypatch.setattr(app_module, "_today", lambda: date(2027, 1, 4))   # a Monday
    monkeypatch.setattr(app_module, "_utc_stamp", lambda *a, **k: "2027-01-04 08:00:00")
    claim = dict(status="reserved", kind="buy", expires_at="2027-01-10 10:00:00")   # held until Sunday the 10th
    assert app_module.buy_by_day(claim) == date(2027, 1, 8)   # Friday: the day before is Shabbos
    claim["expires_at"] = "2027-01-06 10:00:00"   # held until Wednesday
    assert app_module.buy_by_day(claim) == date(2027, 1, 5)
    claim["expires_at"] = "2027-01-04 23:30:00"   # ends tomorrow in Israel: today
    assert app_module.buy_by_day(claim) == date(2027, 1, 4)
    assert app_module.buy_by_day(dict(claim, kind="cash")) is None
    assert app_module.buy_by_day(dict(claim, status="reported")) is None
