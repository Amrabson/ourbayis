# -*- coding: utf-8 -*-
"""A quote says until when to pay, and an order nobody paid for by then is cancelled (owner's decision, 2026-12-25)."""
import argparse
import re
import sys
from datetime import date, datetime, timedelta, timezone

import pytest

import i18n
from conftest import get_csrf
from test_basket_order import _claims, _mails, _reqs, _send, shop  # noqa: F401
from test_order_couple import OPS, _post, _status, _to
from test_orders_kept import PAY, _html, quoted  # noqa: F401
from test_p2 import _db
from test_v11 import _run


def _late(days=5):
    """The date to pay by was `days` ago (in Israel)."""
    today = sys.modules["app"].il_now().date()
    _run("UPDATE concierge_requests SET pay_by=? WHERE pay_by != ''", (today - timedelta(days=days)).isoformat())
    _run("UPDATE claims SET expires_at=datetime('now', '-1 day') WHERE status='reserved'")


@pytest.fixture
def cancel(app_module, monkeypatch):
    """The daily job, on an ordinary weekday: how many orders it cancelled."""
    monkeypatch.setattr(app_module, "il_rest_day", lambda d: False)

    def run():
        import ob_db
        with app_module.app.test_request_context("/", base_url="https://ourbayis.example"):
            app_module.g.db = ob_db.connect(app_module.DB_PATH)
            return app_module.cancel_unpaid_orders(app_module.g.db)
    return run


def _words(iso, lang="en"):
    return i18n.format_date(iso, lang)


# ---- the date
def test_the_date_is_thirty_days_after_the_request_and_a_week_after_the_quote(app_module, monkeypatch):
    monkeypatch.setattr(app_module, "il_now", lambda: app_module.datetime(2027, 1, 4, 12))   # a Monday
    by = lambda *made: app_module._concierge_pay_by([dict(created_at=d + " 10:00:00") for d in made])   # noqa: E731
    assert by("2027-01-04") == "2027-02-03"
    assert by("2027-01-03", "2027-01-04") == "2027-02-02"   # the first request's
    assert by("2026-11-20") == "2027-01-11"                 # quoted late: still a week
    assert by("2026-12-24") == "2027-01-24"                 # 23 January is Shabbos
    assert by("2027-03-23") == "2027-04-23"                 # 22 April is Pesach
    assert by("2027-03-25") == "2027-04-25"                 # Shabbos Chol Hamoed is Shabbos


def test_the_quote_the_page_and_the_reminder_say_it(quoted):  # noqa: F811
    guest, admin, _tok, (kettle, _platta) = quoted
    by = _reqs()[0]["pay_by"]
    assert by >= (datetime.now(timezone.utc).date() + timedelta(days=30)).isoformat() and {q["pay_by"] for q in _reqs()} == {by}
    line = f"Please pay by {_words(by)}. If your payment hasn't reached us by then, we cancel the request and the reservation with it."
    assert line in _to("aunt@example.com")[-1]["body"]
    assert line.replace("'", "&#39;") in _html(guest, kettle)
    assert f"נא לשלם עד {_words(by, 'he')}." in _html(guest, kettle, "he")
    _run("UPDATE concierge_requests SET updated_at=datetime('now', '-3 days')")
    page = admin.get("/admin/concierge/%d" % _reqs()[0]["id"]).get_data(as_text=True)
    assert "waiting for your payment" in page 
    assert sum(f"Please pay by {_words(by)}." in t for t in re.findall(r"<textarea.*?</textarea>", page, re.S)) == 2   # the reminder and the quote
    assert "To be paid by" in page and "cancelled by itself" in page


def test_the_gift_stays_reserved_past_the_date(quoted, app_module, monkeypatch):  # noqa: F811
    _guest, admin, tok, _urls = quoted
    # sent again shortly before the reservation ends
    _run("UPDATE concierge_requests SET created_at=datetime('now', '-29 days')")
    _run("UPDATE claims SET expires_at=datetime('now', '+1 day')")
    admin.post("/admin/concierge/%d/send-quote" % _reqs()[0]["id"], data=dict(csrf_token=tok, pay_link=PAY))
    by = _reqs()[0]["pay_by"]
    assert by >= (date.today() + timedelta(days=6)).isoformat()
    assert all(c["expires_at"][:10] > by for c in _claims())


