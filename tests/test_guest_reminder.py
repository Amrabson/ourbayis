# -*- coding: utf-8 -*-
"""Guest "Remind me before the simcha" (SPEC_GUEST_REMINDER.md): the form, the stored row, the daily sender,
the cancel link, the couple's count and the privacy text. "Today" is pinned so nothing depends on the real date."""
import os
import re
import sqlite3
import sys
from datetime import date, timedelta

import pytest

from conftest import add_item, create_registry, get_csrf, signup

TODAY = date(2026, 12, 11)
FLASH_EN = "remind you on"


@pytest.fixture
def pinned(app_module, monkeypatch):
    monkeypatch.setattr(app_module, "_today", lambda: TODAY)
    monkeypatch.setattr(app_module, "il_rest_ahead", lambda: 0)   # on a Friday, Shabbos's go out too: test_rest_days.py
    return app_module


def _db():
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


def _make(client, days=30, visibility="public", closed=False):
    """A couple with one registry whose simcha is `days` days after TODAY; returns its slug."""
    signup(client)
    create_registry(client, is_public="1")
    ev = (TODAY + timedelta(days=days)).isoformat() if days is not None else ""
    db = _db()
    db.execute("UPDATE registries SET event_date=?, visibility=?, closed_at=?",
               (ev, visibility, "2026-12-01 10:00:00" if closed else None))
    db.commit()
    slug = db.execute("SELECT slug FROM registries").fetchone()["slug"]
    db.close()
    return slug


def _post(guest, slug, email="guest@example.com", **extra):
    page = guest.get(f"/r/{slug}").get_data(as_text=True)
    data = dict(csrf_token=get_csrf(page), email=email, website="")
    data.update(extra)
    return guest.post(f"/r/{slug}/remind", data=data)


def _rows():
    db = _db()
    rows = [dict(r) for r in db.execute("SELECT * FROM guest_reminders ORDER BY id")]
    db.close()
    return rows


# ------------------------------------------------------------------ the form
def test_form_shows_only_for_open_public_registry_with_a_date_far_enough_away(pinned, client, app_module):
    slug = _make(client, days=30)
    guest = app_module.app.test_client()
    html = guest.get(f"/r/{slug}").get_data(as_text=True)
    assert 'id="remind"' in html and "Remind me before the simcha" in html
    assert 'for="remind-email"' in html and 'name="website"' in html
    assert f'action="/r/{slug}/remind"' in html
    assert "One email about a week before" in html
    he = guest.get(f"/r/{slug}?lang=he").get_data(as_text=True)
    assert "תזכירו לי לפני השמחה" in he and "כתובת האימייל שלכם" in he


@pytest.mark.parametrize("kw", [dict(days=2), dict(days=None), dict(days=-5), dict(visibility="draft"),
                                dict(closed=True)])
def test_form_is_absent_when_not_offered(pinned, client, app_module, kw):
    slug = _make(client, **kw)
    html = app_module.app.test_client().get(f"/r/{slug}").get_data(as_text=True)
    assert 'id="remind"' not in html


def test_form_shows_for_unlisted_and_three_days_away_but_not_on_the_sample(pinned, client, app_module):
    slug = _make(client, days=3, visibility="unlisted")
    guest = app_module.app.test_client()
    html = guest.get(f"/r/{slug}").get_data(as_text=True)
    assert 'id="remind"' in html and "two days before" in html
    assert 'id="remind"' not in guest.get("/sample").get_data(as_text=True)


# ------------------------------------------------------------------ storing
@pytest.mark.parametrize("days, expect", [(30, 23), (9, 2), (8, 6), (3, 1)])
def test_post_stores_one_row_with_the_right_send_date(pinned, client, app_module, days, expect):
    slug = _make(client, days=days)
    guest = app_module.app.test_client()
    r = _post(guest, slug, email="  Guest@Example.com ")
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/r/{slug}#remind")
    assert "guest@example.com" not in r.headers["Location"]          # never an email in a URL
    rows = _rows()
    assert len(rows) == 1 and rows[0]["email"] == "guest@example.com" and rows[0]["lang"] == "en"
    assert rows[0]["send_on"] == (TODAY + timedelta(days=expect)).isoformat()
    assert len(rows[0]["token_hash"]) == 64
    page = guest.get(f"/r/{slug}").get_data(as_text=True)
    assert FLASH_EN in page and 'role="status"' in page              # flash announced


