# -*- coding: utf-8 -*-
"""Payment reminders that send themselves, the money page, links for people who send couples, short emails to couples who
stopped halfway, and a button's address opened as a page (2026-12-27, migration 73)."""
import re
from datetime import timedelta

import pytest

import i18n
from conftest import add_item, create_registry, get_csrf, signup
from test_basket_order import _admin, _mails, _reqs, _send, shop  # noqa: F401
from test_order_couple import _post, _status, _to
from test_orders_kept import PAY, _html, quoted  # noqa: F401
from test_p2 import _db
from test_v11 import _run

GUEST = "aunt@example.com"


def _job(app_module, monkeypatch, name):
    monkeypatch.setattr(app_module, "il_rest_day", lambda d: False)

    def run():
        import ob_db
        with app_module.app.test_request_context("/", base_url="https://ourbayis.example"):
            app_module.g.db = ob_db.connect(app_module.DB_PATH)
            return getattr(app_module, name)(app_module.g.db)
    return run


@pytest.fixture
def remind(app_module, monkeypatch):
    return _job(app_module, monkeypatch, "remind_unpaid_orders")


@pytest.fixture
def nudge(app_module, monkeypatch):
    return _job(app_module, monkeypatch, "nudge_couples")


def _ago(days):
    """Everything about the orders happened this many days earlier."""
    _run("UPDATE concierge_log SET created_at=datetime(created_at, '-%d days')" % days)
    _run("UPDATE concierge_requests SET updated_at=datetime(updated_at, '-%d days'), created_at=datetime(created_at, '-%d days')" % (days, days))


def _pay_by(app_module, n):
    _run("UPDATE concierge_requests SET pay_by=?", (app_module.il_now().date() + timedelta(days=n)).isoformat())


# ---- payment reminders
def test_an_unpaid_order_is_reminded_twice_at_most(quoted, remind, app_module):  # noqa: F811
    n = len(_to(GUEST))
    assert remind() == 0                                   # quoted today
    _ago(3)
    assert remind() == 1 and remind() == 0
    mail, = _to(GUEST)[n:]                                 # one for both gifts
    assert mail["subject"] == "A reminder: Kettle and 1 more" and PAY in mail["body"] and "₪1,350" in mail["body"]
    _ago(5)
    assert remind() == 0                                   # weeks left to pay
    _pay_by(app_module, 2)
    assert remind() == 1
    _ago(5)
    _pay_by(app_module, 1)
    assert remind() == 0 and len(_to(GUEST)) == n + 2


def test_one_the_owner_sent_counts(quoted, remind):  # noqa: F811
    _guest, admin, _tok, _urls = quoted
    _ago(3)
    url = "/admin/concierge/%d" % _reqs()[0]["id"]
    _post(admin, url + "/send/remind", url)
    assert remind() == 0


@pytest.mark.parametrize("why", ["paid", "said", "price", "wrote", "late", "shabbos", "cancelled"])
def test_not_when_the_wait_is_ours(quoted, remind, app_module, monkeypatch, why):  # noqa: F811
    guest, admin, _tok, (kettle, _platta) = quoted
    _ago(4)
    if why == "paid":
        _status(admin, _reqs()[0]["id"], "paid")
    elif why == "said":
        _post(guest, kettle + "/paid", kettle)
    elif why == "price":
        _run("UPDATE catalog_items SET price_nis=260 WHERE seed_key='t-kettle'")
    elif why == "wrote":
        _post(guest, kettle + "/message", kettle, message="Can it come on Sunday?")
    elif why == "late":
        _pay_by(app_module, -1)
    elif why == "shabbos":
        monkeypatch.setattr(app_module, "il_rest_day", lambda d: True)
    elif why == "cancelled":
        _run("UPDATE concierge_requests SET status='cancelled'")
    assert remind() == 0 and not [m for m in _to(GUEST) if "reminder" in m["subject"]]


def test_the_owner_is_asked_to_follow_up_only_after_that(app_module):
    row = dict(status="quoted", price_now=0, item_price_nis=0, age_days=9, stage_days=5, pay_link=PAY, need_by="")
    assert app_module.concierge_flag(row) is None
    assert app_module.concierge_flag(dict(row, stage_days=8))[0] == "chase"
    assert app_module.concierge_flag(dict(row, pay_link=""))[0] == "chase"     # sent by hand: the site has no link to remind with


