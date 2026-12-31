# -*- coding: utf-8 -*-
"""Two points of an outside review, checked in the code (2026-12-31). WhatsApp: a message about an order opened to a number the site had
only guessed. Reminders: one that failed, or was retried from the outbox, still went out after the gift was no longer reserved."""
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import add_item, create_registry, get_csrf, get_form_key, signup
from test_concierge_packet import _admin, _catalog, _post

BASE = Path(__file__).resolve().parent.parent


def _db():
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


# ------------------------------------------------------------------ WhatsApp: a sure number, or the operator's tick
@pytest.mark.parametrize("typed,country,sure", [
    ("+1 (917) 555-1234", "", True), ("00972-50-1234567", "", True), ("011 972 50 123 4567", "USA", True),
    ("(917) 555-1234", "USA", True), ("082 123 4567", "South Africa", True), ("050-123-4567", "Israel", True), ("514-555-0123", "קנדה", True),
    ("(917) 555-1234", "", False), ("050-123-4567", "", False), ("07911 123456", "", False), ("9876543210", "", False),
    ("(917) 555-1234", "Israel", False), ("050-123-4567", "United States", False), ("972501234567", "", False)])
def test_which_numbers_are_sure(app_module, typed, country, sure):
    assert app_module.wa_sure(typed, country) is sure


def test_a_guessed_number_needs_the_operators_tick(client, app_module):
    _catalog()
    _post(client, "test-kettle", guest_phone="(917) 555-1234", guest_country="")   # no country: America is a guess
    admin = _admin(app_module)
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert 'name="number_ok" value="19175551234" required' in page and "a guess, since they wrote no country code" in page
    r = admin.post("/admin/concierge/1/whatsapp/quote", data=dict(csrf_token=get_csrf(page)))
    assert "wa.me" not in r.headers["Location"]
    db = _db()
    assert not db.execute("SELECT 1 FROM concierge_log WHERE kind LIKE 'wa:%'").fetchone()   # nothing noted as sent
    db.close()
    r = admin.post("/admin/concierge/1/whatsapp/quote", data=dict(csrf_token=get_csrf(page), number_ok="19175551999"))
    assert "wa.me" not in r.headers["Location"]   # a tick for another number doesn't count
    r = admin.post("/admin/concierge/1/whatsapp/quote", data=dict(csrf_token=get_csrf(page), number_ok="19175551234"))
    assert r.headers["Location"].startswith("https://wa.me/19175551234?text=")


def test_a_sure_number_needs_no_tick(client, app_module):
    _catalog()
    _post(client, "test-kettle", guest_phone="+1 917 555 1234")
    admin = _admin(app_module)
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert 'name="number_ok"' not in page
    r = admin.post("/admin/concierge/1/whatsapp/quote", data=dict(csrf_token=get_csrf(page)))
    assert r.headers["Location"].startswith("https://wa.me/19175551234?text=")