def test_a_quote_you_send_yourself_counts_too(shop, app_module):  # noqa: F811
    from test_basket_order import _admin
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"], guest_phone="+1 212 555 0100")
    admin = _admin(app_module)
    page = admin.get("/admin/concierge/%d" % _reqs()[0]["id"]).get_data(as_text=True)
    assert "Please pay by " in page and _reqs()[0]["pay_by"] == ""   # the text to copy has it already
    _status(admin, _reqs()[0]["id"], "quoted")
    assert [q["status"] for q in _reqs()] == ["quoted", "quoted"]    # one quote for both, as when we send it
    assert all(q["pay_by"] for q in _reqs())


def test_a_new_total_clears_the_date(quoted):  # noqa: F811
    _guest, admin, tok, _urls = quoted
    admin.post("/admin/concierge/%d/delivery" % _reqs()[0]["id"], data=dict(csrf_token=tok, delivery_nis="50"))
    assert [(q["status"], q["pay_by"]) for q in _reqs()] == [("new", ""), ("new", "")]


# ---- the job
def test_an_unpaid_order_is_cancelled_after_the_date(quoted, cancel, client):  # noqa: F811
    guest, _adm, _tok, (kettle, platta) = quoted
    assert cancel() == 0 and [q["status"] for q in _reqs()] == ["quoted", "quoted"]
    _late()
    n = len(_mails())
    assert cancel() == 1   # one order, of two gifts
    assert [q["status"] for q in _reqs()] == ["cancelled", "cancelled"]
    assert {c["status"] for c in _claims()} == {"cancelled"}
    assert PAY not in _html(guest, kettle) and PAY not in _html(guest, platta)
    told = _to("aunt@example.com")[-1]
    assert told["subject"] == "Your request was cancelled: Kettle and 1 more"
    assert "Your payment for Kettle and 1 more hasn't reached us, so we've cancelled the request." in told["body"]
    assert "If you did pay, reply to this email" in told["body"] and "/r/" in told["body"]
    reply = _db().execute("SELECT reply_to FROM mail_outbox WHERE to_addr='aunt@example.com' ORDER BY id DESC").fetchone()
    assert reply[0] == OPS
    ops = _to(OPS)[-1]["body"]
    assert "Kettle and 1 more" in ops and "deactivate" in ops and "Aunt Rivka" in ops
    assert len(_mails()) == n + 2 and cancel() == 0 and len(_mails()) == n + 2
    # nothing in the history asks for a new quote on the way
    assert not _db().execute("SELECT 1 FROM concierge_log WHERE kind='requote'").fetchone()


def test_the_day_after_is_still_in_time(quoted, cancel):  # noqa: F811
    _late(days=1)
    assert cancel() == 0


def test_in_hebrew(shop, app_module, cancel):  # noqa: F811
    from test_basket_order import _admin
    guest, slug, ids = shop
    guest.get("/?lang=he")
    _send(guest, slug, [ids["Kettle"]], ["order"], page=guest.get(f"/r/{slug}/basket?items={ids['Kettle']}&lang=he").get_data(as_text=True))
    _status(_admin(app_module), _reqs()[0]["id"], "quoted")
    _late()
    assert cancel() == 1
    mail = _to("aunt@example.com")[-1]
    assert mail["subject"].startswith("הבקשה שלכם בוטלה") and "ולכן ביטלנו את הבקשה" in mail["body"] and "lang=he" in mail["body"]


@pytest.mark.parametrize("sql", [
    "UPDATE concierge_requests SET status='paid'",
    "UPDATE concierge_requests SET status='new', pay_link=''",                     # we never sent a quote
    "UPDATE concierge_requests SET pay_by=''",                                     # quoted before there was a date
    "UPDATE concierge_requests SET guest_msg_unread=1",                            # they wrote, and wait for us
    "INSERT INTO concierge_log (request_id, kind, text) SELECT id, 'mail:note', 'We wrote: Sunday is fine' FROM concierge_requests",
    "UPDATE catalog_items SET price_nis=260 WHERE seed_key='t-kettle'",            # they can't pay before they've answered
])
def test_not_when_the_guest_isnt_the_one_who_is_late(quoted, cancel, sql):  # noqa: F811
    _late()
    _run(sql)
    before = [q["status"] for q in _reqs()]
    assert cancel() == 0 and [q["status"] for q in _reqs()] == before