def test_reminders_by_whatsapp_count_from_any_of_the_gifts(quoted, remind, app_module):  # noqa: F811
    """One sent from the second gift's page wasn't seen by the job, which looks at the first."""
    _guest, admin, _tok, _urls = quoted
    _run("UPDATE concierge_requests SET guest_phone='+1 718 555 0100'")
    second, n = _reqs()[1]["id"], len(_to(GUEST))
    _ago(3)
    for _i in range(2):
        r = admin.post("/admin/concierge/%d/whatsapp/remind" % second,
                       data=dict(csrf_token=get_csrf(_html(admin, "/admin/concierge/%d" % second))))
        assert r.status_code == 302 and r.headers["Location"].startswith("https://wa.me/17185550100")
    _ago(20)
    _pay_by(app_module, 2)
    assert remind() == 0 and len(_to(GUEST)) == n


# ---- money
def test_the_money_page_adds_up_the_months(quoted, app_module):  # noqa: F811
    _guest, admin, _tok, _urls = quoted
    page = _html(admin, "/admin/money")
    assert "2 orders are waiting to be paid" in page and "₪115 to you" in page and "Nothing yet." in page
    kettle, platta = _reqs()
    for r in (kettle, platta):
        _status(admin, r["id"], "paid")
        _status(admin, r["id"], "ordered")
    page = _html(admin, "/admin/money")
    assert "2 orders, ₪115 (partly by our fee)" in page and "What did these cost you?" in page
    url = "/admin/concierge/%d" % platta["id"]
    _post(admin, url + "/money", url, paid_amount="1100", paid_currency="ILS", store_paid_nis="1000")
    day = app_module.il_now().date().replace(day=1).isoformat()
    added = _post(admin, "/admin/money", "/admin/money", source="KSP program", amount="1,200", on_date=day)
    assert "2 orders, ₪135 (partly by our fee)" in added and "KSP program" in added and "₪1,335 in %s" % day[:4] in added
    income = _db().execute("SELECT id FROM income").fetchone()[0]
    assert "KSP program" not in _post(admin, "/admin/money", "/admin/money", do="remove", id=income)
    assert not _db().execute("SELECT 1 FROM income").fetchone()


@pytest.mark.parametrize("bad", [dict(amount="-5"), dict(amount="12.5"), dict(amount="²"), dict(source=" "), dict(on_date="soon"), dict(amount="")])
def test_money_typed_wrong_is_refused(client, app_module, bad):
    admin = _admin(app_module)
    page = _post(admin, "/admin/money", "/admin/money", **dict(dict(source="Ads", amount="5", on_date="2026-12-01"), **bad))
    assert "a whole number of shekels" in page and not _db().execute("SELECT 1 FROM income").fetchone()


def test_a_helper_sees_neither(client, app_module):
    admin = _admin(app_module)
    _run("UPDATE admins SET role='helper'")
    for url in ("/admin/money", "/admin/sources"):
        r = admin.get(url)
        assert r.status_code == 302 and r.headers["Location"].endswith("/admin")


# ---- links for people who send couples
def _source(admin, name="Mrs. Katz"):
    page = _post(admin, "/admin/sources", "/admin/sources", name=name)
    return page, _db().execute("SELECT * FROM sources ORDER BY id DESC").fetchone()


def test_a_link_counts_the_couples_and_the_orders_it_brought(shop, app_module):  # noqa: F811
    guest, slug, ids = shop
    admin = _admin(app_module)
    page, src = _source(admin)
    assert src["code"] == "mrs-katz" and "/?from=mrs-katz" in page and "0 visits, 0 registries, 0 orders" in page
    phone = {"User-Agent": "Mozilla/5.0 (iPhone)"}
    couple = app_module.app.test_client()
    couple.get("/?from=mrs-katz", headers=phone)
    couple.get("/catalog?from=MRS-KATZ", headers=phone)      # the same visit
    signup(couple, email="new@b.com")
    create_registry(couple)
    app_module.app.test_client().get("/?from=mrs-katz", headers={"User-Agent": "WhatsApp/2"})   # a preview, not a person
    assert "1 visit, 1 registry, 0 orders" in _html(admin, "/admin/sources")
    guest.get("/?from=mrs-katz", headers=phone)
    _send(guest, slug, [ids["Kettle"]], ["order"])
    assert "2 visits, 1 registry, 1 order for us" in _html(admin, "/admin/sources")
    _status(admin, _reqs()[0]["id"], "paid")
    assert "1 order for us, ₪35 in fees" in _html(admin, "/admin/sources")