def test_never_before_tomorrow(pinned):
    ev = TODAY + timedelta(days=3)
    assert pinned.reminder_send_on(ev, TODAY) == TODAY + timedelta(days=1)
    assert pinned.reminder_send_on(TODAY + timedelta(days=2), TODAY) is None


def test_duplicate_keeps_one_row_and_shows_the_same_message(pinned, client, app_module):
    slug = _make(client, days=30)
    a, b = app_module.app.test_client(), app_module.app.test_client()
    _post(a, slug)
    first = _rows()[0]
    _post(b, slug)
    assert len(_rows()) == 1 and _rows()[0]["token_hash"] == first["token_hash"]
    assert FLASH_EN in b.get(f"/r/{slug}").get_data(as_text=True)
    # the second browser holds no cancel link: it can't tell the address was already there
    assert "/reminders/" not in b.get(f"/r/{slug}").get_data(as_text=True)


def test_hebrew_guest_is_stored_as_hebrew(pinned, client, app_module):
    slug = _make(client, days=30)
    guest = app_module.app.test_client()
    guest.get("/?lang=he")
    _post(guest, slug)
    assert _rows()[0]["lang"] == "he"
    assert "נזכיר לכם בתאריך" in guest.get(f"/r/{slug}").get_data(as_text=True)


def test_invalid_email_honeypot_csrf_and_unavailable(pinned, client, app_module):
    slug = _make(client, days=30)
    guest = app_module.app.test_client()
    _post(guest, slug, email="not-an-email")
    assert _rows() == [] and "look right" in guest.get(f"/r/{slug}").get_data(as_text=True)
    _post(guest, slug, email="bot@example.com", website="http://spam.example")
    assert _rows() == []
    r = guest.post(f"/r/{slug}/remind", data=dict(email="x@example.com"))      # no CSRF token
    assert r.status_code == 400 and _rows() == []
    assert app_module.app.test_client().post("/r/nope/remind", data={}).status_code in (400, 404)
    # a registry that is too close, closed or a draft takes none
    db = _db()
    db.execute("UPDATE registries SET event_date=?", ((TODAY + timedelta(days=1)).isoformat(),))
    db.commit(); db.close()
    _post(guest, slug, email="late@example.com")
    assert _rows() == []
    assert "be set for this registry" in guest.get(f"/r/{slug}").get_data(as_text=True)


def test_draft_registry_is_a_404_for_the_post(pinned, client, app_module):
    slug = _make(client, days=30)
    guest = app_module.app.test_client()
    tok = get_csrf(guest.get(f"/r/{slug}").get_data(as_text=True))
    db = _db(); db.execute("UPDATE registries SET visibility='draft'"); db.commit(); db.close()
    assert guest.post(f"/r/{slug}/remind", data=dict(csrf_token=tok, email="a@example.com")).status_code == 404


def test_rate_limit_per_ip_and_per_registry(pinned, client, app_module):
    slug = _make(client, days=30)
    guest = app_module.app.test_client()
    codes = [_post(guest, slug, email=f"g{i}@example.com").status_code for i in range(12)]
    assert codes[:10] == [302] * 10 and codes[10:] == [429, 429]
    other = app_module.app.test_client()
    db = _db(); db.execute("DELETE FROM rate_events WHERE bucket='remind'"); db.commit(); db.close()
    for i in range(30):   # 10 already counted for the registry; 30 more reach the 40/hour cap
        r = _post(other, slug, email=f"h{i}@example.com")
        if r.status_code == 429:
            break
    assert r.status_code == 429 and len(_rows()) < 12 + 30