def test_not_on_shabbos(quoted, cancel, app_module, monkeypatch):  # noqa: F811
    _late()
    monkeypatch.setattr(app_module, "il_rest_day", lambda d: True)
    assert cancel() == 0


def test_an_order_with_no_registry(client, app_module, cancel):
    from test_concierge_packet import _admin, _catalog
    from test_concierge_packet import _post as order
    _catalog()
    order(client, "test-kettle")
    _status(_admin(app_module), 1, "quoted")
    page = _html(client, "/o/" + _token(app_module, 1))
    assert "we cancel the request." in page and "the reservation with it" not in page
    _late()
    assert cancel() == 1
    row = _reqs()[0]
    assert (row["status"], row["street"]) == ("cancelled", "")
    body = _to(row["guest_email"])[-1]["body"]
    assert "we've cancelled the request" in body and "/r/" not in body


def _token(app_module, req):
    with app_module.app.test_request_context():
        return app_module.concierge_track_token(req)


def test_the_couples_own_order_goes_back_on_their_registry(shop, client, app_module, cancel):  # noqa: F811
    from test_basket_order import _admin
    from test_own_order import _order
    _guest, _slug, ids = shop
    _order(client, [ids["Kettle"]])
    _status(_admin(app_module), _reqs()[0]["id"], "quoted")
    assert _db().execute("SELECT archived FROM registry_items WHERE id=?", (ids["Kettle"],)).fetchone()[0]
    _late()
    assert cancel() == 1
    assert _db().execute("SELECT archived FROM registry_items WHERE id=?", (ids["Kettle"],)).fetchone()[0] == 0
    assert "is back on your registry" in _to(_reqs()[0]["guest_email"])[-1]["body"]


# ---- the owner hears first
def test_the_to_do_list_warns_before(quoted, cancel):  # noqa: F811
    _guest, admin, _tok, _urls = quoted
    assert "mark it paid" not in admin.get("/admin/concierge?todo=1").get_data(as_text=True)
    _late(days=-2)
    page = admin.get("/admin/concierge?todo=1").get_data(as_text=True)
    assert "To do (1)" in page and re.search(r"to be paid by \d\d\.\d\d\.\d{4}: mark it paid if the money came in, or it&#39;s cancelled \(2 gifts\)", page)


def test_the_daily_task_runs_it(quoted, monkeypatch, capsys, app_module):  # noqa: F811
    import inspect

    import manage
    src = inspect.getsource(manage.cmd_daily)
    assert src.index("cancel-unpaid") < src.index("expire-claims")   # or the reservation is "run out", not cancelled
    monkeypatch.delenv("OB_BASE_URL", raising=False)
    assert manage.cmd_cancel_unpaid(argparse.Namespace()) == 1
    monkeypatch.setenv("OB_BASE_URL", "https://ourbayis.example")
    assert manage.cmd_cancel_unpaid(argparse.Namespace()) == 0
    assert "0 unpaid order(s)" in capsys.readouterr().out


def test_both_languages():
    keys = [k for k in i18n.T_EN if k.startswith(("conc_pay_by", "conc_unpaid"))]
    assert len(keys) >= 6
    for k in keys:
        assert re.search("[א-ת]", i18n.T_HE[k]) and set(re.findall(r"{\w+}", i18n.T_EN[k])) == set(re.findall(r"{\w+}", i18n.T_HE[k])), k
    for k in ("conc_quote_body", "conc_many_quote_body", "conc_upd_remind_body"):
        assert "{by}" in i18n.T_EN[k] and "{by}" in i18n.T_HE[k]
    assert "the date in it" in i18n.T_EN["terms_conc_b"] and "התאריך שכתוב בה" in i18n.T_HE["terms_conc_b"]