def test_links_for_any_name_and_taken_off(client, app_module):
    admin = _admin(app_module)
    codes = [_source(admin, n)[1]["code"] for n in ("Katz", "Katz", "גברת כץ")]
    assert codes[0] == "katz" and len(set(codes)) == 3 and all(app_module.SOURCE_RE.fullmatch(c) for c in codes)
    row = _db().execute("SELECT * FROM sources WHERE code='katz'").fetchone()
    qr = admin.get("/admin/sources/%d/qr.svg" % row["id"])
    assert qr.mimetype == "image/svg+xml" and b"<svg" in qr.data
    _post(admin, "/admin/sources", "/admin/sources", do="remove", id=row["id"])
    client.get("/?from=katz", headers={"User-Agent": "Mozilla/5.0"})
    with client.session_transaction() as s:
        assert not s.get("src")
    assert client.get("/?from=' OR 1=1", headers={"User-Agent": "Mozilla/5.0"}).status_code == 200


# ---- couples who stopped halfway
def _made(days):
    for table in ("users", "registries", "registry_items"):
        _run("UPDATE %s SET created_at=datetime('now', '-%d days')" % (table, days))


def test_signed_up_and_no_registry(client, nudge):
    signup(client)
    assert nudge() == 0
    _made(2)
    assert nudge() == 1 and nudge() == 0
    mail = _mails()[-1]
    assert mail["subject"] == "Your registry is waiting to be opened"
    assert "/registry/new" in mail["body"] and "/digest/off/" in mail["body"]
    _made(20)
    _run("UPDATE users SET nudged='', nudged_at=''")
    assert nudge() == 0                                     # too long ago to bring up


def test_few_gifts_then_nobody_saw_it(client, nudge):
    signup(client)
    create_registry(client)
    add_item(client, "Kettle", "200", "https://ksp.co.il/web/item/1")
    _made(3)
    assert nudge() == 1 and "/registry/items" in _mails()[-1]["body"]
    for n in range(5):
        add_item(client, "Gift %d" % n, "100", "https://ksp.co.il/web/item/%d" % (n + 2))
    _run("UPDATE users SET nudged_at=datetime('now', '-3 days')")
    _made(6)
    assert nudge() == 0                                     # a week apart
    _run("UPDATE users SET nudged_at=datetime('now', '-8 days'), lang='he'")
    assert nudge() == 1
    mail = _mails()[-1]
    assert mail["subject"] == i18n.T_HE["nudge_share_subj"] and "/registry/share?lang=he" in mail["body"]
    _run("UPDATE users SET nudged_at=datetime('now', '-8 days')")
    assert nudge() == 0


@pytest.mark.parametrize("lang", ["en", "he"])
def test_a_registry_with_nothing_on_it(client, nudge, lang):
    """"Your registry has only a few gifts so far" isn't true of one that's empty."""
    words = i18n.T_EN if lang == "en" else i18n.T_HE
    signup(client)
    create_registry(client)
    _made(3)
    _run("UPDATE users SET lang=?", lang)
    assert nudge() == 1
    mail = _mails()[-1]
    assert mail["subject"] == words["nudge_none_subj"] and "/registry/items" in mail["body"]
    add_item(client, "Kettle", "200", "https://ksp.co.il/web/item/1")
    _made(12)
    _run("UPDATE users SET nudged_at=datetime('now', '-9 days')")
    assert nudge() == 0                                     # the same email with other words: not a second time