# ------------------------------------------------------------------ cancel
def test_cancel_link_get_shows_a_button_post_deletes(pinned, client, app_module):
    slug = _make(client, days=30)
    guest = app_module.app.test_client()
    _post(guest, slug)
    page = guest.get(f"/r/{slug}").get_data(as_text=True)
    path = re.search(r'href="(/reminders/[^"]+/off)"', page).group(1)
    assert "Your reminder is set for" in page
    got = app_module.app.test_client().get(path)           # a mail scanner / prefetch: no session, no change
    assert got.status_code == 200 and len(_rows()) == 1
    html = got.get_data(as_text=True)
    assert 'method="post"' in html and "noindex" in html
    assert app_module.app.test_client().post(path, data={}).status_code == 400   # CSRF
    assert len(_rows()) == 1
    r = guest.post(path, data=dict(csrf_token=get_csrf(guest.get(path).get_data(as_text=True))))
    assert r.status_code == 302 and _rows() == []
    assert "Cancelled" in guest.get(f"/r/{slug}").get_data(as_text=True)
    again = guest.get(path).get_data(as_text=True)         # nothing left to cancel, and it says so
    assert "Nothing to cancel" in again and 'method="post"' not in again


# ------------------------------------------------------------------ sending
def _manage(monkeypatch, base="https://ourbayis.example"):
    if base:
        monkeypatch.setenv("OB_BASE_URL", base)
    else:
        monkeypatch.delenv("OB_BASE_URL", raising=False)
    sys.modules.pop("manage", None)
    import manage
    return manage


def _add_reminder(slug, email, lang, send_on):
    db = _db()
    rid = db.execute("SELECT id FROM registries WHERE slug=?", (slug,)).fetchone()["id"]
    db.execute("INSERT INTO guest_reminders (registry_id, email, lang, send_on, token_hash) VALUES (?,?,?,?,?)",
               (rid, email, lang, send_on, "h" * 64))
    db.commit(); db.close()


def _mail():
    db = _db()
    rows = [dict(r) for r in db.execute("SELECT to_addr, subject, body, body_html FROM mail_outbox ORDER BY id")]
    db.close()
    return rows


def test_remind_guests_sends_due_rows_in_each_language_and_deletes_them(pinned, client, app_module, monkeypatch, capsys):
    slug = _make(client, days=30)
    add_item(client, "Platta")
    add_item(client, "Blender")
    _add_reminder(slug, "en@example.com", "en", TODAY.isoformat())
    _add_reminder(slug, "he@example.com", "he", (TODAY - timedelta(days=1)).isoformat())
    _add_reminder(slug, "later@example.com", "en", (TODAY + timedelta(days=1)).isoformat())
    manage = _manage(monkeypatch)
    assert manage.cmd_remind_guests(None) == 0
    assert "Queued 2 guest reminder(s)" in capsys.readouterr().out
    assert [r["email"] for r in _rows()] == ["later@example.com"]          # sent rows are gone, the rest stays
    mail = {m["to_addr"]: m for m in _mail()}
    assert set(mail) == {"en@example.com", "he@example.com"}
    en, he = mail["en@example.com"], mail["he@example.com"]
    assert "Sarah & Dovid's wedding is on 10 January 2027" in en["subject"]
    assert "2 gifts are still open." in en["body"] and "https://ourbayis.example/r/%s" % slug in en["body"]
    assert "only reminder" in en["body"] and "/reminders/" not in en["body"]
    assert "2 Shevat 5787" in en["body"]                                              # the Hebrew date, like elsewhere
    assert "<html" in en["body_html"].lower() and "View the registry" in en["body_html"]
    assert "תתקיים בתאריך" in he["subject"] and "10 בינואר 2027" in he["subject"]
    assert "שתי מתנות עדיין פנויות." in he["body"] and f"/r/{slug}?lang=he" in he["body"]
    assert he["body_html"] and 'dir="rtl"' in he["body_html"]
    assert manage.cmd_remind_guests(None) == 0                                # nothing is sent twice
    assert len(_mail()) == 2