# ------------------------------------------------------------------ a reminder about a gift that isn't reserved any more
@pytest.fixture
def held(client, app_module, monkeypatch):
    """A guest with an email holds a gift; the "gentle reminder" is queued by the real `manage.py remind-claims`."""
    signup(client)
    create_registry(client, is_public="1")
    add_item(client)
    db = _db()
    slug = db.execute("SELECT slug FROM registries").fetchone()["slug"]
    item_id = db.execute("SELECT id FROM registry_items").fetchone()["id"]
    db.close()
    guest = app_module.app.test_client()
    html = guest.get(f"/r/{slug}").get_data(as_text=True)
    guest.post(f"/r/{slug}/claim/{item_id}", data=dict(csrf_token=get_csrf(html), form_key=get_form_key(html), guest_name="Rivka",
                                                       guest_email="rivka@example.com", give="buy"))
    db = _db()
    db.execute("DELETE FROM mail_outbox")
    db.execute("UPDATE claims SET created_at='2020-01-01 00:00:00'")
    db.commit()
    db.close()
    env = dict(os.environ, OB_BASE_URL="https://example.com")
    subprocess.run([sys.executable, "manage.py", "remind-claims"], cwd=BASE, env=env, check=True, capture_output=True)
    db = _db()
    row = db.execute("SELECT id, about, subject FROM mail_outbox").fetchone()
    claim = db.execute("SELECT id FROM claims").fetchone()["id"]
    db.close()
    assert row["subject"].startswith("A gentle reminder") and row["about"] == f"remind:{claim}"
    sent = []
    monkeypatch.setenv("OB_SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("OB_SMTP_USER", "u@example.com")
    monkeypatch.setenv("OB_SMTP_PASS", "x")
    import ob_mail
    monkeypatch.setattr(ob_mail, "send_now", lambda to, *a, **kw: sent.append(to))
    return dict(mail=row["id"], claim=claim, item=item_id, sent=sent)


def _attempt(app_module, mail_id):
    import ob_mail
    with app_module.app.app_context():
        ob_mail.attempt(app_module.get_db(), mail_id)
    db = _db()
    row = db.execute("SELECT status, last_error FROM mail_outbox WHERE id=?", (mail_id,)).fetchone()
    db.close()
    return tuple(row)


def test_still_reserved_goes_out(held, app_module):
    assert _attempt(app_module, held["mail"]) == ("sent", "") and held["sent"] == ["rivka@example.com"]


@pytest.mark.parametrize("change", [
    "UPDATE registry_items SET archived=1",                       # the couple removed it
    "UPDATE claims SET status='cancelled'",                       # cancelled
    "UPDATE claims SET expires_at='2020-01-02 00:00:00'",          # ran out
    "UPDATE registries SET visibility='draft'",                   # hidden: the simcha called off
    "UPDATE registries SET closed_at='2026-12-01 10:00:00'"])     # closed
def test_not_after_the_gift_is_no_longer_held(held, app_module, change):
    db = _db()
    db.execute(change)
    db.execute("UPDATE mail_outbox SET attempts=2, next_attempt_at='2020-01-01 00:00:00'")   # it failed before, and is due again
    db.commit()
    db.close()
    assert _attempt(app_module, held["mail"]) == ("dropped", "NoLongerDue") and held["sent"] == []


def test_removed_but_still_wanted_goes_out(held, app_module):
    db = _db()
    db.execute("UPDATE registry_items SET archived=1")
    db.execute("UPDATE claims SET still_wanted=1")   # the couple answered "Yes, we still want it"
    db.commit()
    db.close()
    assert _attempt(app_module, held["mail"])[0] == "sent"


def test_retry_from_the_outbox_checks_too(held, app_module):
    from test_p1 import admin_login
    db = _db()
    db.execute("UPDATE mail_outbox SET status='failed', attempts=6")
    db.execute("UPDATE registry_items SET archived=1")
    db.commit()
    db.close()
    admin = app_module.app.test_client()
    admin_login(admin)
    page = admin.get("/admin/outbox").get_data(as_text=True)
    admin.post(f"/admin/outbox/{held['mail']}/retry", data=dict(csrf_token=get_csrf(page)))
    db = _db()
    assert db.execute("SELECT status FROM mail_outbox").fetchone()[0] == "dropped"
    db.close()
    assert held["sent"] == []


@pytest.mark.parametrize("change,due", [
    ("", True), ("UPDATE registries SET visibility='draft'", False), ("UPDATE registries SET closed_at='2026-12-01 10:00:00'", False),
    ("UPDATE registries SET event_date='2099-03-04'", False)])   # another day: the email has the first one in it
def test_the_simchas_reminder_waits_for_nothing_that_is_off(client, app_module, change, due):
    """"Remind me before the simcha" had the same gap: it failed, the couple hid the registry, and it went out the day after."""
    import ob_mail
    signup(client)
    create_registry(client, is_public="1")
    db = _db()
    day = (app_module._today() + app_module.timedelta(days=7)).isoformat()
    db.execute("UPDATE registries SET event_date=?, visibility='public'", (day,))
    db.execute("INSERT INTO guest_reminders (registry_id, email, lang, send_on, token_hash) SELECT id, 'g@example.com', 'en', ?, 't' FROM registries",
               (app_module._today().isoformat(),))
    db.commit()
    with app_module.app.test_request_context("/", base_url="https://example.com"):
        assert app_module.send_guest_reminders(app_module.get_db()) == (1, 0)
    about = db.execute("SELECT about FROM mail_outbox WHERE to_addr='g@example.com'").fetchone()["about"]
    assert about.startswith("simcha:")
    if change:
        db.execute(change)
        db.commit()
    assert ob_mail.still_due(db, about) is due
    db.close()


def test_other_emails_carry_nothing_and_go(app_module):
    import ob_mail
    with app_module.app.app_context():
        db = app_module.get_db()
        assert ob_mail.still_due(db, "") and ob_mail.still_due(db, "something:1") and ob_mail.still_due(db, "remind:")