@pytest.mark.parametrize("lang", ["en", "he"])
def test_a_draft_isnt_ready_to_send(client, nudge, lang):
    """Nobody can open a draft, so "send the link to your parents" led them to a page that isn't there."""
    words = i18n.T_EN if lang == "en" else i18n.T_HE
    signup(client)
    create_registry(client)
    for n in range(5):
        add_item(client, "Gift %d" % n, "100", "https://ksp.co.il/web/item/%d" % (n + 2))
    _made(5)
    _run("UPDATE users SET lang=?", lang)
    _run("UPDATE registries SET visibility='draft'")
    assert nudge() == 1
    mail = _mails()[-1]
    assert mail["subject"] == words["nudge_draft_subj"] and "/registry/share" not in mail["body"]
    link = re.search(r"https://ourbayis\.example(/registry/edit\S*)", mail["body"]).group(1)
    assert link.endswith("#rf-visibility") and 'id="rf-visibility"' in client.get(link.split("#")[0]).get_data(as_text=True)


@pytest.mark.parametrize("why", ["off", "seen", "busy", "over", "closed"])
def test_no_email_when_there_is_nothing_to_say(client, nudge, why):
    signup(client)
    create_registry(client)
    for n in range(5):
        add_item(client, "Gift %d" % n, "100", "https://ksp.co.il/web/item/%d" % (n + 2))
    _made(5)
    _run({"off": "UPDATE users SET digest=0", "seen": "UPDATE registries SET views=3",
          "busy": "UPDATE registry_items SET created_at=datetime('now')", "over": "UPDATE registries SET event_date='2020-01-01'",
          "closed": "UPDATE registries SET closed_at=datetime('now')"}[why])
    assert nudge() == 0


def test_the_daily_task_runs_both(client, monkeypatch, capsys, app_module):
    import argparse
    import inspect

    import manage
    src = inspect.getsource(manage.cmd_daily)
    assert src.index("cancel-unpaid") < src.index("remind-unpaid") < src.index("send-mail") and "nudge-couples" in src
    monkeypatch.setenv("OB_BASE_URL", "https://ourbayis.example")
    assert manage.cmd_remind_unpaid(argparse.Namespace()) == manage.cmd_nudge_couples(argparse.Namespace()) == 0
    assert "Reminded 0" in capsys.readouterr().out
    monkeypatch.delenv("OB_BASE_URL")
    assert manage.cmd_nudge_couples(argparse.Namespace()) == 1


# ---- pages
def test_a_buttons_address_opens_the_page_it_is_on(shop):  # noqa: F811
    guest, slug, ids = shop
    for path, page in ((f"/r/{slug}/claim/{ids['Kettle']}", f"/r/{slug}"), (f"/r/{slug}/cash", f"/r/{slug}"),
                       ("/admin/concierge/5/send-quote", "/admin/concierge/5")):
        r = guest.get(path)
        assert r.status_code == 302 and r.headers["Location"] == page, path
    r = guest.get("/logout")
    assert r.status_code == 405 and "POST" in r.headers["Allow"] and "This page doesn&#39;t open by itself" in r.get_data(as_text=True)


def test_a_gifts_page_has_one_place_to_give_it(shop):  # noqa: F811
    guest, _slug, _ids = shop
    for lang in ("en", "he"):
        page = _html(guest, "/catalog/t-kettle", lang)
        box = re.search(r'<aside class="conc-box".*?</aside>', page, re.S).group(0)
        for url in ("/concierge/t-kettle", "/send/t-kettle", "/together/new?gift=t-kettle"):
            assert 'href="%s"' % url in box
        assert page.count('href="/send/t-kettle"') == 1
    _run("UPDATE catalog_items SET availability='unavailable' WHERE seed_key='t-kettle'")
    page = _html(guest, "/catalog/t-kettle")
    assert "conc-box" not in page and page.count('href="/send/t-kettle"') == 1


def test_the_couples_own_pages_have_a_short_footer(client):
    signup(client)
    create_registry(client)
    for path in ("/dashboard", "/registry/items", "/registry/share"):
        foot = _html(client, path).split("<footer", 1)[1]
        assert 'href="/contact"' in foot and 'href="/privacy"' in foot and "footer-links" not in foot, path
    assert "footer-links" in _html(client, "/catalog").split("<footer", 1)[1]     # the shop keeps the whole one