def test_remind_guests_counts_gifts_still_open_and_says_so_when_none(pinned, client, app_module, monkeypatch):
    slug = _make(client, days=30)
    add_item(client, "Platta")
    _add_reminder(slug, "one@example.com", "en", TODAY.isoformat())
    manage = _manage(monkeypatch)
    manage.cmd_remind_guests(None)
    assert "1 gift is still open." in _mail()[0]["body"]
    db = _db()
    db.execute("UPDATE registry_items SET archived=1"); db.commit(); db.close()
    _add_reminder(slug, "none@example.com", "en", TODAY.isoformat())
    manage.cmd_remind_guests(None)
    assert "already taken" in _mail()[1]["body"]


def test_remind_guests_drops_closed_draft_and_passed_registries_without_sending(pinned, client, app_module, monkeypatch, capsys):
    slug = _make(client, days=30)
    for i, (sql, args) in enumerate([("closed_at=?", ("2026-12-12 10:00:00",)),
                                     ("visibility=?", ("draft",)),
                                     ("event_date=?", ((TODAY - timedelta(days=1)).isoformat(),))]):
        db = _db()
        db.execute("UPDATE registries SET closed_at=NULL, visibility='public', event_date=?",
                   ((TODAY + timedelta(days=30)).isoformat(),))
        db.execute(f"UPDATE registries SET {sql}", args)
        db.commit(); db.close()
        _add_reminder(slug, f"x{i}@example.com", "en", TODAY.isoformat())
    manage = _manage(monkeypatch)
    assert manage.cmd_remind_guests(None) == 0
    assert "Queued 0 guest reminder(s); dropped 3" in capsys.readouterr().out
    assert _mail() == [] and _rows() == []


def test_remind_guests_refuses_without_base_url(pinned, client, app_module, monkeypatch, capsys):
    slug = _make(client, days=30)
    _add_reminder(slug, "a@example.com", "en", TODAY.isoformat())
    manage = _manage(monkeypatch, base=None)
    assert manage.cmd_remind_guests(None) == 1
    assert "OB_BASE_URL is not set" in capsys.readouterr().out
    assert len(_rows()) == 1 and _mail() == []


def test_daily_includes_remind_guests_after_remind_claims(app_module, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("OB_BACKUP_DIR", str(tmp_path / "bk"))
    monkeypatch.setattr(app_module, "il_rest_now", lambda when=None: False)
    manage = _manage(monkeypatch)
    ran = []
    monkeypatch.setattr(manage, "cmd_fetch_rates", lambda a: 0)
    monkeypatch.setattr(manage, "cmd_remind_guests", lambda a: ran.append("guests") or 0)
    assert manage.cmd_daily(None) == 0
    out = capsys.readouterr().out
    assert ran == ["guests"] and out.index("== remind-claims") < out.index("== remind-guests") < out.index("== weekly-summary")


# ------------------------------------------------------------------ couple side, schema, privacy
def test_dashboard_counts_guests_but_never_shows_addresses(pinned, client, app_module):
    slug = _make(client, days=30)
    assert "asked to be reminded" not in client.get("/dashboard").get_data(as_text=True)
    _add_reminder(slug, "secret1@example.com", "en", "2026-12-20")
    html = client.get("/dashboard").get_data(as_text=True)
    assert "1 guest asked to be reminded before the simcha." in html
    _add_reminder(slug, "secret2@example.com", "he", "2026-12-20")
    html = client.get("/dashboard").get_data(as_text=True)
    assert "2 guests asked to be reminded before the simcha." in html and "secret" not in html
    assert "שני אורחים ביקשו תזכורת לפני השמחה." in client.get("/dashboard?lang=he").get_data(as_text=True)


def _move_simcha(client, days):
    reg = _db().execute("SELECT * FROM registries").fetchone()
    form = {k: reg[k] or "" for k in ("title", "couple_names", "event_type", "visibility", "paypal_url", "stripe_url", "bit_url")}
    form["csrf_token"] = get_csrf(client.get("/registry/edit").get_data(as_text=True))
    form["event_date"] = (TODAY + timedelta(days=days)).isoformat()
    client.post("/registry/edit", data=form)
    assert _db().execute("SELECT event_date FROM registries").fetchone()[0] == form["event_date"]


@pytest.mark.parametrize("days, send_in", [(60, 53),      # put off: not three weeks too early
                                           (12, 5),       # brought forward: the old day would be after the simcha
                                           (2, 1), (1, 0)])
def test_the_reminder_moves_with_the_simcha(pinned, client, app_module, days, send_in):
    slug = _make(client, days=30)
    _post(app_module.app.test_client(), slug)
    _move_simcha(client, days)
    assert _rows()[0]["send_on"] == (TODAY + timedelta(days=send_in)).isoformat()


def test_saving_the_form_without_a_new_date_leaves_reminders_alone(pinned, client, app_module, monkeypatch):
    slug = _make(client, days=30)
    _post(app_module.app.test_client(), slug)
    monkeypatch.setattr(app_module, "_today", lambda: TODAY + timedelta(days=25))   # due, the daily job hasn't run yet
    _move_simcha(client, 30)
    assert _rows()[0]["send_on"] == (TODAY + timedelta(days=23)).isoformat()


def test_migration_46_table_and_cascade(app_module):
    import ob_db
    assert ob_db.MIGRATIONS[45].__name__ == "_m046_guest_reminders"   # later migrations may follow
    db = ob_db.connect(os.environ["OB_DB_PATH"])
    assert db.execute("SELECT 1 FROM schema_migrations WHERE version=46").fetchone()
    cols = [r["name"] for r in db.execute("PRAGMA table_info(guest_reminders)")]
    assert cols == ["id", "registry_id", "email", "lang", "send_on", "token_hash", "created_at"]
    db.execute("INSERT INTO users (email, name, pw_hash) VALUES ('c@example.com','C','x')")
    uid = db.execute("SELECT id FROM users").fetchone()[0]
    db.execute("INSERT INTO registries (user_id, slug, title, couple_names) VALUES (?, 'zz', 'T', 'C')", (uid,))
    rid = db.execute("SELECT id FROM registries").fetchone()[0]
    db.execute("INSERT INTO guest_reminders (registry_id, email, send_on, token_hash) VALUES (?,?,?,?)",
               (rid, "a@example.com", "2026-12-20", "h"))
    with pytest.raises(sqlite3.IntegrityError):   # one row per (registry, email)
        db.execute("INSERT INTO guest_reminders (registry_id, email, send_on, token_hash) VALUES (?,?,?,?)",
                   (rid, "a@example.com", "2026-12-21", "h2"))
    db.execute("DELETE FROM registries WHERE id=?", (rid,))
    assert db.execute("SELECT COUNT(*) FROM guest_reminders").fetchone()[0] == 0
    db.close()


def test_privacy_page_mentions_reminders_in_both_languages(client):
    en = client.get("/privacy").get_data(as_text=True)
    assert "Reminder emails" in en and "never the addresses" in en
    he = client.get("/privacy?lang=he").get_data(as_text=True)
    assert "אימיילים של תזכורת" in he and "אף פעם לא את הכתובות" in he


def test_strings_in_both_languages_without_banned_words():
    import i18n
    banned = re.compile(r"shabbat|\bsafe|\bsecur|\bbest\b|\btop\b|#1|\bleading|\bperfect", re.I)
    banned_he = re.compile(r"בטוח|בטיחות|מאובטח|מוביל|הכי טוב")
    keys = [k for k in i18n.T_EN if k.startswith(("remind_", "dash_remind", "privacy_remind"))]
    assert keys
    for k in keys:
        assert k in i18n.T_HE, k
        assert not banned.search(i18n.T_EN[k]) and not banned_he.search(i18n.T_HE[k]), k
